import pytest
from unittest.mock import patch
from backend.app.config import settings
from backend.app.services.twilio_service import twilio_service
from backend.app.services.deepgram_service import deepgram_service
from backend.app.security import SlidingWindowRateLimiter

def test_multiturn_conversation_and_call_completion(client, db_session):
    """
    Simulates a full 3-turn telephone conversation:
    1. Incoming call -> Agent answers and gathers speech.
    2. Customer asks about pricing -> Agent quotes pricing and gathers next input.
    3. Customer says goodbye -> Agent responds with farewell, hangs up, and completes call.
    """
    call_sid = "CA_MULTITURN_999"

    # Turn 1: Caller dials in
    resp1 = client.post("/voice", data={"CallSid": call_sid, "From": "+15551234567"})
    assert resp1.status_code == 200
    assert "<Gather" in resp1.text

    # Turn 2: Customer asks pricing
    resp2 = client.post(
        "/voice/process",
        data={
            "CallSid": call_sid,
            "From": "+15551234567",
            "SpeechResult": "What plans and pricing do you offer?",
            "Confidence": 0.97
        }
    )
    assert resp2.status_code == 200
    assert "<Say" in resp2.text
    assert "<Gather" in resp2.text
    assert "$29" in resp2.text or "$99" in resp2.text

    # Turn 3: Customer concludes conversation
    resp3 = client.post(
        "/voice/process",
        data={
            "CallSid": call_sid,
            "From": "+15551234567",
            "SpeechResult": "That is all I needed, thank you. Goodbye!",
            "Confidence": 0.98
        }
    )
    assert resp3.status_code == 200
    assert "<Hangup" in resp3.text
    assert "Goodbye" in resp3.text or "Have a wonderful day" in resp3.text

def test_dtmf_digit_press_handling(client, db_session):
    """Verifies that keypad digit presses (DTMF) map to voice intents."""
    call_sid = "CA_DTMF_001"
    client.post("/voice", data={"CallSid": call_sid, "From": "+15551234567"})

    # Caller presses '1' for pricing
    resp = client.post(
        "/voice/process",
        data={
            "CallSid": call_sid,
            "From": "+15551234567",
            "Digits": "1"
        }
    )
    assert resp.status_code == 200
    assert "$29" in resp.text or "$99" in resp.text

def test_consecutive_silence_hangup_protection(client, db_session):
    """Verifies that consecutive silences trigger polite farewell hangup to save minutes."""
    call_sid = "CA_SILENCE_PROTECT_001"
    client.post("/voice", data={"CallSid": call_sid, "From": "+15551234567"})

    # Silence 1 -> Reprompts
    resp1 = client.post("/voice/process", data={"CallSid": call_sid, "SpeechResult": ""})
    assert resp1.status_code == 200
    assert "<Gather" in resp1.text

    # Silence 2 (reaches MAX_SILENCE_RETRIES=2) -> Hangs up
    resp2 = client.post("/voice/process", data={"CallSid": call_sid, "SpeechResult": ""})
    assert resp2.status_code == 200
    assert "<Hangup" in resp2.text
    assert "not receiving any input" in resp2.text or "goodbye" in resp2.text.lower()

def test_human_representative_transfer_flow(client, db_session):
    """
    Verifies that when a caller asks for a live human agent,
    the response dials the configured transfer phone number.
    """
    call_sid = "CA_TRANSFER_111"
    client.post("/voice", data={"CallSid": call_sid, "From": "+15551234567"})

    resp = client.post(
        "/voice/process",
        data={
            "CallSid": call_sid,
            "From": "+15551234567",
            "SpeechResult": "I need to talk to a human operator right now",
            "Confidence": 0.99
        }
    )
    assert resp.status_code == 200
    assert "<Dial>" in resp.text
    assert settings.TRANSFER_PHONE_NUMBER in resp.text

def test_security_no_secret_leakage_in_api(client):
    """
    Verifies that sensitive credentials (Twilio auth token, OpenAI API key, Deepgram key)
    are strictly excluded from all public REST responses.
    """
    resp = client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()
    assert "TWILIO_AUTH_TOKEN" not in data
    assert "OPENAI_API_KEY" not in data
    assert "DEEPGRAM_API_KEY" not in data
    assert isinstance(data["twilio_configured"], bool)
    assert isinstance(data["openai_configured"], bool)
    assert isinstance(data["deepgram_configured"], bool)

def test_rate_limiter_unit():
    """Unit test for SlidingWindowRateLimiter."""
    limiter = SlidingWindowRateLimiter(requests_per_minute=3)
    client_id = "test-ip-123"
    assert limiter.is_rate_limited(client_id) is False
    assert limiter.is_rate_limited(client_id) is False
    assert limiter.is_rate_limited(client_id) is False
    assert limiter.is_rate_limited(client_id) is True  # 4th request exceeds 3 req/min

def test_deepgram_service_mock_buffer():
    """Verifies Deepgram service configuration and behavior."""
    service = deepgram_service
    config = service.get_live_stream_config()
    assert config["encoding"] == "mulaw"
    assert config["sample_rate"] == 8000
    assert "nova-2" in config["model"]

def test_dashboard_auth_protection(client):
    """Verifies dashboard HTTP Basic authentication when enabled."""
    with patch.object(settings, "DASHBOARD_AUTH_ENABLED", True):
        with patch.object(settings, "DASHBOARD_USERNAME", "secureadmin"):
            with patch.object(settings, "DASHBOARD_PASSWORD", "secretpass"):
                # No auth -> 401
                resp_unauth = client.get("/dashboard")
                assert resp_unauth.status_code == 401

                # Bad auth -> 401
                resp_bad = client.get("/dashboard", auth=("wrong", "wrong"))
                assert resp_bad.status_code == 401

                # Correct auth -> 200
                resp_good = client.get("/dashboard", auth=("secureadmin", "secretpass"))
                assert resp_good.status_code == 200

def test_twilio_signature_validation_rejection(client):
    """Verifies that invalid signature is rejected with 403 when signature validation is enabled."""
    with patch.object(settings, "VALIDATE_TWILIO_SIGNATURE", True):
        with patch.object(settings, "TWILIO_AUTH_TOKEN", "mock_secret_token"):
            resp = client.post(
                "/voice",
                data={"CallSid": "CA_SIG_TEST", "From": "+15551234567"},
                headers={"X-Twilio-Signature": "invalid_fake_signature"}
            )
            assert resp.status_code == 403
