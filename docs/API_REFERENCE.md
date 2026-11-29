# ApexVoice — API Reference

All routes are served by FastAPI on `http://localhost:8000`. Interactive OpenAPI documentation is available at `/docs`.

---

## Health & Dashboard

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Redirects to `/dashboard` or returns root status |
| `GET` | `/health` | Returns backend health, active AI provider, and integration statuses |
| `GET` | `/dashboard` | Serves `frontend/index.html` (protected by HTTP Basic Auth when `DASHBOARD_AUTH_ENABLED=true`) |

---

## Voice & Simulation Routes

Rate-limited (`API_RATE_LIMIT_PER_MINUTE`, default `120` requests/min).

| Method | Path | Description |
|---|---|---|
| `POST` | `/voice` | Twilio inbound call webhook; returns TwiML greeting and `<Gather>` |
| `POST` | `/voice/process` | Twilio speech input webhook; processes turn and returns TwiML response |
| `POST` | `/voice/status` | Twilio call status callback (`completed`, `failed`, etc.) |
| `POST` | `/voice/simulate/start` | Starts a browser `DEMO` call session in SQLite |
| `POST` | `/voice/simulate` | Processes one `DEMO` conversation turn and returns AI reply + metadata |
| `POST` | `/voice/simulate/end/{call_sid}` | Ends a `DEMO` session and generates a call summary |

---

## Calls, Analytics, Settings & RAG (`/api`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/calls` | Lists recorded calls (`REAL` and `DEMO`) |
| `GET` | `/api/calls/{call_id}` | Returns full call detail and transcript turns |
| `POST` | `/api/calls/{call_id}/end` | Marks an active call as ended |
| `GET` | `/api/analytics` | Returns aggregate call metrics and intent breakdown |
| `GET` | `/api/settings` | Returns non-secret configuration flags (never exposes API keys or passwords) |
| `POST` | `/api/settings` | Updates runtime agent configuration |
| `GET` | `/api/rag/status` | Returns RAG index status, chunk count, and token count |
| `POST` | `/api/rag/query` | Runs a semantic + lexical RAG query and returns matching chunks |
| `POST` | `/api/rag/reindex` | Rebuilds the TF-IDF knowledge index from disk and SQLite |

---

## Knowledge Base Management (`/api/kb`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/kb/records` | Lists all SQLite `KnowledgeRecord` entries |
| `GET` | `/api/kb/records/{record_id}` | Retrieves a single knowledge record |
| `POST` | `/api/kb/records` | Creates a new knowledge record |
| `PUT` | `/api/kb/records/{record_id}` | Updates an existing knowledge record |
| `DELETE` | `/api/kb/records/{record_id}` | Deletes a knowledge record |
| `POST` | `/api/kb/import` | Imports markdown/text documents into the knowledge base |
| `GET` | `/api/kb/categories` | Lists available knowledge categories |
| `GET` | `/api/kb/stats` | Returns record and chunk statistics |

---

## Live Data Sources (`/api/live-data`)

| Method | Path | Query Parameters | Description |
|---|---|---|---|
| `GET` | `/api/live-data/sources` | — | Returns source feasibility catalog and cache policies (`paid_apis_used: false`) |
| `GET` | `/api/live-data/weather` | `location` (`city` \| `airport`) | Fetches live Bengaluru weather from Open-Meteo (`LIVE_VERIFIED`) |
| `GET` | `/api/live-data/airport` | `include_weather` (`bool`) | Returns BLR airport terminal, helpline, and BMTC info (`STATIC_VERIFIED`) |
| `GET` | `/api/live-data/flights` | `origin`, `destination`, `date`, `airline`, `passengers` | Returns sample fare range and official airline booking links (`SAMPLE_REFERENCE`) |
| `GET` | `/api/live-data/hotels` | `area`, `budget_max`, `star` | Returns curated Bengaluru hotels and booking links (`SAMPLE_REFERENCE`) |
| `GET` | `/api/live-data/restaurants` | `area`, `cuisine`, `vegetarian` | Returns curated Bengaluru restaurants and Zomato/Dineout links (`SAMPLE_REFERENCE`) |
| `GET` | `/api/live-data/movies` | `area`, `language`, `screen_type` | Returns Bengaluru cinema locations and BookMyShow links (`SAMPLE_REFERENCE`) |
| `POST` | `/api/live-data/cache/clear` | — | Clears the in-process TTL cache |

---

## WebSockets

| Protocol | Path | Description |
|---|---|---|
| `WS` | `/ws/dashboard` | Streams live call events, transcripts, and state updates to the dashboard |
| `WS` | `/ws/media-stream` | Handles Twilio Media Streams audio WebSocket connections |
