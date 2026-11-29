from backend.app.routes.health import router as health_router
from backend.app.routes.voice import router as voice_router
from backend.app.routes.calls import router as calls_router
from backend.app.routes.websocket import router as ws_router

__all__ = ["health_router", "voice_router", "calls_router", "ws_router"]
