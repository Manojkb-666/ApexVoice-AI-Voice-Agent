import logging
from typing import Optional, Dict, Any
import httpx
from backend.app.config import settings

logger = logging.getLogger("voice_agent.deepgram")

class DeepgramService:
    def __init__(self):
        self.api_key = settings.DEEPGRAM_API_KEY
        self.rest_url = "https://api.deepgram.com/v1/listen"
        self.streaming_url = "wss://api.deepgram.com/v1/listen"

    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("your_"))

    async def transcribe_audio_buffer(
        self,
        audio_bytes: bytes,
        mimetype: str = "audio/wav"
    ) -> Optional[Dict[str, Any]]:
        """
        Transcribe an audio buffer using Deepgram Nova-2 REST API.
        """
        if not self.is_configured():
            logger.info("Deepgram API key not configured; skipping Deepgram REST transcription.")
            return None

        headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": mimetype
        }
        params = {
            "model": "nova-2",
            "smart_format": "true",
            "punctuate": "true",
            "language": "en"
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    self.rest_url,
                    params=params,
                    headers=headers,
                    content=audio_bytes
                )
                if response.status_code == 200:
                    data = response.json()
                    transcript = (
                        data.get("results", {})
                        .get("channels", [{}])[0]
                        .get("alternatives", [{}])[0]
                        .get("transcript", "")
                    )
                    confidence = (
                        data.get("results", {})
                        .get("channels", [{}])[0]
                        .get("alternatives", [{}])[0]
                        .get("confidence", 0.95)
                    )
                    return {"transcript": transcript, "confidence": confidence}
                else:
                    logger.error(f"Deepgram returned error code {response.status_code}: {response.text}")
                    return None
        except Exception as e:
            logger.error(f"Error connecting to Deepgram: {e}")
            return None

    async def transcribe_audio_url(self, audio_url: str) -> Optional[Dict[str, Any]]:
        """
        Transcribe remote audio URL (e.g. Twilio recording callback) using Deepgram.
        """
        if not self.is_configured():
            return None

        headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json"
        }
        params = {
            "model": "nova-2",
            "smart_format": "true",
            "punctuate": "true",
            "language": "en"
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    self.rest_url,
                    params=params,
                    headers=headers,
                    json={"url": audio_url}
                )
                if response.status_code == 200:
                    data = response.json()
                    alt = data["results"]["channels"][0]["alternatives"][0]
                    return {"transcript": alt["transcript"], "confidence": alt["confidence"]}
                return None
        except Exception as e:
            logger.error(f"Error calling Deepgram URL transcription: {e}")
            return None

    def get_live_stream_config(self) -> Dict[str, Any]:
        """
        Returns parameters for real-time Twilio Media Streams (mulaw 8000Hz).
        """
        return {
            "encoding": "mulaw",
            "sample_rate": 8000,
            "channels": 1,
            "model": "nova-2-phonecall",
            "endpointing": 300,
            "interim_results": False
        }

deepgram_service = DeepgramService()
