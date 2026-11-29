import datetime
import logging
from typing import Optional
from fastapi import APIRouter, Request, Response, Depends, Form, BackgroundTasks
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models.call import Call
from backend.app.config import settings
from backend.app.services.twilio_service import twilio_service
from backend.app.services.conversation_service import conversation_service
from backend.app.services.conversation_state import process_state_turn, TRANSFER_READY
from backend.app.services.ai_provider import ai_provider_service
from backend.app.services.analytics_service import analytics_service
from backend.app.routes.websocket import manager
from backend.app.schemas.voice import WebCallSimulateRequest
from backend.app.security import check_rate_limit

logger = logging.getLogger("voice_agent.voice")
router = APIRouter()

CALL_SILENCE_COUNTERS = {}

def mask_phone_log(phone: str) -> str:
    """Mask phone number for safe privacy logging."""
    if not phone or len(phone) < 6:
        return "Unknown"
    return phone[:3] + "****" + phone[-4:]

@router.post("/voice", dependencies=[Depends(check_rate_limit)])
async def voice_incoming_call(
    request: Request,
    db: Session = Depends(get_db),
    CallSid: str = Form(default="SIMULATED-CALL-001"),
    From: str = Form(default="Unknown Caller"),
    To: Optional[str] = Form(default=None)
):
    """
    Twilio Incoming Voice Webhook.
    Answers real telephone calls, registers as REAL call in database,
    speaks greeting, and initiates Speech Gather.
    """
    masked_from = mask_phone_log(From)
    logger.info(f"Incoming call received. CallSid={CallSid}, From={masked_from}")

    CALL_SILENCE_COUNTERS[CallSid] = 0

    signature = request.headers.get("X-Twilio-Signature")
    url = str(request.url)
    form_data = dict(await request.form())
    if not twilio_service.validate_request(url, form_data, signature, headers=dict(request.headers)):
        logger.warning(f"Invalid Twilio signature rejected for CallSid={CallSid}")
        return Response(content="Forbidden: Invalid Signature", status_code=403)

    call = conversation_service.get_or_create_call(
        db,
        twilio_call_sid=CallSid,
        caller_number=From,
        call_type="REAL"
    )
    greeting = settings.GREETING_MESSAGE

    conversation_service.add_transcript(
        db=db,
        call_id=call.id,
        speaker="agent",
        message=greeting,
        intent="general",
        confidence=1.0
    )

    await manager.broadcast("call_started", {
        "call_id": call.id,
        "call_sid": CallSid,
        "caller_number": From,
        "greeting": greeting,
        "status": "in-progress",
        "call_type": "REAL"
    })

    base_url = settings.PUBLIC_URL.rstrip("/")
    action_url = f"{base_url}/voice/process" if settings.PUBLIC_URL and not settings.PUBLIC_URL.startswith("http://localhost") else "/voice/process"

    twiml = twilio_service.build_welcome_twiml(greeting=greeting, action_url=action_url)
    return Response(content=twiml, media_type="application/xml")


@router.post("/voice/process", dependencies=[Depends(check_rate_limit)])
async def voice_process_turn(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    CallSid: str = Form(default="SIMULATED-CALL-001"),
    From: Optional[str] = Form(default="Unknown Caller"),
    SpeechResult: Optional[str] = Form(default=None),
    Confidence: Optional[float] = Form(default=None),
    Digits: Optional[str] = Form(default=None)
):
    """
    Twilio Voice Gather Callback.
    Processes recognized customer speech, queries the AI brain, saves transcript,
    and returns subsequent TwiML turn.
    """
    masked_from = mask_phone_log(From or "")
    logger.info(f"Processing voice turn: CallSid={CallSid}, From={masked_from}, Confidence={Confidence}")

    signature = request.headers.get("X-Twilio-Signature")
    url = str(request.url)
    form_data = dict(await request.form())
    if not twilio_service.validate_request(url, form_data, signature, headers=dict(request.headers)):
        logger.warning(f"Invalid Twilio signature rejected on process turn for CallSid={CallSid}")
        return Response(content="Forbidden: Invalid Signature", status_code=403)

    call = conversation_service.get_or_create_call(
        db,
        twilio_call_sid=CallSid,
        caller_number=From or "Unknown",
        call_type="REAL"
    )

    raw_input = (SpeechResult or "").strip()
    if not raw_input and Digits:
        dtmf_map = {"0": "transfer to human", "1": "pricing information", "2": "book a demo", "3": "technical support"}
        raw_input = dtmf_map.get(Digits.strip(), "")

    if not raw_input:
        current_silence = CALL_SILENCE_COUNTERS.get(CallSid, 0) + 1
        CALL_SILENCE_COUNTERS[CallSid] = current_silence

        if current_silence >= settings.MAX_SILENCE_RETRIES:
            logger.info(f"Consecutive silence limit reached for CallSid={CallSid}. Hanging up.")
            await conversation_service.finalize_call(db, call.id, final_intent="general", resolved=False)
            analytics = analytics_service.get_analytics(db)
            await manager.broadcast("call_ended", {
                "call_id": call.id,
                "call_sid": CallSid,
                "status": "completed",
                "duration": call.duration,
                "summary": "Call ended due to no response from caller.",
                "analytics": analytics,
                "call_type": call.call_type or "REAL"
            })
            twiml = twilio_service.build_silence_farewell_twiml()
            return Response(content=twiml, media_type="application/xml")

        reprompt_text = "I didn't quite catch that. Could you please let me know how I can help you today?"
        base_url = settings.PUBLIC_URL.rstrip("/")
        action_url = f"{base_url}/voice/process" if settings.PUBLIC_URL and not settings.PUBLIC_URL.startswith("http://localhost") else "/voice/process"
        twiml = twilio_service.build_conversation_turn_twiml(reply_text=reprompt_text, action_url=action_url)
        return Response(content=twiml, media_type="application/xml")

    CALL_SILENCE_COUNTERS[CallSid] = 0

    history = conversation_service.get_history(db, call.id)

    conversation_service.add_transcript(
        db=db,
        call_id=call.id,
        speaker="customer",
        message=raw_input,
        confidence=Confidence or 0.95
    )

    await manager.broadcast("transcript_received", {
        "call_id": call.id,
        "call_sid": CallSid,
        "speaker": "customer",
        "message": raw_input,
        "call_type": call.call_type or "REAL"
    })

    state = conversation_service.get_state(db, call.id)
    state, deterministic_output = process_state_turn(
        user_message=raw_input,
        state=state,
        call_type=call.call_type or "REAL",
    )
    conversation_service.save_state(db, call.id, state)

    if deterministic_output is not None:
        ai_output = deterministic_output
    else:
        ai_output = await ai_provider_service.generate_response(
            user_message=raw_input,
            conversation_history=history,
            state_slots=state.model_dump()
        )

    conversation_service.add_transcript(
        db=db,
        call_id=call.id,
        speaker="agent",
        message=ai_output.reply,
        intent=ai_output.detected_intent,
        confidence=ai_output.confidence
    )

    call.detected_intent = ai_output.detected_intent
    if ai_output.appointment_booked:
        call.booked_appointment = True
    if ai_output.action:
        call.call_summary = (call.call_summary or "") + f" [{ai_output.action}]"
    db.commit()

    await manager.broadcast("ai_replied", {
        "call_id": call.id,
        "call_sid": CallSid,
        "speaker": "agent",
        "message": ai_output.reply,
        "intent": ai_output.detected_intent,
        "action": ai_output.action,
        "booked": ai_output.appointment_booked,
        "call_ended": ai_output.call_ended,
        "call_type": call.call_type or "REAL",
        "conversation_state": state.model_dump(),
        "rag_grounded": ai_output.rag_grounded,
        "rag_sources": ai_output.rag_sources
    })

    if ai_output.call_ended:
        await conversation_service.finalize_call(
            db=db,
            call_id=call.id,
            final_intent=ai_output.detected_intent,
            booked=ai_output.appointment_booked,
            resolved=True
        )
        analytics = analytics_service.get_analytics(db)
        await manager.broadcast("call_ended", {
            "call_id": call.id,
            "call_sid": CallSid,
            "status": "completed",
            "duration": call.duration,
            "summary": call.call_summary,
            "analytics": analytics,
            "call_type": call.call_type or "REAL"
        })
        twiml = twilio_service.build_conversation_turn_twiml(
            reply_text=ai_output.reply,
            action_url="",
            end_call=True
        )
        return Response(content=twiml, media_type="application/xml")

    base_url = settings.PUBLIC_URL.rstrip("/")
    action_url = f"{base_url}/voice/process" if settings.PUBLIC_URL and not settings.PUBLIC_URL.startswith("http://localhost") else "/voice/process"

    transfer_num = (
        settings.TRANSFER_PHONE_NUMBER
        if (ai_output.transfer_requested and state.transfer_request_status == TRANSFER_READY)
        else None
    )
    twiml = twilio_service.build_conversation_turn_twiml(
        reply_text=ai_output.reply,
        action_url=action_url,
        end_call=False,
        transfer_number=transfer_num
    )
    return Response(content=twiml, media_type="application/xml")


@router.post("/voice/status", dependencies=[Depends(check_rate_limit)])
async def voice_call_status(
    request: Request,
    db: Session = Depends(get_db),
    CallSid: str = Form(...),
    CallStatus: str = Form(...),
    CallDuration: Optional[str] = Form(default=None)
):
    """
    Twilio Call Status Callback.
    Updates call records when call is ringing, in-progress, completed, or failed.
    """
    duration_sec = int(CallDuration.strip()) if CallDuration and CallDuration.strip().isdigit() else None
    logger.info(f"Call status callback: CallSid={CallSid}, Status={CallStatus}, Duration={duration_sec}")

    if CallSid in CALL_SILENCE_COUNTERS:
        del CALL_SILENCE_COUNTERS[CallSid]

    call = conversation_service.update_call_status(
        db=db,
        twilio_call_sid=CallSid,
        status=CallStatus,
        duration=duration_sec
    )

    if call and CallStatus in ["completed", "failed", "busy", "no-answer"]:
        await conversation_service.finalize_call(db, call.id)
        analytics = analytics_service.get_analytics(db)
        await manager.broadcast("call_ended", {
            "call_id": call.id,
            "call_sid": CallSid,
            "status": CallStatus,
            "duration": call.duration,
            "summary": call.call_summary,
            "analytics": analytics,
            "call_type": call.call_type or "REAL"
        })

    return Response(content="OK", status_code=200)


# ==============================================================================
# ZERO-CREDENTIAL DEMO & SIMULATION ENDPOINTS
# ==============================================================================

@router.post("/voice/simulate/start", dependencies=[Depends(check_rate_limit)])
async def simulate_call_start(
    caller_number: Optional[str] = Form(default="+1 (555) 234-5678"),
    db: Session = Depends(get_db)
):
    """
    Starts a DEMO simulated call session.
    Registers the call in SQLite with call_type='DEMO', emits greeting transcript,
    and broadcasts call_started event to WebSocket. Works 100% locally with zero credentials.
    """
    now_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    call_sid = f"DEMO-{now_ts}"
    call = conversation_service.get_or_create_call(
        db,
        twilio_call_sid=call_sid,
        caller_number=caller_number,
        call_type="DEMO"
    )
    greeting = settings.GREETING_MESSAGE

    conversation_service.add_transcript(
        db=db,
        call_id=call.id,
        speaker="agent",
        message=greeting,
        intent="general",
        confidence=1.0
    )

    await manager.broadcast("call_started", {
        "call_id": call.id,
        "call_sid": call_sid,
        "caller_number": caller_number,
        "greeting": greeting,
        "status": "in-progress",
        "call_type": "DEMO"
    })

    return {
        "call_id": call.id,
        "call_sid": call_sid,
        "caller_number": caller_number,
        "greeting": greeting,
        "status": "in-progress",
        "call_type": "DEMO"
    }


@router.post("/voice/simulate", dependencies=[Depends(check_rate_limit)])
async def simulate_call_turn(
    sim_data: WebCallSimulateRequest,
    db: Session = Depends(get_db)
):
    """
    Simulates a speech conversation turn in Zero-Credential Development Mode.
    Processes user speech via local fallback AI (or OpenAI if configured),
    persists transcripts in SQLite, and pushes live updates to the dashboard.
    """
    now_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    call_sid = sim_data.call_sid or f"DEMO-{now_ts}"
    caller_num = sim_data.caller_number or "+1 (555) 234-5678"

    call = conversation_service.get_or_create_call(
        db,
        twilio_call_sid=call_sid,
        caller_number=caller_num,
        call_type="DEMO"
    )

    history = conversation_service.get_history(db, call.id)

    conversation_service.add_transcript(
        db=db,
        call_id=call.id,
        speaker="customer",
        message=sim_data.user_speech,
        confidence=0.98
    )

    await manager.broadcast("transcript_received", {
        "call_id": call.id,
        "call_sid": call_sid,
        "speaker": "customer",
        "message": sim_data.user_speech,
        "call_type": "DEMO"
    })

    state = conversation_service.get_state(db, call.id)
    state, deterministic_output = process_state_turn(
        user_message=sim_data.user_speech,
        state=state,
        call_type="DEMO",
        timezone_name=sim_data.timezone,
    )
    conversation_service.save_state(db, call.id, state)

    if deterministic_output is not None:
        ai_output = deterministic_output
    else:
        ai_output = await ai_provider_service.generate_response(
            user_message=sim_data.user_speech,
            conversation_history=history,
            state_slots=state.model_dump()
        )

    conversation_service.add_transcript(
        db=db,
        call_id=call.id,
        speaker="agent",
        message=ai_output.reply,
        intent=ai_output.detected_intent,
        confidence=ai_output.confidence
    )

    call.detected_intent = ai_output.detected_intent
    if ai_output.appointment_booked:
        call.booked_appointment = True
    if ai_output.action:
        call.call_summary = (call.call_summary or "") + f" [{ai_output.action}]"
    db.commit()

    state_dict = state.model_dump()
    await manager.broadcast("ai_replied", {
        "call_id": call.id,
        "call_sid": call_sid,
        "speaker": "agent",
        "message": ai_output.reply,
        "intent": ai_output.detected_intent,
        "action": ai_output.action,
        "booked": ai_output.appointment_booked,
        "call_ended": ai_output.call_ended,
        "call_type": "DEMO",
        "conversation_state": state_dict,
        "rag_grounded": ai_output.rag_grounded,
        "rag_sources": ai_output.rag_sources
    })

    if ai_output.call_ended:
        conversation_service.update_call_status(db, call.twilio_call_sid, status="completed")
        await conversation_service.finalize_call(
            db,
            call.id,
            final_intent=ai_output.detected_intent,
            booked=ai_output.appointment_booked,
            resolved=True
        )
        analytics = analytics_service.get_analytics(db)
        await manager.broadcast("call_ended", {
            "call_id": call.id,
            "call_sid": call_sid,
            "status": "completed",
            "duration": call.duration,
            "summary": call.call_summary,
            "analytics": analytics,
            "call_type": "DEMO",
            "conversation_state": state_dict
        })

    return {
        "call_sid": call_sid,
        "call_type": "DEMO",
        "reply": ai_output.reply,
        "intent": ai_output.detected_intent,
        "action": ai_output.action,
        "appointment_booked": ai_output.appointment_booked,
        "transfer_requested": ai_output.transfer_requested,
        "call_ended": ai_output.call_ended,
        "conversation_state": state_dict,
        "rag_grounded": ai_output.rag_grounded,
        "rag_sources": ai_output.rag_sources
    }


@router.post("/voice/simulate/end/{call_sid}", dependencies=[Depends(check_rate_limit)])
async def simulate_call_end(
    call_sid: str,
    db: Session = Depends(get_db)
):
    """
    Manually ends a DEMO simulated call session.
    Computes duration, generates AI summary, updates SQLite status, and notifies WebSocket.
    """
    call = db.query(Call).filter(Call.twilio_call_sid == call_sid).first()
    if not call:
        call = conversation_service.get_or_create_call(db, twilio_call_sid=call_sid, call_type="DEMO")

    conversation_service.update_call_status(db, call_sid, status="completed")
    await conversation_service.finalize_call(db, call.id, resolved=True)
    analytics = analytics_service.get_analytics(db)

    await manager.broadcast("call_ended", {
        "call_id": call.id,
        "call_sid": call_sid,
        "status": "completed",
        "duration": call.duration,
        "summary": call.call_summary,
        "analytics": analytics,
        "call_type": "DEMO"
    })

    return {
        "status": "success",
        "call_status": "completed",
        "call_sid": call_sid,
        "duration": call.duration,
        "summary": call.call_summary,
        "call_type": "DEMO"
    }
