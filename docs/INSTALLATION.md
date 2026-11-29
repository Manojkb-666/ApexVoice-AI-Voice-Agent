# ApexVoice — Installation & Setup Guide (macOS)

## Prerequisites

- **macOS** with Python 3.11+ (verified on Python 3.14.6)
- **Ollama** installed for local LLM inference ([ollama.com](https://ollama.com))
- **Google Chrome** or **Microsoft Edge** (recommended for browser Web Speech API)

---

## 1. Install Ollama and Pull Llama 3.2

```bash
brew install ollama
ollama serve &
ollama pull llama3.2:3b
```

Verify the model is available:
```bash
ollama list
```

---

## 2. Set Up the Python Environment

From the project root (`/Users/manojkb/Downloads/AI-Voice-Agent`):

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
```

---

## 3. Configure Environment Variables

Copy the template file to `.env`:

```bash
cp .env.example .env
```

For **zero-credential local mode** (Ollama + Browser Dashboard + Open-Meteo live weather), the default values in `.env.example` work out of the box—no OpenAI, Deepgram, or Twilio keys are required.

To enable optional cloud services, set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`, `OPENAI_API_KEY`, or `DEEPGRAM_API_KEY` in `.env`. Never commit `.env` to version control.

---

## 4. Start the Application

### Option A: Startup Script
```bash
./start.sh
```

### Option B: Manual Uvicorn Command
```bash
source venv/bin/activate
export PYTHONPATH=.
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 5. Verify Running Services

- **Dashboard**: [http://localhost:8000/dashboard](http://localhost:8000/dashboard)
- **Health Check**: [http://localhost:8000/health](http://localhost:8000/health)
- **Swagger API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
