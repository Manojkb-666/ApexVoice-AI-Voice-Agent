def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "endpoints" in data
    assert data["endpoints"]["voice_webhook"] == "/voice"
    assert data["endpoints"]["voice_process"] == "/voice/process"

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["healthy", "degraded"]
    assert data["database"] == "connected"
    assert "mode" in data
    assert "integrations" in data
    assert "twilio" in data["integrations"]
    assert "openai" in data["integrations"]
    assert "deepgram" in data["integrations"]
    assert "ollama" in data["integrations"]
    assert "ai_provider" in data
    assert "active_provider" in data["ai_provider"]

def test_dashboard_endpoint(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "ApexVoice" in response.text
    # Verify browser microphone and voice interaction controls are present
    assert "btnStartListening" in response.text
    assert "btnStopListening" in response.text
    assert "micStatusBanner" in response.text
    assert "simSpeechInput" in response.text
    # Verify AI Provider indicator elements
    assert "aiProviderBadge" in response.text
    assert "pillAIActiveProvider" in response.text
    assert "providerActiveModel" in response.text

def test_api_settings_endpoint(client):
    response = client.get("/api/settings")
    assert response.status_code == 200
    data = response.json()
    assert "agent_name" in data
    assert "business_name" in data

def test_api_calls_endpoint(client):
    response = client.get("/api/calls")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
