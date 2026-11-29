import os
import pytest
from backend.app.config import settings
from backend.app.services.openai_service import openai_service
from backend.app.services.deepgram_service import deepgram_service

# This test suite is strictly for LIVE end-to-end verification against real external APIs.
# It is skipped automatically if real keys are not provided.
LIVE_CREDENTIALS_AVAILABLE = bool(
    os.getenv("RUN_LIVE_TESTS") == "true" and
    settings.OPENAI_API_KEY and
    not settings.OPENAI_API_KEY.startswith("sk-your_")
)

@pytest.mark.skipif(not LIVE_CREDENTIALS_AVAILABLE, reason="Live external API test requires valid credentials and RUN_LIVE_TESTS=true")
@pytest.mark.asyncio
async def test_live_openai_gpt4o_mini():
    """Live integration test against the real OpenAI API."""
    res = await openai_service.generate_response(
        user_message="Hello, how much does the Starter plan cost?",
        conversation_history=[]
    )
    assert res.detected_intent == "pricing"
    assert "$29" in res.reply
