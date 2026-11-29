import pytest
import json
import httpx
from unittest.mock import patch, MagicMock, AsyncMock
from backend.app.services.ollama_service import OllamaService
from backend.app.services.ai_provider import AIProviderService
from backend.app.config import settings

@pytest.mark.asyncio
async def test_ollama_successful_response():
    """
    Test OllamaService parsing a valid JSON response from local /api/chat.
    """
    service = OllamaService(base_url="http://127.0.0.1:11434", model="llama3.2:3b")

    mock_ollama_payload = {
        "model": "llama3.2:3b",
        "message": {
            "role": "assistant",
            "content": json.dumps({
                "reply": "Our CloudSync Starter plan is $29 per month and Pro is $99 per month.",
                "detected_intent": "pricing",
                "confidence": 0.98,
                "action": "Pricing Information Provided",
                "call_resolved": True,
                "appointment_booked": False,
                "transfer_requested": False,
                "call_ended": False,
                "summary_note": "Customer asked about pricing"
            })
        },
        "done": True
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_ollama_payload

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        output = await service.generate_response(
            user_message="How much does CloudSync cost?",
            conversation_history=[]
        )

        assert output is not None
        assert output.detected_intent == "pricing"
        assert "$29" in output.reply
        assert output.confidence == 0.98
        assert output.appointment_booked is False
        assert output.call_ended is False


@pytest.mark.asyncio
async def test_ollama_markdown_wrapped_json_response():
    """
    Test OllamaService parsing JSON when LLM wraps it in markdown ```json ... ``` blocks.
    """
    service = OllamaService(base_url="http://127.0.0.1:11434", model="llama3.2:3b")

    raw_json = json.dumps({
        "reply": "I have booked a demo for you tomorrow at 10 AM.",
        "detected_intent": "demo",
        "confidence": 0.95,
        "action": "Demo Scheduled",
        "appointment_booked": True,
        "transfer_requested": False,
        "call_ended": False
    })
    wrapped_content = f"```json\n{raw_json}\n```"

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "llama3.2:3b",
        "message": {"role": "assistant", "content": wrapped_content}
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        output = await service.generate_response(
            user_message="Book a demo for tomorrow morning",
            conversation_history=[]
        )
        assert output is not None
        assert output.detected_intent == "demo"
        assert output.appointment_booked is True


@pytest.mark.asyncio
async def test_ollama_unavailable_falls_back():
    """
    Test graceful fallback when local Ollama daemon is not running (ConnectError).
    """
    ai_provider = AIProviderService()

    with patch("httpx.AsyncClient.post", side_effect=httpx.ConnectError("Connection refused")):
        output = await ai_provider.generate_response(
            user_message="What are your prices?",
            conversation_history=[]
        )
        # Should gracefully return rule-based fallback response, not raise exception
        assert output is not None
        assert output.detected_intent == "pricing"
        assert "$29" in output.reply


@pytest.mark.asyncio
async def test_ollama_timeout_falls_back():
    """
    Test graceful fallback when Ollama inference exceeds timeout threshold.
    """
    ai_provider = AIProviderService()

    with patch("httpx.AsyncClient.post", side_effect=httpx.TimeoutException("Request timed out")):
        output = await ai_provider.generate_response(
            user_message="I need help with my account error",
            conversation_history=[]
        )
        # Should gracefully return rule-based fallback
        assert output is not None
        assert output.detected_intent == "support"


@pytest.mark.asyncio
async def test_ollama_malformed_json_falls_back():
    """
    Test graceful fallback when Ollama produces invalid / unparseable output.
    """
    ai_provider = AIProviderService()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "llama3.2:3b",
        "message": {"role": "assistant", "content": "This is plain text, not valid JSON."}
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        output = await ai_provider.generate_response(
            user_message="Can you transfer me to a human representative?",
            conversation_history=[]
        )
        # Fallback engine triggers transfer
        assert output is not None
        assert output.transfer_requested is True


@pytest.mark.asyncio
async def test_ollama_multi_turn_conversation_context():
    """
    Test that OllamaService sends historical conversation turns in the chat payload.
    """
    service = OllamaService(base_url="http://127.0.0.1:11434", model="llama3.2:3b")

    history = [
        {"speaker": "customer", "message": "Hi Ava, what do you offer?"},
        {"speaker": "agent", "message": "We offer CloudSync Pro for automated multi-cloud data sync."},
        {"speaker": "customer", "message": "Does it support real-time failover?"}
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "llama3.2:3b",
        "message": {
            "role": "assistant",
            "content": json.dumps({
                "reply": "Yes, our Pro plan supports real-time failover with a 24/7 SLA.",
                "detected_intent": "general",
                "confidence": 0.95
            })
        }
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        await service.generate_response(
            user_message="How much is that plan?",
            conversation_history=history
        )

        assert mock_post.called
        call_kwargs = mock_post.call_args[1]
        sent_messages = call_kwargs["json"]["messages"]

        # Verify system prompt + history + current message
        assert sent_messages[0]["role"] == "system"
        # History turns
        history_contents = [m["content"] for m in sent_messages]
        assert "Hi Ava, what do you offer?" in history_contents
        assert "We offer CloudSync Pro for automated multi-cloud data sync." in history_contents
        assert "How much is that plan?" == sent_messages[-1]["content"]


@pytest.mark.asyncio
async def test_ollama_input_length_truncation_security():
    """
    Test that oversized user messages are safely truncated to protect local model memory.
    """
    service = OllamaService(base_url="http://127.0.0.1:11434", model="llama3.2:3b")
    giant_input = "A" * 5000

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "llama3.2:3b",
        "message": {"role": "assistant", "content": json.dumps({"reply": "I heard you."})}
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        await service.generate_response(user_message=giant_input, conversation_history=[])

        call_kwargs = mock_post.call_args[1]
        sent_user_msg = call_kwargs["json"]["messages"][-1]["content"]
        assert len(sent_user_msg) <= 1000


@pytest.mark.asyncio
async def test_ai_provider_status_diagnostics():
    """
    Test get_provider_status reports accurate telemetry for UI and /health.
    """
    ai_provider = AIProviderService()

    # When Ollama is offline
    with patch("httpx.AsyncClient.get", side_effect=httpx.ConnectError("Offline")):
        status = await ai_provider.get_provider_status()
        assert status["ollama_available"] is False
        assert status["active_provider"] == "RULE_BASED"
        assert status["status"] in ["online", "fallback"]

    # When Ollama is online with llama3.2:3b
    mock_tags_resp = MagicMock()
    mock_tags_resp.status_code = 200
    mock_tags_resp.json.return_value = {
        "models": [{"name": "llama3.2:3b:latest"}]
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_tags_resp
        status = await ai_provider.get_provider_status()
        assert status["ollama_available"] is True
        assert status["ollama_model_present"] is True
        assert status["active_provider"] == "OLLAMA"
        assert status["active_model"] == settings.OLLAMA_MODEL


@pytest.mark.asyncio
async def test_ollama_empty_reply_triggers_fallback():
    """
    Test that empty or missing 'reply' JSON from Ollama triggers rule-based fallback
    instead of returning an empty or generic placeholder string.
    """
    ai_provider = AIProviderService()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "model": "llama3.2:3b",
        "message": {"role": "assistant", "content": json.dumps({"reply": "   ", "detected_intent": "pricing"})}
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        output = await ai_provider.generate_response(
            user_message="How much does your service cost?",
            conversation_history=[]
        )
        assert output is not None
        assert output.detected_intent == "pricing"
        assert "$29" in output.reply or "confirmation" in output.reply.lower()


def test_ollama_hallucination_safeguards_and_turn_rule():
    """
    Verify system prompt includes strict anti-hallucination rules, sample/demo distinction,
    and avoids repeating greetings on follow-up turns.
    """
    service = OllamaService()
    first_prompt = service._build_system_prompt(has_history=False)
    followup_prompt = service._build_system_prompt(has_history=True)

    assert "SAMPLE / DEMO" in first_prompt or "demo reference only" in first_prompt
    assert "NEVER invent" in first_prompt
    assert "confirmation" in first_prompt.lower()
    assert "do NOT repeat your greeting" in followup_prompt


@pytest.mark.asyncio
async def test_ollama_warmup_safe_when_offline():
    """
    Verify warm_up() handles offline Ollama daemon gracefully without raising.
    """
    service = OllamaService(base_url="http://127.0.0.1:11434", model="llama3.2:3b")
    with patch("httpx.AsyncClient.get", side_effect=httpx.ConnectError("Offline")):
        ok = await service.warm_up()
        assert ok is False
    await service.close()
