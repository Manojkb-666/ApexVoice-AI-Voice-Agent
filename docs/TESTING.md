# ApexVoice — Testing Guide

## Running the Automated Suite

From the project root:

```bash
PYTHONPATH=. ./venv/bin/pytest -v
```

## Latest Verified Result

- **94 passed, 1 skipped** (verified across Phase 9 and Phase 10; re-verified in Phase 12).
- **Skipped test**: `test_live_openai_gpt4o_mini` in `tests/test_live_integration.py` — skipped automatically when no paid `OPENAI_API_KEY` is configured.

## Test Coverage Breakdown

| Test File | Scope |
|---|---|
| `tests/test_health.py` | `/health`, root redirect, provider status reporting |
| `tests/test_voice.py` | Twilio `/voice` & `/voice/process` TwiML, `/voice/simulate/*`, rate limiting |
| `tests/test_ai.py` | Cascading AI provider fallback and response schema validation |
| `tests/test_rag.py` | `DenseTFIDFVectorizer`, chunking, retrieval relevance, `/api/rag/*` |
| `tests/test_conversation_state.py` | Multi-turn state retention, slot extraction, safety/PNR guards |
| `tests/test_bengaluru.py` | Bengaluru travel, dining, hotel, airport, and cinema scenarios |
| `tests/test_phase8_live_data.py` | Live-data adapters, TTL cache expiry, freshness classifications |
| `tests/test_ollama.py` | Ollama integration and deterministic fallback when offline |
| `tests/test_telephony_flow.py` | Multi-turn telephony flow and silence/escalation handling |
| `tests/test_websocket.py` | `/ws/dashboard` WebSocket connectivity and broadcast events |
| `tests/test_live_integration.py` | Real Open-Meteo weather integration + optional OpenAI live test |

## Automated vs Physical Verification

- Automated tests use FastAPI `TestClient`, in-memory SQLite, and mocked external APIs (except the live Open-Meteo test in `test_live_integration.py`).
- Automated tests **do not** verify physical Mac microphone capture, browser `SpeechRecognition` accuracy, or speaker `SpeechSynthesis` playback. Those require manual browser verification on `http://localhost:8000/dashboard`.
