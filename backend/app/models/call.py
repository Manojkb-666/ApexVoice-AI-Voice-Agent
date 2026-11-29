import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, Float
from sqlalchemy.orm import relationship
from backend.app.database import Base

def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)

class Call(Base):
    __tablename__ = "calls"

    id = Column(Integer, primary_key=True, index=True)
    twilio_call_sid = Column(String(64), unique=True, index=True, nullable=False)
    caller_number = Column(String(32), default="Unknown", index=True)
    call_status = Column(String(32), default="ringing", index=True)
    call_type = Column(String(16), default="DEMO", index=True) # "DEMO" or "REAL"
    start_time = Column(DateTime, default=utc_now)
    end_time = Column(DateTime, nullable=True)
    duration = Column(Integer, default=0)
    call_summary = Column(Text, nullable=True)
    detected_intent = Column(String(64), default="general", index=True)
    sentiment = Column(String(32), default="neutral")
    resolution_status = Column(String(32), default="in_progress")
    booked_appointment = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    transcripts = relationship("Transcript", back_populates="call", cascade="all, delete-orphan", order_by="Transcript.timestamp")
    session = relationship("ConversationSession", back_populates="call", uselist=False, cascade="all, delete-orphan")


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(Integer, primary_key=True, index=True)
    call_id = Column(Integer, ForeignKey("calls.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker = Column(String(16), nullable=False)
    message = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=utc_now)
    intent = Column(String(64), nullable=True)
    confidence = Column(Float, nullable=True)

    call = relationship("Call", back_populates="transcripts")


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id = Column(Integer, primary_key=True, index=True)
    call_id = Column(Integer, ForeignKey("calls.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    context_json = Column(Text, default="[]")
    state_json = Column(Text, default="{}")
    session_status = Column(String(32), default="active")
    last_interaction = Column(DateTime, default=utc_now)

    call = relationship("Call", back_populates="session")


class AgentSetting(Base):
    __tablename__ = "agent_settings"

    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String(64), default="Ava")
    business_name = Column(String(128), default="ApexCloud Solutions")
    system_prompt = Column(Text, nullable=True)
    greeting_message = Column(Text, nullable=True)
    business_knowledge = Column(Text, nullable=True)
    voice_settings_json = Column(Text, default="{}")
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
