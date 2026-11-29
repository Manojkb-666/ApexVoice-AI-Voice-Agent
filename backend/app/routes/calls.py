import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from backend.app.database import get_db
from backend.app.models.call import Call, Transcript, AgentSetting
from backend.app.schemas.voice import (
    CallSchema,
    CallDetailSchema,
    AnalyticsSchema,
    AgentSettingsSchema,
    RAGStatusResponse,
    RAGQueryRequest,
    RAGQueryResponse,
    RAGSourceChunkSchema
)
from backend.app.services.analytics_service import analytics_service
from backend.app.services.conversation_service import conversation_service
from backend.app.services.openai_service import openai_service
from backend.app.services.deepgram_service import deepgram_service
from backend.app.services.ai_provider import ai_provider_service
from backend.app.config import settings
from backend.app.security import verify_dashboard_auth, check_rate_limit

logger = logging.getLogger("voice_agent.calls")
router = APIRouter(dependencies=[Depends(verify_dashboard_auth), Depends(check_rate_limit)])

@router.get("/calls", response_model=List[CallSchema])
def get_calls(
    db: Session = Depends(get_db),
    status: Optional[str] = Query(None, description="Filter by call status"),
    intent: Optional[str] = Query(None, description="Filter by intent"),
    call_type: Optional[str] = Query(None, description="Filter by DEMO or REAL"),
    search: Optional[str] = Query(None, description="Search caller number or summary"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    query = db.query(Call)
    if status:
        query = query.filter(Call.call_status == status)
    if intent:
        query = query.filter(Call.detected_intent == intent)
    if call_type:
        query = query.filter(Call.call_type == call_type)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            (Call.caller_number.ilike(search_fmt)) |
            (Call.call_summary.ilike(search_fmt)) |
            (Call.twilio_call_sid.ilike(search_fmt))
        )
    return query.order_by(desc(Call.start_time)).offset(offset).limit(limit).all()


@router.get("/calls/{call_id}", response_model=CallDetailSchema)
def get_call_details(call_id: int, db: Session = Depends(get_db)):
    call = db.query(Call).filter(Call.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found")
    return call


@router.post("/calls/{call_id}/end")
async def end_call(call_id: int, db: Session = Depends(get_db)):
    call = db.query(Call).filter(Call.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found")

    conversation_service.update_call_status(db, call.twilio_call_sid, status="completed")
    await conversation_service.finalize_call(db, call.id)
    return {"status": "success", "message": f"Call {call_id} ended and marked completed."}


@router.get("/analytics", response_model=AnalyticsSchema)
def get_analytics(db: Session = Depends(get_db)):
    return analytics_service.get_analytics(db)


@router.get("/settings", response_model=AgentSettingsSchema)
async def get_settings(db: Session = Depends(get_db)):
    db_setting = db.query(AgentSetting).first()
    twilio_ok = bool(settings.TWILIO_ACCOUNT_SID and not settings.TWILIO_ACCOUNT_SID.startswith("AC_your_"))
    openai_ok = openai_service.is_configured()
    deepgram_ok = deepgram_service.is_configured()
    ai_status = await ai_provider_service.get_provider_status()

    mode = "Production Telephony Mode" if (twilio_ok and (openai_ok or ai_status["active_provider"] == "OLLAMA")) else "Zero-Credential Development Mode"

    return AgentSettingsSchema(
        agent_name=db_setting.agent_name if db_setting else settings.AGENT_NAME,
        business_name=db_setting.business_name if db_setting else settings.BUSINESS_NAME,
        system_prompt=db_setting.system_prompt if (db_setting and db_setting.system_prompt) else settings.SYSTEM_PROMPT,
        greeting_message=db_setting.greeting_message if (db_setting and db_setting.greeting_message) else settings.GREETING_MESSAGE,
        business_knowledge=db_setting.business_knowledge if (db_setting and db_setting.business_knowledge) else settings.BUSINESS_KNOWLEDGE,
        transfer_phone_number=settings.TRANSFER_PHONE_NUMBER,
        mode=mode,
        ai_provider=settings.AI_PROVIDER,
        ai_provider_active=ai_status["active_provider"],
        twilio_configured=twilio_ok,
        openai_configured=openai_ok,
        deepgram_configured=deepgram_ok,
        ollama_configured=ai_status["ollama_available"],
        ollama_model=settings.OLLAMA_MODEL,
        twilio_status_text="Configured (Real Telephony Active)" if twilio_ok else "Not Configured (Demo Mode Active)",
        openai_status_text="Configured (GPT-4o-mini Connected)" if openai_ok else "Not Configured (Cloud AI Offline)",
        deepgram_status_text="Configured (Nova-2 Connected)" if deepgram_ok else "Not Configured (Optional)",
        ollama_status_text=f"Connected ({settings.OLLAMA_MODEL})" if ai_status["ollama_available"] else "Daemon Offline (Fallback Active)"
    )


@router.post("/settings")
def update_settings(payload: AgentSettingsSchema, db: Session = Depends(get_db)):
    db_setting = db.query(AgentSetting).first()
    if not db_setting:
        db_setting = AgentSetting()
        db.add(db_setting)

    db_setting.agent_name = payload.agent_name
    db_setting.business_name = payload.business_name
    db_setting.system_prompt = payload.system_prompt
    db_setting.greeting_message = payload.greeting_message
    db_setting.business_knowledge = payload.business_knowledge
    db.commit()
    db.refresh(db_setting)

    return {"status": "success", "message": "Agent configuration successfully updated."}


# ==============================================================================
# VERIFIED KNOWLEDGE BASE & RAG ENDPOINTS
# ==============================================================================

@router.get("/rag/status", response_model=RAGStatusResponse)
def get_rag_status():
    from backend.app.services.rag_service import rag_service
    diag = rag_service.get_diagnostics()
    return RAGStatusResponse(
        status=diag["status"],
        documents_indexed=diag["documents_indexed"],
        total_chunks=diag["total_chunks"],
        embedding_model=diag["embedding_model"],
        vector_store_type=diag["vector_store_type"],
        last_indexed_at=diag["last_indexed_at"],
        categories=diag["categories"]
    )


@router.post("/rag/query", response_model=RAGQueryResponse)
async def query_rag_knowledge(payload: RAGQueryRequest):
    from backend.app.services.rag_service import rag_service
    threshold = payload.threshold if payload.threshold is not None else settings.RAG_SIMILARITY_THRESHOLD
    retrieval = rag_service.retrieve(query=payload.query, top_k=payload.top_k, threshold=threshold)

    chunks_schema = [
        RAGSourceChunkSchema(
            chunk_id=ch.chunk_id,
            document_id=ch.document_id,
            title=ch.title,
            category=ch.category,
            classification=ch.classification,
            text=ch.text,
            score=score
        )
        for score, ch in zip(retrieval.retrieval_scores, retrieval.top_chunks)
    ]

    ai_out = await ai_provider_service.generate_response(
        user_message=payload.query,
        conversation_history=[]
    )

    return RAGQueryResponse(
        query=payload.query,
        is_grounded=retrieval.is_grounded,
        retrieval_scores=retrieval.retrieval_scores,
        document_ids=retrieval.document_ids,
        chunks=chunks_schema,
        sample_disclaimer="[SAMPLE / DEMO REFERENCE ONLY]",
        grounded_answer=ai_out.reply,
        refusal_reason=retrieval.refusal_reason
    )


@router.post("/rag/reindex")
def reindex_rag_knowledge():
    from backend.app.services.rag_service import rag_service
    rag_service.load_documents_and_index()
    diag = rag_service.get_diagnostics()
    return {"status": "success", "diagnostics": diag}
