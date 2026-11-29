from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from backend.app.database import get_db
from backend.app.config import settings
from backend.app.services.openai_service import openai_service
from backend.app.services.deepgram_service import deepgram_service
from backend.app.services.ai_provider import ai_provider_service

router = APIRouter()

@router.get("/")
def get_root_status():
    twilio_ok = bool(settings.TWILIO_ACCOUNT_SID and not settings.TWILIO_ACCOUNT_SID.startswith("AC_your_"))
    openai_ok = openai_service.is_configured()
    mode = "Production Telephony Mode" if (twilio_ok and openai_ok) else "Zero-Credential Development Mode"

    return {
        "status": "online",
        "service": "ApexVoice AI Customer Voice Agent",
        "version": "1.2.0",
        "mode": mode,
        "docs_url": "/docs",
        "dashboard_url": "/dashboard",
        "endpoints": {
            "health": "/health",
            "voice_webhook": "/voice",
            "voice_process": "/voice/process",
            "voice_status": "/voice/status",
            "voice_simulate": "/voice/simulate",
            "voice_simulate_start": "/voice/simulate/start",
            "voice_simulate_end": "/voice/simulate/end/{call_sid}",
            "calls_api": "/api/calls",
            "analytics_api": "/api/analytics",
            "settings_api": "/api/settings",
            "dashboard_websocket": "/ws/dashboard",
            "media_stream_websocket": "/ws/media-stream"
        }
    }

@router.get("/health")
async def get_health(db: Session = Depends(get_db)):
    db_healthy = False
    try:
        db.execute(text("SELECT 1"))
        db_healthy = True
    except Exception:
        db_healthy = False

    twilio_ok = bool(settings.TWILIO_ACCOUNT_SID and not settings.TWILIO_ACCOUNT_SID.startswith("AC_your_"))
    openai_ok = openai_service.is_configured()
    deepgram_ok = deepgram_service.is_configured()
    ai_status = await ai_provider_service.get_provider_status()

    mode = "Production Telephony Mode" if (twilio_ok and (openai_ok or ai_status["active_provider"] == "OLLAMA")) else "Zero-Credential Development Mode"

    from backend.app.services.rag_service import rag_service
    rag_diag = rag_service.get_diagnostics()

    return {
        "status": "healthy" if db_healthy else "degraded",
        "database": "connected" if db_healthy else "disconnected",
        "mode": mode,
        "integrations": {
            "twilio": twilio_ok,
            "openai": openai_ok,
            "deepgram": deepgram_ok,
            "ollama": ai_status["ollama_available"],
            "rag": rag_diag["status"] == "online"
        },
        "integration_details": {
            "twilio": "Configured (Real Telephony Active)" if twilio_ok else "Not Configured (Demo Mode Active)",
            "openai": "Configured (GPT-4o-mini Connected)" if openai_ok else "Not Configured (Local Fallback Brain Active)",
            "deepgram": "Configured (Nova-2 Connected)" if deepgram_ok else "Not Configured (Optional)",
            "ollama": f"Configured ({settings.OLLAMA_MODEL} Connected)" if ai_status["ollama_available"] else "Not Connected (Daemon Offline)",
            "rag": f"Indexed ({rag_diag['documents_indexed']} docs, {rag_diag['total_chunks']} chunks in memory & SQLite)"
        },
        "ai_provider": ai_status,
        "rag": rag_diag,
        "environment": settings.APP_ENV,
        "public_url": settings.PUBLIC_URL
    }
