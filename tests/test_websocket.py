import json
import pytest

def test_dashboard_websocket_handshake_and_ping(client):
    """Verifies that the WebSocket endpoint /ws/dashboard accepts connections and responds to pings."""
    with client.websocket_connect("/ws/dashboard") as websocket:
        # Send heartbeat ping
        websocket.send_text(json.dumps({"type": "ping"}))
        # Receive pong response
        response_text = websocket.receive_text()
        data = json.loads(response_text)
        assert data.get("type") == "pong"
