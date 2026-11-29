# ApexVoice — Implemented Features

This document lists only features verified as implemented in the current codebase.

## 1. Conversational AI & Fallback Architecture
- **Local LLM Primary**: Ollama integration (`backend/app/services/ollama_service.py`) configured for `llama3.2:3b` at `http://127.0.0.1:11434`.
- **Cascading Fallback** (`backend/app/services/ai_provider.py`): Automatically falls back from Ollama to OpenAI (`gpt-4o-mini` if configured) and finally to a deterministic rule-based intent engine so calls never fail when external services are offline.

## 2. Custom RAG & Knowledge Base
- **Dense TF-IDF Vectorizer** (`backend/app/services/rag_service.py`): Custom 256-dimensional `DenseTFIDFVectorizer` combining 70% dense cosine similarity and 30% lexical overlap.
- **Knowledge Corpus**: 17 markdown files in `data/knowledge_base/` (166 chunks, 1,917 unique tokens) plus SQLite `KnowledgeRecord` rows managed via `/api/kb/*`.
- **RAG Diagnostics**: `/api/rag/status`, `/api/rag/query`, and `/api/rag/reindex`.

## 3. Multi-Turn Conversation State
- **State Machine** (`backend/app/services/conversation_state.py`): `process_state_turn` tracks multi-turn context, slot filling (passengers, dates, routes, areas, ticket counts), and escalation state.
- **Safety Guards**: Rejects payment credential prompts (CVV, OTP, UPI PIN, passwords) and resists PNR/prompt injection.

## 4. Live-Data Source Adapter Architecture (Phase 8)
- **WeatherAdapter**: Real-time Bengaluru city and BLR airport weather plus 3-day forecast via Open-Meteo (`LIVE_VERIFIED`, zero API key, 10-minute TTL cache).
- **AirportAdapter**: Kempegowda International Airport (BLR) terminals, helplines, and BMTC Vayu Vajra transport (`STATIC_VERIFIED`, 24-hour TTL).
- **FlightAdapter, HotelAdapter, RestaurantAdapter, MovieAdapter**: Curated reference data (`SAMPLE_REFERENCE`, 30-minute TTL) with official booking links (MakeMyTrip, Cleartrip, Booking.com, Zomato, BookMyShow).
- **Reliability**: `_TTLCache` per category, 6-second request timeout, 1 retry limit, and honest unavailable/sample disclosures.

## 5. Browser Voice Dashboard & Telephony
- **Browser Dashboard** (`frontend/index.html`, `frontend/assets/js/dashboard.js`): Web Speech API (`SpeechRecognition`), `SpeechSynthesis` TTS, Web Audio API waveform visualizer, text fallback, and auto-reconnecting WebSocket (`/ws/dashboard`).
- **DEMO vs REAL Isolation**: Simulated browser conversations carry `DEMO` call tagging in SQLite and UI badges; Twilio webhooks (`/voice`, `/voice/process`, `/voice/status`) handle real telephony calls.
- **Human Handoff**: Detects escalation requests and triggers TwiML `<Dial>` on real calls or a clear DEMO handoff notice in browser simulations.
