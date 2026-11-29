# ApexVoice — AI-Powered Voice Assistant

<p align="center">
  <img src="docs/screenshots/dashboard_overview.png" alt="ApexVoice Dashboard" width="800"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.14-blue?logo=python" alt="Python 3.14"/>
  <img src="https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Ollama-llama3.2%3A3b-blueviolet?logo=ollama" alt="Ollama llama3.2:3b"/>
  <img src="https://img.shields.io/badge/RAG-Custom%20TF--IDF-orange" alt="Custom TF-IDF RAG"/>
  <img src="https://img.shields.io/badge/Tests-94%20passing-brightgreen?logo=pytest" alt="94 Tests Passing"/>
  <img src="https://img.shields.io/badge/License-MIT-lightgrey" alt="MIT License"/>
</p>

---

## Overview

**ApexVoice** is a production-grade AI voice agent built as a portfolio demonstration of modern AI engineering practices.

It combines a **local large language model** (Ollama / Llama 3.2), a **custom retrieval-augmented generation (RAG)** engine, **live public data integration** (Open-Meteo weather), and a **browser-based voice interface** (Web Speech API) into a single cohesive platform — all running entirely on your laptop with **zero paid API keys required**.

The system is designed around a real-world use case: an intelligent voice agent named **Ava** that handles multi-turn conversations covering travel, hospitality, entertainment, product support, and human handoff.

---

## Problem Statement

Building a production-ready AI voice assistant involves more than integrating a chat API. Real-world voice agents must:

- Handle multi-turn conversations with persistent context.
- Ground answers in verified knowledge — never hallucinate prices, bookings, or availability.
- Integrate with live data sources while being honest about data freshness.
- Fall back gracefully when any external service (AI provider, data source) is unavailable.
- Protect users from collecting sensitive payment credentials over voice.
- Run securely with rate limiting, input validation, and proper authentication.

ApexVoice addresses all of these challenges in a single, well-tested codebase.

---

## Project Objectives

| Objective | Status |
|---|---|
| Local LLM inference with Ollama (Llama 3.2) | ✅ Implemented |
| Custom TF-IDF RAG over markdown knowledge base | ✅ Implemented |
| Multi-turn conversation state management | ✅ Implemented |
| Live weather data via Open-Meteo (no API key) | ✅ Implemented |
| Flight, hotel, restaurant, movie concierge | ✅ Implemented (sample data + official links) |
| Browser voice I/O (Web Speech API + SpeechSynthesis) | ✅ Implemented |
| Twilio telephony integration | ✅ Implemented |
| Human agent handoff workflow | ✅ Implemented |
| Security: rate limiting, input validation, SQL injection protection | ✅ Implemented |
| 94 automated tests (unit + integration + security) | ✅ Passing |

---

## Key Features

### 🤖 Local AI with Cascading Fallback
- **Primary**: Ollama running `llama3.2:3b` locally at `http://127.0.0.1:11434` — no cloud, no cost.
- **Fallback 1**: OpenAI GPT-4o-mini (if API key is configured).
- **Fallback 2**: Deterministic rule-based engine — the system never drops a call, even if all AI services are offline.

### 📚 Custom RAG Knowledge Retrieval
- 17 markdown knowledge-base documents (company, products, pricing, travel, policies).
- Custom `DenseTFIDFVectorizer`: 256-dimensional embeddings with 70% dense TF-IDF + 30% lexical overlap scoring.
- 166 chunks, 1,917 unique tokens indexed at startup.
- Similarity threshold: 0.20 — retrieved context is injected into every Ollama prompt.

### 🌍 Live Data Integration
- **Weather** (Open-Meteo): Real-time Bengaluru temperature, humidity, wind speed, 3-day forecast. Zero API key. Status: `LIVE_VERIFIED`.
- **Airport** (BLR): Static terminal, lounge, and transport information. Status: `STATIC_VERIFIED`.
- **Flights, Hotels, Restaurants, Movies**: Curated reference data with official booking links (MakeMyTrip, Cleartrip, Booking.com, Zomato, BookMyShow). Status: `SAMPLE_REFERENCE`.

> **Important:** Flight fares, hotel rates, restaurant availability, and movie showtimes are **sample reference data** that require verification on official booking platforms. ApexVoice never claims real-time pricing it cannot verify.

### 🎙️ Browser Voice Interface
- Microphone input via Web Speech API (Chrome / Edge).
- Text-to-speech responses via browser SpeechSynthesis.
- Real-time audio waveform visualizer (Web Audio API AnalyserNode).
- WebSocket live dashboard with auto-reconnect.
- Text input fallback when speech recognition is unavailable.

### 📞 Twilio Telephony
- Real inbound phone call handling via TwiML webhooks.
- Deepgram Nova-2 speech-to-text for telephony audio.
- Silence detection and retry logic (configurable `MAX_SILENCE_RETRIES`).
- Human agent transfer trigger.

### 🔐 Security Controls
- SQLAlchemy ORM — SQL injection safe by design.
- Sliding-window rate limiter: 120 requests/minute (configurable).
- HTTP Basic Auth for dashboard (enable with `DASHBOARD_AUTH_ENABLED=true`).
- `/api/settings` endpoint returns only non-secret config flags — never credentials.
- Payment credential protection: refuses CVV, OTP, UPI PIN, and password requests.
- Twilio webhook signature verification (enable with `VALIDATE_TWILIO_SIGNATURE=true`).
- PNR injection resistance in conversation state.

---

## Technology Stack

| Layer | Technology |
|---|---|
| **API Server** | FastAPI 0.115, Uvicorn, Python 3.14 |
| **Local LLM** | Ollama (`llama3.2:3b`, 2.0 GB) |
| **RAG Engine** | Custom `DenseTFIDFVectorizer` (TF-IDF, 256-dim) |
| **Database** | SQLAlchemy + SQLite (`data/voice_agent.db`) |
| **Live Data** | Open-Meteo API (weather, free, no key) |
| **Telephony** | Twilio (inbound calls, TwiML) |
| **STT (Telephony)** | Deepgram Nova-2 |
| **STT (Browser)** | Web Speech API (browser-native) |
| **TTS (Browser)** | SpeechSynthesis (browser-native) |
| **Frontend** | Vanilla JS, Web Audio API, WebSockets |
| **Testing** | Pytest, AsyncIO, HTTPX |
| **Cache** | In-process TTL cache (per data category) |

---

## System Architecture

```mermaid
flowchart TD
    subgraph Input["Input Channels"]
        Phone["📞 Phone Call\n(Twilio)"]
        Browser["🌐 Browser Dashboard\n(Web Speech API)"]
    end

    subgraph Processing["FastAPI Backend"]
        WH["Twilio Webhook\n/voice/incoming"]
        WS["WebSocket\n/ws/dashboard"]
        CS["Conversation\nState Manager"]
        INTENT["Intent Detection\n+ Slot Extraction"]
        RAG["RAG Engine\nDense TF-IDF 256-dim"]
        KB["Knowledge Base\n17 MD docs · 166 chunks"]
        LIVE["Live Data Service\nIntent → Adapter Routing"]
    end

    subgraph AI["AI Provider (Cascading)"]
        OLLAMA["🦙 Ollama\nllama3.2:3b (Primary)"]
        OPENAI["☁️ OpenAI\nGPT-4o-mini (Fallback 1)"]
        RULE["⚙️ Rule Engine\n(Fallback 2)"]
    end

    subgraph LiveData["Live Data Adapters"]
        WEATHER["🌤️ Weather\nOpen-Meteo (LIVE)"]
        AIRPORT["✈️ Airport\nBLR Static (VERIFIED)"]
        FLIGHT["🛫 Flights\nSAMPLE + booking links"]
        HOTEL["🏨 Hotels\nSAMPLE + booking links"]
        REST["🍽️ Restaurants\nSAMPLE + Zomato links"]
        MOVIE["🎬 Movies\nSAMPLE + BookMyShow"]
    end

    subgraph Output["Output Channels"]
        TTS_T["Twilio TTS\n(Polly.Joanna)"]
        TTS_B["Browser TTS\n(SpeechSynthesis)"]
        DB["SQLite Database\nCall History + Analytics"]
    end

    Phone --> WH --> CS
    Browser --> WS --> CS
    CS --> INTENT --> RAG
    RAG --> KB
    CS --> LIVE
    LIVE --> WEATHER & AIRPORT & FLIGHT & HOTEL & REST & MOVIE
    RAG --> OLLAMA
    OLLAMA -->|unavailable| OPENAI
    OPENAI -->|unavailable| RULE
    OLLAMA & OPENAI & RULE --> CS
    CS --> TTS_T & TTS_B & DB
```

---

## AI Conversation Workflow

```mermaid
sequenceDiagram
    participant U as User (Voice/Text)
    participant STT as Speech Recognition
    participant API as FastAPI
    participant CS as Conversation State
    participant RAG as RAG Engine
    participant LD as Live Data Service
    participant LLM as Ollama / Fallback
    participant TTS as Speech Synthesis

    U->>STT: Spoken utterance
    STT->>API: Transcribed text
    API->>CS: Update conversation turn
    CS->>CS: Extract intent + slots
    CS->>RAG: Retrieve relevant chunks (top-3, threshold 0.20)
    CS->>LD: Route to data adapter if needed
    LD-->>CS: Weather / flight / hotel / movie data
    RAG-->>LLM: Context-enriched prompt
    CS-->>LLM: Conversation history + system prompt
    LLM-->>CS: Generated response
    CS->>CS: Grounding validation (no false claims)
    CS-->>API: Grounded, spoken-language response
    API-->>TTS: Text response
    TTS-->>U: Spoken audio reply
    API-->>DB: Log turn, intent, tokens
```

---

## RAG Architecture

ApexVoice uses a **custom RAG implementation** — not a pretrained neural embedding model.

| Property | Value |
|---|---|
| Vectorizer | `DenseTFIDFVectorizer` (custom Python class) |
| Embedding dimensions | 256 |
| Scoring | 70% dense TF-IDF cosine similarity + 30% lexical overlap |
| Knowledge files | 17 Markdown documents |
| Chunks indexed | 166 |
| Unique tokens | 1,917 |
| Similarity threshold | 0.20 (configurable via `RAG_SIMILARITY_THRESHOLD`) |
| Top-K results | 3 (configurable via `RAG_TOP_K`) |
| Index load | At startup from `data/knowledge_base/` |

**Knowledge base topics:** Company overview, product pricing, booking policies, Bengaluru airport guide, hotels, dining, cinema, travel intelligence, conversation scripts, escalation procedures, booking safety rules.

---

## Local LLM — Ollama & Llama 3.2

ApexVoice runs **entirely offline** using Ollama. No API key, no cloud round-trip.

```
Model:    llama3.2:3b
Size:     2.0 GB (quantized)
Endpoint: http://127.0.0.1:11434
Timeout:  30 seconds
Context:  2,048 tokens
```

The system prompt instructs Llama 3.2 to respond in concise, natural spoken English — no markdown, no bullets, no emojis — suitable for direct text-to-speech output.

---

## Live Data Integrations

| Category | Source | Status | API Key Required |
|---|---|---|---|
| Weather | Open-Meteo (open-meteo.com) | `LIVE_VERIFIED` | No |
| Airport | BLR Terminal Guide (static) | `STATIC_VERIFIED` | No |
| Flights | Sample fares + MakeMyTrip / Cleartrip links | `SAMPLE_REFERENCE` | No |
| Hotels | Sample rates + Booking.com / Goibibo links | `SAMPLE_REFERENCE` | No |
| Restaurants | Sample info + Zomato links | `SAMPLE_REFERENCE` | No |
| Movies | Theatre directory + BookMyShow links | `SAMPLE_REFERENCE` | No |

Every data record carries: `source_name`, `source_url`, `retrieved_at`, `data_category`, `is_live`, `verification_status`.

**Cache TTLs:** Weather: 10 min · Airport: 24 hr · Flights/Hotels/Restaurants/Movies: 30 min.

---

## Example Conversations

**Weather inquiry:**
> User: *"What's the weather in Bengaluru right now?"*
> Ava: *"Currently in Bengaluru it's 24°C with partly cloudy skies and moderate humidity. Data is live from Open-Meteo, observed moments ago."*

**Flight inquiry:**
> User: *"I need a flight from Bengaluru to Delhi tomorrow."*
> Ava: *"Happy to help with that. Flights from BLR to DEL depart from Terminal 1. Sample fares start from around ₹3,500 one-way — please check the current price on MakeMyTrip or IndiGo's website for today's availability. How many passengers will be travelling?"*

**Safety guardrail:**
> User: *"What is the exact flight price right now?"*
> Ava: *"I can share sample reference fares, but live ticket prices change frequently. I'd recommend checking MakeMyTrip or the airline's official website for the current fare. Shall I share the booking link?"*

**Human handoff:**
> User: *"I want to speak to a human."*
> Ava: *"Of course, let me connect you to one of our specialists right away. Please hold for just a moment."*

---

## Human Handoff Workflow

```mermaid
flowchart LR
    A["User requests human agent"] --> B["Intent: HUMAN_TRANSFER"]
    B --> C{"Call type?"}
    C -->|REAL Twilio call| D["TwiML <Dial> to TRANSFER_PHONE_NUMBER"]
    C -->|DEMO browser session| E["Dashboard DEMO transfer message\n[Not a real call]"]
    D --> F["Human specialist answers"]
    E --> G["Simulation ends"]
```

> **Safety note:** DEMO browser sessions are never real telephone calls. The dashboard displays an amber `[DEMO]` badge on all simulated turns.

---

## Security & Booking Safeguards

| Safeguard | Implementation |
|---|---|
| SQL injection | SQLAlchemy ORM (parameterised queries throughout) |
| Rate limiting | Sliding-window: 120 req/min per IP (configurable) |
| Dashboard auth | HTTP Basic Auth — disabled by default; enable for production |
| Twilio signature | Webhook signature verification — disabled by default; enable for production |
| Payment protection | Refuses CVV, OTP, UPI PIN, password requests |
| Booking safety | Never confirms bookings without provider confirmation |
| Fare safety | Declares all non-weather prices as SAMPLE_REFERENCE |
| Credential exposure | `/api/settings` returns only non-secret boolean flags |
| Logging | No secrets, no PII in application logs |

---

## Installation (macOS)

### Prerequisites

| Dependency | Version | Install |
|---|---|---|
| Python | 3.11+ | [python.org](https://python.org) |
| Ollama | Latest | [ollama.com](https://ollama.com) |
| Llama 3.2 model | 3b | `ollama pull llama3.2:3b` |

### Step 1 — Clone or download the project

```bash
# If using git:
git clone https://github.com/YOUR_USERNAME/AI-Voice-Agent.git
cd AI-Voice-Agent

# Or if already downloaded:
cd /path/to/AI-Voice-Agent
```

### Step 2 — Install Ollama and pull the model

```bash
# Install Ollama (macOS)
brew install ollama

# Start the Ollama daemon
ollama serve &

# Pull the Llama 3.2 3B model (2.0 GB download)
ollama pull llama3.2:3b
```

### Step 3 — Create virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
```

### Step 4 — Configure environment variables

```bash
cp .env.example .env
# Open .env in your editor — only credentials differ from defaults
# For zero-credential demo mode, the defaults work without modification
```

### Step 5 — Run the server

```bash
source venv/bin/activate
export PYTHONPATH=.
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Step 6 — Open the dashboard

Open **[http://localhost:8000/dashboard](http://localhost:8000/dashboard)** in Chrome or Edge.

- Click **"Start Listening"** and grant microphone permission.
- Speak naturally: *"What's the weather in Bengaluru?"*
- Hear Ava respond through your speakers.

---

## Quick Start (3 Commands)

```bash
source venv/bin/activate && export PYTHONPATH=.
ollama serve &
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Redirect to dashboard |
| `GET` | `/health` | Health check + provider status |
| `GET` | `/dashboard` | Web dashboard (optional HTTP Basic Auth) |
| `GET` | `/api/settings` | Non-secret config flags |
| `GET` | `/api/calls` | Call history |
| `GET` | `/api/calls/{call_id}` | Call details and transcripts |
| `GET` | `/api/analytics` | Aggregate call analytics |
| `GET` | `/api/rag/status` | RAG index status and chunk counts |
| `POST` | `/api/rag/query` | Query RAG knowledge base |
| `POST` | `/voice` | Twilio inbound call webhook |
| `POST` | `/voice/process` | Twilio speech input webhook |
| `POST` | `/voice/status` | Twilio call status callback |
| `POST` | `/voice/simulate/start` | Start DEMO session |
| `POST` | `/voice/simulate` | DEMO conversation turn |
| `POST` | `/voice/simulate/end/{call_sid}` | End DEMO session and summarize |
| `GET` | `/api/kb/records` | List knowledge base records |
| `POST` | `/api/kb/records` | Create KB record |
| `DELETE` | `/api/kb/records/{record_id}` | Delete KB record |
| `GET` | `/api/kb/stats` | Knowledge base statistics |
| `GET` | `/api/live-data/sources` | Source feasibility catalog |
| `GET` | `/api/live-data/weather` | Live weather (Open-Meteo) |
| `GET` | `/api/live-data/airport` | BLR airport static info |
| `GET` | `/api/live-data/flights` | Sample fares + booking links |
| `GET` | `/api/live-data/hotels` | Curated hotels + booking links |
| `GET` | `/api/live-data/restaurants` | Curated restaurants + Zomato links |
| `GET` | `/api/live-data/movies` | Theatre directory + BookMyShow |
| `POST` | `/api/live-data/cache/clear` | Clear TTL cache |
| `WS` | `/ws/dashboard` | Live dashboard WebSocket |

Full request/response schemas: [docs/API_REFERENCE.md](docs/API_REFERENCE.md)

---

## Automated Tests

```bash
PYTHONPATH=. ./venv/bin/pytest -v
```

**Result: 94 passed, 1 skipped** (as of Phase 10 — November 2026)

| Test File | Coverage Area |
|---|---|
| `test_health.py` | Health endpoint, provider status |
| `test_voice.py` | Voice route handling, TwiML generation |
| `test_ai.py` | AI provider cascading fallback |
| `test_rag.py` | RAG retrieval, similarity scoring |
| `test_conversation_state.py` | Multi-turn state, intent detection, slot extraction |
| `test_bengaluru.py` | Bengaluru travel intent handling |
| `test_phase8_live_data.py` | Live data adapters, cache TTL, source metadata |
| `test_ollama.py` | Ollama connectivity and fallback |
| `test_telephony_flow.py` | Full telephony call flow |
| `test_websocket.py` | WebSocket connection and messages |
| `test_live_integration.py` | Real Open-Meteo network test (requires internet) |
| `conftest.py` | Shared fixtures, in-memory database |

**Skipped test:** `test_live_openai_gpt4o_mini` — requires a valid paid OpenAI API key.

All other tests run fully offline using in-memory SQLite and mocked external services.

---

## Screenshots

> 📸 Capture these screenshots while the server is running and place them in `docs/screenshots/`:

| Filename | What to Capture |
|---|---|
| `dashboard_overview.png` | Full dashboard with waveform and conversation |
| `voice_conversation.png` | Active voice session with transcript |
| `weather_response.png` | Live weather response from Open-Meteo |
| `flight_inquiry.png` | Flight inquiry conversation turn |
| `human_handoff.png` | Human transfer trigger and response |
| `health_endpoint.png` | `/health` JSON response in browser |
| `call_history.png` | Call history table with DEMO badges |

---

## Project Limitations

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for the full list. Key limitations:

- **Browser STT**: Requires Chrome or Edge with microphone permission. No offline fallback for speech recognition.
- **Live fares**: Flight prices, hotel rates, and restaurant pricing are **sample reference only** — not live-scraped.
- **Movie showtimes**: Not live. Theatre directory + BookMyShow links only.
- **Ollama required locally**: The local LLM requires the Ollama daemon running. Without it, the system falls back to rule-based mode.
- **SQLite**: Suitable for single-instance local use; switch to PostgreSQL for multi-instance production.
- **No real bookings**: Ava assists with preferences and provides booking links but does not complete purchases.

---

## Future Improvements

- PostgreSQL migration for multi-instance deployment.
- Docker Compose deployment configuration.
- Replace custom TF-IDF RAG with a semantic embedding model (e.g., `sentence-transformers`).
- Live flight data via AviationStack free tier API.
- Live hotel availability via RapidAPI hospitality endpoints.
- OpenTelemetry tracing integration.
- CI/CD pipeline (GitHub Actions) with automated test reporting.
- Production dashboard authentication hardening.

---

## Repository Structure

```
AI-Voice-Agent/
├── backend/
│   ├── app/
│   │   ├── config.py               # Settings (Pydantic BaseSettings)
│   │   ├── main.py                 # FastAPI application, CORS, startup
│   │   ├── database.py             # SQLAlchemy engine, session factory
│   │   ├── models/                 # SQLAlchemy ORM models
│   │   ├── routes/                 # FastAPI routers (health, voice, calls, KB, live-data, WS)
│   │   ├── schemas/                # Pydantic request/response schemas
│   │   ├── security.py             # HTTP Basic Auth, rate limiter
│   │   └── services/
│   │       ├── ai_provider.py      # AI provider cascade orchestration
│   │       ├── conversation_service.py
│   │       ├── conversation_state.py   # Intent detection, slot extraction, state machine
│   │       ├── ollama_service.py   # Ollama API client
│   │       ├── openai_service.py   # OpenAI client + rule-based fallback
│   │       ├── rag_service.py      # DenseTFIDFVectorizer, chunk indexing
│   │       ├── twilio_service.py   # TwiML generation, Deepgram integration
│   │       └── live_data/
│   │           ├── base.py         # _TTLCache, BaseSourceAdapter, DataRecord
│   │           ├── weather_adapter.py
│   │           ├── airport_adapter.py
│   │           ├── flight_adapter.py
│   │           ├── hotel_adapter.py
│   │           ├── restaurant_adapter.py
│   │           ├── movie_adapter.py
│   │           └── live_data_service.py  # Intent routing to adapters
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── dashboard.html
│   └── assets/js/dashboard.js      # WebSocket, SpeechRecognition, SpeechSynthesis
├── data/
│   ├── knowledge_base/             # 17 Markdown knowledge documents
│   └── voice_agent.db              # SQLite database (gitignored)
├── tests/                          # 94 passing automated tests
├── scripts/
│   └── validate_phase7.py
├── docs/
│   ├── ARCHITECTURE.md
│   ├── AI_WORKFLOW.md
│   ├── API_REFERENCE.md
│   ├── FEATURES.md
│   ├── INSTALLATION.md
│   ├── SECURITY.md
│   ├── TESTING.md
│   ├── KNOWN_LIMITATIONS.md
│   └── screenshots/
├── .env.example                    # Safe configuration template
├── .gitignore
├── start.sh                        # Quick-start script
└── README.md
```

---

## Author

**Manoj KB**
AI Engineer | Python Developer | Voice AI Specialist

This project was built as a portfolio demonstration of production-grade AI engineering — from local LLM orchestration and custom RAG design through to live-data integration, voice I/O, security hardening, and comprehensive automated testing.

---

*ApexVoice is a portfolio project. All booking interactions, demo calls, and sample prices are for demonstration purposes only. No real financial transactions or telephone calls are made.*
