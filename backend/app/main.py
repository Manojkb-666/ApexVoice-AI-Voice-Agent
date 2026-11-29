import os
import asyncio
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse

from backend.app.config import settings
from backend.app.database import init_db
from backend.app.routes.health import router as health_router
from backend.app.routes.voice import router as voice_router
from backend.app.routes.calls import router as calls_router
from backend.app.routes.websocket import router as ws_router
from backend.app.routes.knowledge import router as kb_router
from backend.app.routes.live_data import router as live_data_router
from backend.app.security import verify_dashboard_auth
from backend.app.services.ollama_service import ollama_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("voice_agent")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database schema...")
    init_db()
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        asyncio.create_task(ollama_service.warm_up())
    logger.info(f"AI Voice Agent backend ready on {settings.HOST}:{settings.PORT}")
    yield
    await ollama_service.close()
    logger.info("Shutting down AI Voice Agent backend...")

app = FastAPI(
    title="ApexVoice - Production AI Customer Voice Agent",
    description="Enterprise-grade AI voice telephony platform integrating Twilio, OpenAI, and Deepgram.",
    version="1.1.0",
    lifespan=lifespan
)

# CORS setup - Strict & Compliant configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(health_router, tags=["Health & Status"])
app.include_router(voice_router, tags=["Twilio Voice Webhooks"])
app.include_router(calls_router, prefix="/api", tags=["Calls & Analytics API"])
app.include_router(ws_router, tags=["WebSockets"])
app.include_router(kb_router, prefix="/api", tags=["Knowledge Base Management"])
app.include_router(live_data_router, prefix="/api", tags=["Live Data Sources"])

# Path to frontend
BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
ASSETS_DIR = FRONTEND_DIR / "assets"

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

@app.get("/dashboard", dependencies=[Depends(verify_dashboard_auth)])
async def serve_dashboard():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Frontend index.html not found"}
