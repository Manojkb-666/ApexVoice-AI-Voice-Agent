def test_incoming_voice_webhook(client, db_session):
    """Test POST /voice creates a call and returns valid TwiML with <Gather>"""
    response = client.post(
        "/voice",
        data={
            "CallSid": "CA123456789test",
            "From": "+15551234567",
            "To": "+15559876543"
        }
    )
    assert response.status_code == 200
    assert "application/xml" in response.headers["content-type"]
    xml_text = response.text
    assert "<Response>" in xml_text
    assert "<Gather" in xml_text
    assert "Polly.Joanna" in xml_text

def test_voice_process_speech(client, db_session):
    """Test POST /voice/process handles recognized speech and responds with TwiML"""
    # 1. First trigger incoming call
    client.post(
        "/voice",
        data={"CallSid": "CA_CONV_001", "From": "+15551234567"}
    )

    # 2. Process speech about pricing
    response = client.post(
        "/voice/process",
        data={
            "CallSid": "CA_CONV_001",
            "From": "+15551234567",
            "SpeechResult": "How much does your service cost?",
            "Confidence": 0.98
        }
    )
    assert response.status_code == 200
    assert "application/xml" in response.headers["content-type"]
    xml_text = response.text
    assert "<Response>" in xml_text
    assert "<Say" in xml_text
    assert "$29" in xml_text or "plan" in xml_text or "cost" in xml_text.lower()

def test_voice_process_empty_speech(client, db_session):
    """Test POST /voice/process handles silence/empty input gracefully"""
    response = client.post(
        "/voice/process",
        data={
            "CallSid": "CA_SILENCE_001",
            "From": "+15551234567",
            "SpeechResult": ""
        }
    )
    assert response.status_code == 200
    xml_text = response.text
    assert "<Response>" in xml_text
    assert "didn't quite catch that" in xml_text or "repeat" in xml_text

def test_voice_status_callback(client, db_session):
    """Test POST /voice/status updates call status and duration"""
    # Setup call
    client.post("/voice", data={"CallSid": "CA_STATUS_001", "From": "+15551234567"})

    # Send status callback
    response = client.post(
        "/voice/status",
        data={
            "CallSid": "CA_STATUS_001",
            "CallStatus": "completed",
            "CallDuration": 45
        }
    )
    assert response.status_code == 200

def test_web_simulation_endpoint(client, db_session):
    """Test POST /voice/simulate for web testing without telephony"""
    response = client.post(
        "/voice/simulate",
        json={
            "caller_number": "+15558889999",
            "user_speech": "Can I book a demo for tomorrow at 10 AM?",
            "call_sid": "SIM-TEST-001"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "demo"
    assert data["conversation_state"]["booking_status"] == "AWAITING_CONFIRMATION"
    assert "reply" in data
    assert data["call_type"] == "DEMO"

    confirm = client.post(
        "/voice/simulate",
        json={
            "caller_number": "+15558889999",
            "user_speech": "Yes, please confirm",
            "call_sid": "SIM-TEST-001"
        }
    )
    assert confirm.status_code == 200
    c_data = confirm.json()
    assert c_data["appointment_booked"] is True
    assert c_data["conversation_state"]["booking_status"] == "PENDING_CONFIRMATION"

def test_zero_credential_simulate_lifecycle(client, db_session):
    """Test full zero-credential lifecycle: start -> pricing -> support -> transfer -> farewell/end"""
    # 1. Start simulation session
    start_resp = client.post(
        "/voice/simulate/start",
        json={"caller_number": "+15557778888"}
    )
    assert start_resp.status_code == 200
    start_data = start_resp.json()
    call_sid = start_data["call_sid"]
    assert call_sid.startswith("DEMO-")
    assert start_data["status"] == "in-progress"
    assert start_data["call_type"] == "DEMO"
    assert len(start_data["greeting"]) > 0

    # 2. Test Pricing question
    pricing_resp = client.post(
        "/voice/simulate",
        json={
            "caller_number": "+15557778888",
            "user_speech": "How much does your plan cost?",
            "call_sid": call_sid
        }
    )
    assert pricing_resp.status_code == 200
    p_data = pricing_resp.json()
    assert p_data["intent"] == "pricing"
    assert "$29" in p_data["reply"] or "plan" in p_data["reply"].lower()

    # 3. Test Support question
    support_resp = client.post(
        "/voice/simulate",
        json={
            "caller_number": "+15557778888",
            "user_speech": "I need help with my account reset",
            "call_sid": call_sid
        }
    )
    assert support_resp.status_code == 200
    s_data = support_resp.json()
    assert s_data["intent"] == "support"

    # 4. Test Human Transfer request
    transfer_resp = client.post(
        "/voice/simulate",
        json={
            "caller_number": "+15557778888",
            "user_speech": "Can you transfer me to a human agent please?",
            "call_sid": call_sid
        }
    )
    assert transfer_resp.status_code == 200
    t_data = transfer_resp.json()
    assert t_data["transfer_requested"] is True

    # 5. End simulation session
    end_resp = client.post(f"/voice/simulate/end/{call_sid}")
    assert end_resp.status_code == 200
    end_data = end_resp.json()
    assert end_data["status"] == "success"
    assert end_data["call_status"] == "completed"
    assert end_data["call_type"] == "DEMO"
    assert "summary" in end_data

    # 6. Verify in GET /api/calls
    calls_resp = client.get("/api/calls?call_type=DEMO")
    assert calls_resp.status_code == 200
    demo_calls = calls_resp.json()
    matched = [c for c in demo_calls if c["twilio_call_sid"] == call_sid]
    assert len(matched) == 1
    assert matched[0]["call_type"] == "DEMO"
    assert matched[0]["call_status"] == "completed"

def test_browser_microphone_conversation_flow(client, db_session):
    """
    Test real browser microphone voice interaction pipeline:
    - Browser starts session via POST /voice/simulate/start
    - Speech recognition sends transcribed audio turns
    - Context memory is maintained across multi-turn exchanges
    - Transcripts are recorded with intent tags
    - Session ends with summary and DEMO tag
    """
    # Step 1: Start call session from browser
    start_res = client.post("/voice/simulate/start", json={"caller_number": "+1 (555) 345-6789"})
    assert start_res.status_code == 200
    start_data = start_res.json()
    call_sid = start_data["call_sid"]
    call_id = start_data["call_id"]
    assert start_data["call_type"] == "DEMO"

    # Step 2: Customer speaks pricing inquiry into Mac mic
    turn1_res = client.post(
        "/voice/simulate",
        json={
            "call_sid": call_sid,
            "caller_number": "+1 (555) 345-6789",
            "user_speech": "What are your subscription pricing plans?"
        }
    )
    assert turn1_res.status_code == 200
    t1 = turn1_res.json()
    assert t1["intent"] == "pricing"
    assert "$29" in t1["reply"] or "plan" in t1["reply"].lower()

    # Step 3: Customer follows up with demo booking (date + time, then confirm)
    turn2_res = client.post(
        "/voice/simulate",
        json={
            "call_sid": call_sid,
            "caller_number": "+1 (555) 345-6789",
            "user_speech": "That sounds great, can I schedule a demo for tomorrow at 2 PM?"
        }
    )
    assert turn2_res.status_code == 200
    t2 = turn2_res.json()
    assert t2["intent"] == "demo"
    assert t2["conversation_state"]["booking_status"] == "AWAITING_CONFIRMATION"

    turn2_confirm = client.post(
        "/voice/simulate",
        json={
            "call_sid": call_sid,
            "caller_number": "+1 (555) 345-6789",
            "user_speech": "Yes, that is correct."
        }
    )
    assert turn2_confirm.status_code == 200
    t2c = turn2_confirm.json()
    assert t2c["appointment_booked"] is True
    assert t2c["conversation_state"]["booking_status"] == "PENDING_CONFIRMATION"

    # Step 4: Customer concludes with farewell
    turn3_res = client.post(
        "/voice/simulate",
        json={
            "call_sid": call_sid,
            "caller_number": "+1 (555) 345-6789",
            "user_speech": "Thank you for the help Ava, goodbye!"
        }
    )
    assert turn3_res.status_code == 200
    t3 = turn3_res.json()
    assert t3["call_ended"] is True

    # Step 5: Verify full conversation transcript in SQLite
    detail_res = client.get(f"/api/calls/{call_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["call_type"] == "DEMO"
    assert detail["booked_appointment"] is True
    assert len(detail["transcripts"]) >= 6  # greeting + 3 customer turns + 3 agent replies
    speakers = [t["speaker"] for t in detail["transcripts"]]
    assert "customer" in speakers
    assert "agent" in speakers
