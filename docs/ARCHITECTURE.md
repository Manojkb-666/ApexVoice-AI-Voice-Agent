# ApexVoice — System Architecture

## Overview

ApexVoice is a layered AI voice agent built on FastAPI, SQLAlchemy + SQLite, Ollama (`llama3.2:3b`), a custom 256-dimensional TF-IDF RAG engine, and a zero-cost live-data adapter layer. All core components run locally; external network calls are limited to the free Open-Meteo weather API and optional Twilio/Deepgram/OpenAI integrations.

---

## Component Diagram

```mermaid
flowchart TD
    subgraph Clients["Client Interfaces"]
        PHONE["Phone Call (Twilio PSTN)"]
        BROWSER["Browser Dashboard (Web Speech API + SpeechSynthesis)"]
    end

    subgraph FastAPI["FastAPI Backend (port 8000)"]
        ROUTES_VOICE["/voice, /voice/process, /voice/status, /voice/simulate/*"]
        ROUTES_WS["/ws/dashboard, /ws/media-stream"]
        ROUTES_API["/api/calls, /api/analytics, /api/settings, /api/rag/*, /api/kb/*, /api/live-data/*"]
        SECURITY["Security Layer (Rate Limiter + HTTP Basic Auth + Twilio Signature)"]
        CONV["Conversation Service (orchestration)"]
        STATE["Conversation State Manager (Intent, Slots, History)"]
        AI_PROV["AI Provider (Cascading Selection)"]
        RAG["RAG Service (DenseTFIDFVectorizer 256-dim)"]
        LIVE_SVC["Live Data Service (Intent -> Adapter Routing)"]
    end

    subgraph AI["AI Providers (Cascading)"]
        OLLAMA["Ollama llama3.2:3b (127.0.0.1:11434)"]
        OPENAI_FB["OpenAI GPT-4o-mini (Optional Fallback)"]
        RULE["Rule-Based Engine (Deterministic Fallback)"]
    end

    subgraph LiveAdapters["Live Data Adapters"]
        WX["WeatherAdapter (Open-Meteo, LIVE_VERIFIED)"]
        AP["AirportAdapter (BLR Guide, STATIC_VERIFIED)"]
        FL["FlightAdapter (SAMPLE_REFERENCE + Booking Links)"]
        HT["HotelAdapter (SAMPLE_REFERENCE + Booking Links)"]
        RS["RestaurantAdapter (SAMPLE_REFERENCE + Zomato Links)"]
        MV["MovieAdapter (SAMPLE_REFERENCE + BookMyShow Links)"]
    end

    subgraph Storage["Persistence"]
        KB["Knowledge Base (17 MD files, 166 chunks, KnowledgeRecord)"]
        DB["SQLite (data/voice_agent.db: Calls, Transcripts, KB)"]
    end

    PHONE --> ROUTES_VOICE
    BROWSER --> ROUTES_WS
    BROWSER --> ROUTES_API
    ROUTES_VOICE --> SECURITY
    SECURITY --> CONV
    CONV --> STATE
    STATE --> LIVE_SVC
    CONV --> RAG
    RAG --> KB
    LIVE_SVC --> WX
    LIVE_SVC --> AP
    LIVE_SVC --> FL
    LIVE_SVC --> HT
    LIVE_SVC --> RS
    LIVE_SVC --> MV
    CONV --> AI_PROV
    AI_PROV --> OLLAMA
    OLLAMA -->|unavailable| OPENAI_FB
    OPENAI_FB -->|no key or error| RULE
    CONV --> DB
```

---

## Layer Descriptions

### 1. Client Interfaces
- **Browser Dashboard** (`frontend/index.html`, `frontend/assets/js/dashboard.js`): Uses the browser Web Speech API (`SpeechRecognition`) for microphone input, `SpeechSynthesis` for spoken replies, Web Audio API (`AnalyserNode`) for waveform visualization, and WebSocket (`/ws/dashboard`) with auto-reconnect.
- **Telephony** (`backend/app/routes/voice.py`, `backend/app/services/twilio_service.py`): Handles Twilio TwiML webhooks (`/voice`, `/voice/process`, `/voice/status`) and optional media streams (`/ws/media-stream`) with Deepgram STT.

### 2. FastAPI Backend
Key modules in `backend/app/`:
- `security.py`: Sliding-window IP rate limiter (`API_RATE_LIMIT_PER_MINUTE=120`), optional HTTP Basic Auth (`verify_dashboard_auth`), and optional Twilio signature validation (`VALIDATE_TWILIO_SIGNATURE`).
- `services/conversation_service.py`: Coordinates a conversation turn across state management, live data, RAG retrieval, AI generation, and database logging.
- `services/conversation_state.py`: Extracts intents and structured slots (`process_state_turn`), maintains multi-turn state, and prevents PNR or payment credential injection.
- `services/ai_provider.py`: Orchestrates provider selection based on `AI_PROVIDER` (`auto`, `ollama`, `openai`, `rule_based`).
- `services/rag_service.py`: Implements `DenseTFIDFVectorizer` (256-dim) over the markdown knowledge base and SQLite `KnowledgeRecord` entries.
- `services/live_data/live_data_service.py`: Routes travel, hospitality, cinema, airport, and weather queries to the appropriate adapter using word-boundary matching.

### 3. AI Provider Cascade
Depending on `AI_PROVIDER` in `.env`:
- `ollama` (default in `config.py`): Uses Ollama `llama3.2:3b`; falls back to OpenAI (if configured) and then deterministic rule-based engine.
- `auto`: Probes Ollama first; if offline, falls back to OpenAI, then rule-based engine.
- `openai`: Uses OpenAI GPT-4o-mini; falls back to rule-based engine.
- `rule_based`: Uses the deterministic engine directly.

### 4. Persistence
- **SQLite** (`data/voice_agent.db`): Stores call records, transcript turns, analytics, and `KnowledgeRecord` rows via SQLAlchemy ORM (`backend/app/models/`).
- **Markdown Knowledge Base** (`data/knowledge_base/`): 17 `.md` files indexed at startup into 166 chunks and 1,917 unique tokens.
