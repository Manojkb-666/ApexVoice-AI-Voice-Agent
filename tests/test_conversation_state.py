import datetime
from backend.app.services.datetime_parser import extract_date_and_time
from backend.app.services.conversation_state import (
    ConversationState,
    process_state_turn,
    classify_intent,
    INTENT_DEMO,
    INTENT_TRANSFER,
    BOOKING_AWAITING_CONFIRMATION,
    BOOKING_PENDING_CONFIRMATION,
    TRANSFER_READY,
    TRANSFER_FAILED,
)
from backend.app.services.conversation_service import conversation_service
from backend.app.config import settings

REF_DATE = datetime.date(2026, 11, 27)


def test_november_13_past_date_rejected_and_corrected_to_november_30():
    """Tests 1 & 3: November 13 (past) is rejected; correcting to November 30 sets 2026-11-30."""
    state = ConversationState()

    # Customer asks for demo on November 13 (in the past relative to 2026-11-27)
    state, out1 = process_state_turn(
        "I want a demo on November 13.",
        state,
        call_type="DEMO",
        reference_date=REF_DATE,
    )
    assert state.current_intent == INTENT_DEMO
    assert state.requested_demo_date is None
    assert "past" in out1.reply.lower()

    # Customer corrects to November 30
    state, out2 = process_state_turn(
        "Sorry, I mean November 30.",
        state,
        call_type="DEMO",
        reference_date=REF_DATE,
    )
    assert state.current_intent == INTENT_DEMO
    assert state.requested_demo_date == "2026-11-30"
    assert "2026-11-30" in out2.reply


def test_repeated_date_correction_replaces_old_date():
    """Test 2: Repeated date corrections replace old dates with no conflicting remnants."""
    state = ConversationState()

    state, _ = process_state_turn(
        "Schedule a demo for December 2 in the morning.",
        state,
        reference_date=REF_DATE,
    )
    assert state.requested_demo_date == "2026-12-02"
    assert state.requested_demo_time == "Morning"

    state, _ = process_state_turn(
        "Actually change that to December 5.",
        state,
        reference_date=REF_DATE,
    )
    assert state.requested_demo_date == "2026-12-05"

    state, out3 = process_state_turn(
        "Sorry, make it December 10 instead.",
        state,
        reference_date=REF_DATE,
    )
    assert state.requested_demo_date == "2026-12-10"
    assert "2026-12-10" in out3.reply
    assert "2026-12-02" not in out3.reply
    assert "2026-12-05" not in out3.reply


def test_end_of_month_and_relative_date_extraction():
    """Test 4: End-of-month, tomorrow, and next Monday date extraction."""
    res_eom = extract_date_and_time("End of this month", reference_date=REF_DATE)
    assert res_eom.parsed_date == "2026-11-30"
    assert res_eom.is_past is False

    res_tmr = extract_date_and_time("Tomorrow at 10 AM", reference_date=REF_DATE)
    assert res_tmr.parsed_date == "2026-11-28"
    assert res_tmr.parsed_time == "10:00 AM"

    # 2026-11-27 is Friday -> next Monday is 2026-11-30
    res_mon = extract_date_and_time("Next Monday at 2 PM", reference_date=REF_DATE)
    assert res_mon.parsed_date == "2026-11-30"
    assert res_mon.parsed_time == "2:00 PM"


def test_morning_time_preference_and_demo_intent_retention():
    """Tests 5 & 8: Morning preference and DEMO intent retention on date/time follow-up."""
    state = ConversationState()
    state, _ = process_state_turn("I would like a demo.", state, reference_date=REF_DATE)
    assert state.current_intent == INTENT_DEMO

    # Follow-up contains only date + time ("November 30th and morning"), must stay DEMO
    parsed = extract_date_and_time("November 30th and morning", reference_date=REF_DATE)
    assert classify_intent("November 30th and morning", state, parsed) == INTENT_DEMO

    state, out = process_state_turn("November 30th and morning", state, reference_date=REF_DATE)
    assert state.current_intent == INTENT_DEMO
    assert state.requested_demo_date == "2026-11-30"
    assert state.requested_demo_time == "Morning"
    assert state.booking_status == BOOKING_AWAITING_CONFIRMATION
    assert "2026-11-30" in out.reply
    assert "Morning" in out.reply


def test_demo_confirmation_sets_pending_confirmation_status():
    """Tests 6 & 7: Confirming demo sets PENDING_CONFIRMATION with honest wording."""
    state = ConversationState()
    state, _ = process_state_turn(
        "Book a demo for November 30 in the morning",
        state,
        reference_date=REF_DATE,
    )
    assert state.booking_status == BOOKING_AWAITING_CONFIRMATION

    state, out = process_state_turn("Yes, that is correct.", state, reference_date=REF_DATE)
    assert state.booking_status == BOOKING_PENDING_CONFIRMATION
    assert state.last_confirmed_preference == "2026-11-30 (Morning)"
    assert "recorded" in out.reply.lower()
    assert "confirm the availability" in out.reply.lower()
    assert "calendar is confirmed" not in out.reply.lower()


def test_human_transfer_demo_vs_real_and_failure():
    """Tests 9, 10 & 11: Human transfer in DEMO, REAL success, and REAL transfer failure."""
    # DEMO session: logs handoff as READY_FOR_TRANSFER without pretending PSTN transfer
    demo_state = ConversationState()
    demo_state, demo_out = process_state_turn(
        "Please transfer me to a human.",
        demo_state,
        call_type="DEMO",
        reference_date=REF_DATE,
    )
    assert demo_state.current_intent == INTENT_TRANSFER
    assert demo_state.transfer_request_status == TRANSFER_READY
    assert "demo session" in demo_out.reply.lower()

    # REAL session with invalid destination -> TRANSFER_FAILED
    bad_real_state = ConversationState()
    bad_real_state, bad_out = process_state_turn(
        "Please transfer me to a human.",
        bad_real_state,
        call_type="REAL",
        reference_date=REF_DATE,
        transfer_phone_number="invalid-placeholder",
    )
    assert bad_real_state.transfer_request_status == TRANSFER_FAILED
    assert bad_out.transfer_requested is False

    # REAL session with valid destination -> READY_FOR_TRANSFER
    ok_real_state = ConversationState()
    ok_real_state, ok_out = process_state_turn(
        "Please transfer me to a human.",
        ok_real_state,
        call_type="REAL",
        reference_date=REF_DATE,
        transfer_phone_number="+15559876543",
    )
    assert ok_real_state.transfer_request_status == TRANSFER_READY
    assert ok_out.transfer_requested is True


def test_conversation_state_persistence_and_demo_real_separation(client, db_session, monkeypatch):
    """Tests 11 & 12: State persists in SQLite across /voice/simulate turns and stays DEMO."""
    start = client.post("/voice/simulate/start", data={"caller_number": "+15550001111"}).json()
    sid = start["call_sid"]
    cid = start["call_id"]
    assert start["call_type"] == "DEMO"

    r1 = client.post(
        "/voice/simulate",
        json={"call_sid": sid, "user_speech": "I want to schedule a demo on November 30 at 10 AM"}
    ).json()
    assert r1["call_type"] == "DEMO"
    assert r1["conversation_state"]["requested_demo_date"] == "2026-11-30"
    assert r1["conversation_state"]["requested_demo_time"] == "10:00 AM"
    assert r1["conversation_state"]["booking_status"] == BOOKING_AWAITING_CONFIRMATION

    r2 = client.post(
        "/voice/simulate",
        json={"call_sid": sid, "user_speech": "Yes, please confirm"}
    ).json()
    assert r2["conversation_state"]["booking_status"] == BOOKING_PENDING_CONFIRMATION

    loaded_state = conversation_service.get_state(db_session, cid)
    assert loaded_state.booking_status == BOOKING_PENDING_CONFIRMATION
    assert loaded_state.requested_demo_date == "2026-11-30"

    # Verify REAL call with invalid transfer destination does NOT emit <Dial>
    monkeypatch.setattr(settings, "TRANSFER_PHONE_NUMBER", "")
    twiml_res = client.post(
        "/voice/process",
        data={"CallSid": "CA_FAIL_TRANSFER_01", "From": "+15552223333", "SpeechResult": "Transfer me to a human"}
    )
    assert twiml_res.status_code == 200
    assert "<Dial>" not in twiml_res.text
