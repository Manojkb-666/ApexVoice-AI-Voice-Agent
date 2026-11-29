from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class TranscriptSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    speaker: str
    message: str
    timestamp: datetime
    intent: Optional[str] = None
    confidence: Optional[float] = None

class CallSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    twilio_call_sid: str
    caller_number: str
    call_status: str
    call_type: str = "DEMO" # "DEMO" vs "REAL"
    start_time: datetime
    end_time: Optional[datetime] = None
    duration: int
    call_summary: Optional[str] = None
    detected_intent: str
    sentiment: str
    resolution_status: str
    booked_appointment: bool

class CallDetailSchema(CallSchema):
    transcripts: List[TranscriptSchema] = []

class AnalyticsSchema(BaseModel):
    total_calls: int
    active_calls: int
    completed_calls: int
    avg_duration_seconds: int
    avg_duration_formatted: str
    resolution_rate_percent: float
    booked_appointments: int
    intents: Dict[str, int]
    intent_percentages: Dict[str, float]
    daily_volume: List[Dict[str, Any]]

class AIResponseOutput(BaseModel):
    reply: str
    detected_intent: str = "general"
    confidence: float = 0.95
    action: Optional[str] = None
    call_resolved: bool = True
    appointment_booked: bool = False
    transfer_requested: bool = False
    call_ended: bool = False
    summary_note: Optional[str] = None
    rag_grounded: bool = False
    rag_sources: List[str] = Field(default_factory=list)
    rag_scores: List[float] = Field(default_factory=list)

class RAGSourceChunkSchema(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    category: str
    classification: str
    text: str
    score: float

class RAGQueryRequest(BaseModel):
    query: str
    top_k: int = 3
    threshold: Optional[float] = None

class RAGQueryResponse(BaseModel):
    query: str
    is_grounded: bool
    retrieval_scores: List[float] = Field(default_factory=list)
    document_ids: List[str] = Field(default_factory=list)
    chunks: List[RAGSourceChunkSchema] = Field(default_factory=list)
    sample_disclaimer: str = "[SAMPLE / DEMO REFERENCE ONLY]"
    grounded_answer: Optional[str] = None
    refusal_reason: Optional[str] = None

class RAGStatusResponse(BaseModel):
    status: str
    documents_indexed: int
    total_chunks: int
    embedding_model: str
    vector_store_type: str
    last_indexed_at: Optional[str] = None
    categories: List[str] = Field(default_factory=list)

class AgentSettingsSchema(BaseModel):
    agent_name: str
    business_name: str
    system_prompt: str
    greeting_message: str
    business_knowledge: str
    transfer_phone_number: str
    mode: str = "Zero-Credential Development Mode"
    ai_provider: str = "auto"
    ai_provider_active: str = "RULE_BASED"
    twilio_configured: bool
    openai_configured: bool
    deepgram_configured: bool
    ollama_configured: bool = False
    ollama_model: str = "llama3.2:3b"
    twilio_status_text: str = "Not Configured (Demo Mode)"
    openai_status_text: str = "Not Configured (Local Brain Active)"
    deepgram_status_text: str = "Not Configured"
    ollama_status_text: str = "Not Running (Local Fallback Active)"

class WebhookVoiceProcessRequest(BaseModel):
    CallSid: str
    From: Optional[str] = "Unknown"
    SpeechResult: Optional[str] = None
    Confidence: Optional[float] = None

class WebCallSimulateRequest(BaseModel):
    caller_number: Optional[str] = "+1 (555) 234-5678"
    user_speech: str
    call_sid: Optional[str] = None
    timezone: Optional[str] = None
