# ApexVoice — AI Conversation Workflow

## End-to-End Voice Turn Sequence

```mermaid
sequenceDiagram
    participant U as User (Voice or Text)
    participant B as Browser Dashboard / Twilio
    participant API as FastAPI Route
    participant CS as Conversation State
    participant LD as Live Data Service
    participant RAG as RAG Engine (TF-IDF)
    participant LLM as Ollama / Fallback
    participant DB as SQLite Database

    U->>B: Speaks utterance
    B->>API: Transcribed text (or TwiML Gather)
    API->>CS: process_state_turn(user_message, state, call_type)
    CS->>CS: Detect intent and extract slots
    CS->>LD: Route to adapter if weather/travel/hospitality/cinema
    LD-->>CS: Structured DataRecord (status + source attribution)
    API->>RAG: Retrieve top-3 chunks (threshold 0.20)
    RAG-->>API: Grounded knowledge snippets
    API->>LLM: System prompt + state + live data + RAG + history
    LLM-->>API: Concise plain-English spoken reply
    API->>API: Grounding and booking-safety validation
    API->>DB: Persist turn, intent, and call metadata
    API-->>B: JSON / TwiML response + WebSocket update
    B-->>U: Spoken audio via SpeechSynthesis / Polly.Joanna
```

---

## Step-by-Step Pipeline

1. **Speech Input**:
   - In the browser dashboard, `SpeechRecognition` transcribes microphone audio into text (with text-input fallback).
   - Over Twilio telephony, caller speech is captured via TwiML `<Gather>` and posted to `/voice/process`.
2. **Intent & Slot Extraction** (`backend/app/services/conversation_state.py`):
   - `process_state_turn` classifies intents (pricing, demo booking, support, human transfer, weather, flights, airport, hotels, restaurants, movies, farewell) and extracts entities such as origin, destination, travel date, passenger count, area, and ticket count.
3. **Live-Data Routing** (`backend/app/services/live_data/live_data_service.py`):
   - Uses word-boundary regex matching so partial words (e.g., `"hot"` inside `"hotel"`) do not misroute to weather.
   - Weather queries call Open-Meteo (`LIVE_VERIFIED`). Airport queries return verified static BLR details (`STATIC_VERIFIED`). Flight, hotel, restaurant, and movie queries return `SAMPLE_REFERENCE` records with official booking links.
4. **RAG Retrieval** (`backend/app/services/rag_service.py`):
   - `DenseTFIDFVectorizer` computes a 256-dim dense vector plus lexical overlap (70% dense / 30% lexical) against 166 chunks from 17 markdown files and SQLite `KnowledgeRecord` rows.
   - Top 3 chunks meeting `RAG_SIMILARITY_THRESHOLD=0.20` are injected into the prompt.
5. **AI Provider Cascade** (`backend/app/services/ai_provider.py`):
   - Primary: `ollama_service` (`llama3.2:3b` at `http://127.0.0.1:11434`, 30s timeout).
   - Fallback 1: `openai_service` (`gpt-4o-mini`, if a valid `OPENAI_API_KEY` is configured).
   - Fallback 2: Deterministic rule-based engine (`_fallback_intent_engine`).
6. **Grounding & Booking Safety**:
   - System prompt and post-processing enforce that Ava never fabricates live fares, room availability, or showtimes, never confirms unverified bookings, and never asks for CVVs, OTPs, UPI PINs, or passwords.
7. **Output & Persistence**:
   - Plain spoken text (no markdown or emojis) is returned to the browser for `SpeechSynthesis` or wrapped in TwiML `<Say>` for Twilio, while SQLite and `/ws/dashboard` are updated.
