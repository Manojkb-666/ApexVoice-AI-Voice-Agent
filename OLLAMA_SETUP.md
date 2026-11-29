# ApexVoice – Ollama Local AI Brain Setup Guide

ApexVoice supports a 100% private, locally running LLM powered by **Ollama**. This enables intelligent, conversational voice reasoning on your Mac without external API keys, subscriptions, or outbound internet requests for conversation inference.

---

## 1. Architecture Overview

ApexVoice implements a multi-tier **AI Provider Architecture**:
1. **Ollama Local LLM (Primary)**: Runs on your local machine (`http://127.0.0.1:11434`), generating structured conversation turns, intent detection, and summaries.
2. **OpenAI Cloud LLM (Optional Alternative)**: GPT-4o-mini can be used when cloud inference is preferred.
3. **Rule-Based Engine (Deterministic Zero-Crash Fallback)**: Built-in local fallback engine that automatically activates if Ollama is unreachable, times out, or encounters errors.

```
                  ┌──────────────────────────────────────────────┐
                  │          FastAPI Voice Agent Brain           │
                  │             (AI Provider Router)             │
                  └──────────────────────┬───────────────────────┘
                                         │
                 ┌───────────────────────┼───────────────────────┐
                 │                       │                       │
                 ▼                       ▼                       ▼
      ┌─────────────────────┐ ┌─────────────────────┐ ┌─────────────────────┐
      │   Ollama Local LLM  │ │    OpenAI Cloud     │ │  Rule-Based Engine  │
      │   (llama3.2:3b)     │ │    (GPT-4o-mini)    │ │   (Local Fallback)  │
      │  http://127.0.0.1   │ │    api.openai.com   │ │    Always Online    │
      └─────────────────────┘ └─────────────────────┘ └─────────────────────┘
```

---

## 2. Installation on macOS

### Option A: Install via Homebrew (Recommended)
```bash
brew install ollama
```

### Option B: Download Direct Installer
1. Visit [https://ollama.com/download](https://ollama.com/download)
2. Download and launch **Ollama-darwin.zip**.
3. Drag Ollama to your **Applications** folder.

---

## 3. Starting Ollama and Pulling the Model

### Step 1: Start the Ollama Daemon
Open a Terminal tab:
```bash
ollama serve
```
*(If Ollama was installed via the desktop app, it typically runs in the menu bar automatically).*

### Step 2: Download the Recommended Model
In a second Terminal tab, download `llama3.2:3b` (fast, lightweight 3B parameter model optimized for dialogue):
```bash
ollama pull llama3.2:3b
```

Alternatively, you can run and test it interactively:
```bash
ollama run llama3.2:3b
```
*(Type `/bye` to exit the interactive prompt).*

### Supported Models
You can configure any Ollama model in your settings. Recommended models:
- **`llama3.2:3b`** (Recommended): ~2.0 GB VRAM, ultra-low latency, optimal for real-time speech.
- **`llama3.2:1b`**: ~1.3 GB, extremely fast on entry-level Macs.
- **`llama3.1:8b`**: ~4.7 GB, high reasoning capability for complex domains.
- **`mistral:7b`**: ~4.1 GB, excellent general conversational performance.

---

## 4. Configuration in ApexVoice

In your `.env` configuration file:
```ini
# -------------------------------------------------------------
# AI Provider Architecture
# -------------------------------------------------------------
# Options:
# - auto:       Uses Ollama if running; if offline, checks OpenAI, then fallback
# - ollama:     Prioritizes local Ollama model
# - openai:     Prioritizes OpenAI API
# - rule_based: Uses fast deterministic local fallback
AI_PROVIDER=auto

# -------------------------------------------------------------
# Ollama Local LLM Settings
# -------------------------------------------------------------
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_TIMEOUT_SECONDS=8.0
```

---

## 5. Verifying Connectivity

### Test 1: Check Local Daemon Status via curl
```bash
curl -s http://127.0.0.1:11434/api/tags | python3 -m json.tool
```
*Expected Output:*
```json
{
    "models": [
        {
            "name": "llama3.2:3b:latest",
            "model": "llama3.2:3b"
        }
    ]
}
```

### Test 2: Check ApexVoice Provider Diagnostics
Start the ApexVoice backend:
```bash
source venv/bin/activate
export PYTHONPATH=.
uvicorn backend.app.main:app --port 8000 --reload
```

In another Terminal tab:
```bash
curl -s http://localhost:8000/health | python3 -m json.tool
```
Look for the `ai_provider` object:
```json
{
    "ai_provider": {
        "active_provider": "OLLAMA",
        "active_model": "llama3.2:3b",
        "status": "online",
        "ollama_available": true
    }
}
```

---

## 6. Zero-Crash Fallback Behavior

If the Ollama daemon is shut down or the model is still downloading:
- ApexVoice **never crashes** and **never drops calls**.
- It logs a diagnostic warning and instantly switches to the deterministic **Rule-Based Engine**.
- The dashboard reflects: `Active Provider: RULE-BASED` and displays a non-intrusive warning with the daemon status.
- Once Ollama is restarted, ApexVoice automatically resumes local model inference on the next conversational turn.

---

## 7. Security Best Practices
- **Localhost Binding**: Ollama is bound to `127.0.0.1:11434` and should **never** be exposed directly to the public internet.
- **Data Privacy**: Customer conversation text and transcripts stay 100% on your local machine; nothing is transmitted to cloud APIs when using Ollama.
- **Input Sanitization**: ApexVoice truncates user messages exceeding 1,000 characters to safeguard local model context windows.
