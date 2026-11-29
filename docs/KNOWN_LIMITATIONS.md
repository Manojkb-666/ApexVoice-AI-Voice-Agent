# ApexVoice — Known Limitations

This document transparently lists current architectural and operational limitations:

1. **Custom TF-IDF RAG (Not Neural Embeddings)**:
   - `DenseTFIDFVectorizer` uses a 256-dimensional random-projection TF-IDF + lexical overlap scorer rather than transformer-based neural embeddings. Synonyms without shared stems may score lower.
2. **Sample Reference Travel/Hospitality/Cinema Data**:
   - Live airline fares, live hotel room inventory, live restaurant table availability, and live movie showtimes are **not** available via free public APIs without paid keys or prohibited scraping. They are returned as `SAMPLE_REFERENCE` with official booking links.
3. **Browser Speech-to-Text Dependency**:
   - Browser microphone transcription relies on the browser's Web Speech API (`SpeechRecognition`), which depends on browser vendor support (Chrome/Edge) and user microphone permissions. A text input fallback is provided.
4. **Automated Tests vs Physical Audio**:
   - The 94 passing pytest cases verify backend logic, state, RAG, APIs, WebSockets, and live Open-Meteo weather, but do not exercise physical Mac microphone or speaker hardware.
5. **Local Ollama Dependency**:
   - Running `llama3.2:3b` requires the Ollama daemon (`ollama serve`) running locally with ~2 GB RAM/VRAM available. When Ollama is stopped, ApexVoice falls back to OpenAI (if configured) or the deterministic rule-based engine.
6. **Intent Keyword Edge Cases**:
   - While word-boundary matching fixed substring collisions (such as `"hot"` in `"hotel"`), some phrasings (e.g., `"travel from X to Y"` without `"flight"` or `"fly"`) may not trigger `FLIGHT_SEARCH` in the deterministic state classifier.
7. **Single-Instance SQLite & In-Process Cache**:
   - SQLite (`data/voice_agent.db`) and `_TTLCache` are designed for single-process local/demo deployment, not multi-worker horizontal scaling.
8. **DEMO Transfers Are Simulated**:
   - Browser `[DEMO]` sessions never place real phone calls or connect to a live human call center.
