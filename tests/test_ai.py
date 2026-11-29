import pytest
from unittest.mock import AsyncMock, patch
from backend.app.services.openai_service import OpenAIService
from backend.app.services.conversation_service import conversation_service
from backend.app.services.analytics_service import analytics_service

@pytest.mark.asyncio
async def test_ai_fallback_intent_detection():
    service = OpenAIService()
    service.client = None # Force fallback engine

    # Test Pricing
    res_pricing = await service.generate_response("What is the price of the pro subscription?", [])
    assert res_pricing.detected_intent == "pricing"
    assert "$29" in res_pricing.reply or "$99" in res_pricing.reply

    # Test Demo Booking
    res_demo = await service.generate_response("I would like to schedule a demo", [])
    assert res_demo.detected_intent == "demo"
    assert res_demo.appointment_booked is True

    # Test Support Ticket
    res_support = await service.generate_response("The server is broken and throwing an error", [])
    assert res_support.detected_intent == "support"

    # Test Human Transfer
    res_transfer = await service.generate_response("Please transfer me to a human representative", [])
    assert res_transfer.detected_intent == "transfer"
    assert res_transfer.transfer_requested is True

def test_conversation_history_and_analytics(db_session):
    # Create call
    call = conversation_service.get_or_create_call(db_session, "CA_TEST_ANALYTICS", "+15553334444")
    assert call.id is not None

    # Add transcripts
    conversation_service.add_transcript(db_session, call.id, "customer", "Hi there", intent="general")
    conversation_service.add_transcript(db_session, call.id, "agent", "Hello! How can I help?", intent="general")

    history = conversation_service.get_history(db_session, call.id)
    assert len(history) == 2
    assert history[0]["speaker"] == "customer"
    assert history[1]["speaker"] == "agent"

    # Update call status
    conversation_service.update_call_status(db_session, "CA_TEST_ANALYTICS", "completed", duration=120)

    # Compute analytics
    analytics = analytics_service.get_analytics(db_session)
    assert analytics["total_calls"] >= 1
    assert analytics["completed_calls"] >= 1
    assert analytics["avg_duration_seconds"] >= 1
    assert "pricing" in analytics["intents"]
