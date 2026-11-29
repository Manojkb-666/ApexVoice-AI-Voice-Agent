import json
import logging
from typing import List, Set, Dict, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.app.services.deepgram_service import deepgram_service

logger = logging.getLogger("voice_agent.websocket")
router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"Dashboard WebSocket connected. Active clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        logger.info(f"Dashboard WebSocket disconnected. Active clients: {len(self.active_connections)}")

    async def broadcast(self, event_type: str, data: Dict[str, Any]):
        message = json.dumps({"event": event_type, "data": data})
        stale = set()
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.warning(f"Failed to send to client: {e}")
                stale.add(connection)
        for dead in stale:
            self.active_connections.discard(dead)

manager = ConnectionManager()

@router.websocket("/ws/dashboard")
async def dashboard_websocket_endpoint(websocket: WebSocket):
    """
    Real-time WebSocket connection for live dashboard monitor:
    Pushes call updates, transcripts, intent classifications, and audio waves.
    """
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive & handle incoming pings
            data = await websocket.receive_text()
            try:
                parsed = json.loads(data)
                if parsed.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except Exception:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.warning(f"WebSocket error: {e}")
        manager.disconnect(websocket)


@router.websocket("/ws/media-stream")
async def twilio_media_stream_endpoint(websocket: WebSocket):
    """
    Twilio Media Streams WebSocket endpoint:
    Receives raw mu-law 8kHz audio packets from Twilio phone calls for bi-directional streaming STT/TTS.
    """
    await websocket.accept()
    logger.info("Twilio Media Stream WebSocket connected.")
    try:
        while True:
            message_text = await websocket.receive_text()
            data = json.loads(message_text)
            event = data.get("event")

            if event == "connected":
                logger.info(f"Media stream connected: {data.get('protocol')}")
            elif event == "start":
                stream_sid = data.get("start", {}).get("streamSid")
                call_sid = data.get("start", {}).get("callSid")
                logger.info(f"Media stream started. StreamSid: {stream_sid}, CallSid: {call_sid}")
            elif event == "media":
                # Raw audio chunk (base64 encoded mu-law 8000Hz payload)
                # Forward to Deepgram Live Client when active
                pass
            elif event == "stop":
                logger.info("Media stream stopped.")
                break
    except WebSocketDisconnect:
        logger.info("Twilio Media Stream disconnected.")
    except Exception as e:
        logger.warning(f"Twilio Media Stream error: {e}")
