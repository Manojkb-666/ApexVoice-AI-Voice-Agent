# ApexVoice — Security & Safety Controls

## Implemented Safeguards

1. **SQL Injection Protection**
   - All database queries use SQLAlchemy ORM (`backend/app/models/`, `backend/app/routes/`), avoiding raw string-interpolated SQL.
2. **Rate Limiting**
   - `SlidingWindowRateLimiter` in `backend/app/security.py` enforces `API_RATE_LIMIT_PER_MINUTE` (default `120` requests/minute) on voice and simulation endpoints.
3. **Secret Hygiene**
   - `.env` is excluded by `.gitignore` and never returned in API responses.
   - `GET /api/settings` exposes only non-secret configuration flags.
4. **Payment & Credential Protection**
   - System prompts and state logic refuse requests involving CVVs, OTPs, UPI PINs, card numbers, or passwords.
5. **Booking & Price Honesty**
   - Ava never claims a flight, hotel, restaurant, or movie ticket is confirmed without provider verification.
   - Non-live travel/hospitality/cinema data is explicitly tagged `SAMPLE_REFERENCE` with official booking links.
6. **DEMO vs REAL Isolation**
   - Browser simulator sessions are tagged `DEMO` in SQLite and never initiate real PSTN phone calls or transfers.
7. **Prompt & PNR Injection Resistance**
   - `conversation_state.py` validates extracted slots and ignores injected PNR/booking confirmation claims in user input.

---

## Production Hardening Checklist

The following settings default to permissive local-development values in `backend/app/config.py` and **must** be hardened before public deployment:

| Setting | Local Default | Production Requirement |
|---|---|---|
| `DASHBOARD_AUTH_ENABLED` | `False` | Set `True` and configure strong `DASHBOARD_USERNAME` / `DASHBOARD_PASSWORD` |
| `VALIDATE_TWILIO_SIGNATURE` | `False` | Set `True` to reject forged Twilio webhook requests |
| CORS `allow_origins` (`main.py`) | `["*"]` | Restrict to your trusted frontend domain(s) |
| `DATABASE_URL` | `sqlite:///./data/voice_agent.db` | Migrate to managed PostgreSQL for multi-worker concurrency |
