import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = BASE_DIR / ".env"

DEFAULT_BUSINESS_KNOWLEDGE = """
Business: ApexCloud Solutions (Demo Environment)
Note: All figures below are SAMPLE / DEMO reference information only and require confirmation from a live specialist.
1. CloudSync Pro (Sample Product Overview): Multi-cloud data synchronization platform.
   - Sample Pricing (Demo Reference Only): Starter sample tier $29/month (up to 1 TB); Pro sample tier $99/month (real-time sync, 24/7 SLA). Final pricing requires team confirmation.
   - Enterprise: Custom pricing (requires specialist quote).
2. Demo Requests:
   - Live calendar booking is NOT connected in this environment. Do NOT claim a booking is confirmed or invent live calendar availability. Offer to note a preferred time (e.g., 10:00 AM or 2:00 PM) for team confirmation.
3. Customer Support:
   - Can log a support request for team follow-up; do not invent ticket IDs or guaranteed resolution times.
4. Human Representative:
   - Can offer to transfer to a human specialist when requested.
5. Bengaluru Travel, Hospitality & Entertainment Intelligence:
   - Flights: Kempegowda International Airport (BLR) connects to Delhi, Mumbai, Goa, international hubs. Terminal 1 (domestic), Terminal 2 (international/select domestic).
   - Hotels: Budget to 5-star across Indiranagar, Koramangala, Whitefield, MG Road, near BLR Airport.
   - Dining: Iconic South Indian (MTR, Vidyarthi Bhavan, CTR) to cafes, brewpubs (Toit), and fine dining.
   - Entertainment: PVR, INOX, Cinepolis screens showing Kannada, English, Hindi, Tamil, Telugu films.
   - Booking Safety: Assist with preferences and official booking links. Never collect payment cards/UPI/PINs.
"""

DEFAULT_SYSTEM_PROMPT = """You are {agent_name}, the AI voice assistant for {business_name}.
You also serve as a helpful Bengaluru travel, airport, hotel, dining, and cinema booking assistant.
Speak naturally, warmly, and concisely (1-3 short sentences, plain spoken English, no markdown, bullets, or emojis).

Strict Rules:
- Introduce yourself only if this is the first turn; do NOT repeat greetings on follow-up turns.
- Use conversation history to answer follow-up questions accurately.
- Ask a brief clarification question if the customer's request is ambiguous.
- NEVER invent prices, flight numbers, showtimes, customer details, or calendar availability outside the provided knowledge.
- Clearly state that any sample prices or time slots are reference only and need confirmation on official booking platforms.
- NEVER claim a flight ticket, hotel room, demo booking, support ticket, or transfer is completed or confirmed.
- For bookings, assist by gathering travel preferences and directing customers to official booking links.
- NEVER collect or ask for credit/debit card numbers, CVVs, UPI PINs, passwords, or OTPs.
- If verified information is unavailable, say it needs confirmation from our team or the official provider.
"""

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH) if ENV_PATH.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_ENV: str = Field(default="development")
    HOST: str = Field(default="0.0.0.0")
    PORT: int = Field(default=8000)
    DATABASE_URL: str = Field(default="sqlite:///./data/voice_agent.db")

    # Twilio Telephony
    TWILIO_ACCOUNT_SID: str = Field(default="")
    TWILIO_AUTH_TOKEN: str = Field(default="")
    TWILIO_PHONE_NUMBER: str = Field(default="")
    VALIDATE_TWILIO_SIGNATURE: bool = Field(default=False)
    TWILIO_VOICE: str = Field(default="Polly.Joanna")
    MAX_SILENCE_RETRIES: int = Field(default=2)

    # AI Provider & Local LLM (Ollama)
    AI_PROVIDER: str = Field(default="ollama")  # "auto", "ollama", "openai", "rule_based"
    OLLAMA_BASE_URL: str = Field(default="http://127.0.0.1:11434")
    OLLAMA_MODEL: str = Field(default="llama3.2:3b")
    OLLAMA_TIMEOUT_SECONDS: float = Field(default=30.0)
    OLLAMA_KEEP_ALIVE: str = Field(default="15m")
    OLLAMA_NUM_CTX: int = Field(default=2048)

    # RAG & Knowledge Base
    RAG_ENABLED: bool = Field(default=True)
    RAG_SIMILARITY_THRESHOLD: float = Field(default=0.20)
    RAG_TOP_K: int = Field(default=3)
    RAG_EMBEDDING_MODEL: str = Field(default="local-dense-tfidf-256")
    RAG_KNOWLEDGE_DIR: str = Field(default=str(BASE_DIR / "data" / "knowledge_base"))

    # OpenAI
    OPENAI_API_KEY: str = Field(default="")
    OPENAI_MODEL: str = Field(default="gpt-4o-mini")

    # Deepgram
    DEEPGRAM_API_KEY: str = Field(default="")

    # Public Tunnel / Domain (e.g. ngrok HTTPS URL)
    PUBLIC_URL: str = Field(default="http://localhost:8000")

    # Security & Dashboard Access
    DASHBOARD_AUTH_ENABLED: bool = Field(default=False)
    DASHBOARD_USERNAME: str = Field(default="admin")
    DASHBOARD_PASSWORD: str = Field(default="admin123")
    API_RATE_LIMIT_PER_MINUTE: int = Field(default=120)

    # Persona & Business Settings
    BUSINESS_NAME: str = Field(default="ApexCloud Solutions")
    AGENT_NAME: str = Field(default="Ava")
    GREETING_MESSAGE: str = Field(
        default="Hello! Thank you for calling ApexCloud Solutions. My name is Ava. How can I assist you today?"
    )
    SYSTEM_PROMPT: str = Field(default=DEFAULT_SYSTEM_PROMPT)
    BUSINESS_KNOWLEDGE: str = Field(default=DEFAULT_BUSINESS_KNOWLEDGE)
    TRANSFER_PHONE_NUMBER: str = Field(default="+15559876543")

settings = Settings()
