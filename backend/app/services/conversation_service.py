import json
import datetime
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.call import Call, Transcript, ConversationSession, utc_now
from backend.app.services.ai_provider import ai_provider_service
from backend.app.services.conversation_state import ConversationState

logger = logging.getLogger("voice_agent.conversation")

class ConversationService:
    def get_or_create_call(
        self,
        db: Session,
        twilio_call_sid: str,
        caller_number: str = "Unknown",
        call_type: str = "DEMO"
    ) -> Call:
        call = db.query(Call).filter(Call.twilio_call_sid == twilio_call_sid).first()
        if not call:
            # Determine call type
            if twilio_call_sid.startswith("CA"):
                detected_type = "REAL"
            elif twilio_call_sid.startswith("DEMO") or twilio_call_sid.startswith("SIM") or twilio_call_sid.startswith("WEB-SIM"):
                detected_type = "DEMO"
            else:
                detected_type = call_type

            call = Call(
                twilio_call_sid=twilio_call_sid,
                caller_number=caller_number or "Unknown",
                call_status="in-progress",
                call_type=detected_type,
                start_time=utc_now()
            )
            db.add(call)
            db.commit()
            db.refresh(call)

            session = ConversationSession(
                call_id=call.id,
                context_json="[]",
                session_status="active"
            )
            db.add(session)
            db.commit()
        else:
            # Backfill call_type if existing row was null
            if not getattr(call, "call_type", None):
                call.call_type = "REAL" if twilio_call_sid.startswith("CA") else "DEMO"
                db.commit()
        return call

    def add_transcript(
        self,
        db: Session,
        call_id: int,
        speaker: str,
        message: str,
        intent: Optional[str] = None,
        confidence: Optional[float] = None
    ) -> Transcript:
        entry = Transcript(
            call_id=call_id,
            speaker=speaker,
            message=message,
            timestamp=utc_now(),
            intent=intent,
            confidence=confidence
        )
        db.add(entry)

        session = db.query(ConversationSession).filter(ConversationSession.call_id == call_id).first()
        if session:
            try:
                turns = json.loads(session.context_json or "[]")
            except Exception:
                turns = []
            turns.append({
                "speaker": speaker,
                "message": message,
                "timestamp": utc_now().isoformat(),
                "intent": intent
            })
            session.context_json = json.dumps(turns)
            session.last_interaction = utc_now()

        db.commit()
        db.refresh(entry)
        return entry

    def get_history(self, db: Session, call_id: int) -> List[Dict[str, Any]]:
        transcripts = (
            db.query(Transcript)
            .filter(Transcript.call_id == call_id)
            .order_by(Transcript.timestamp.asc())
            .all()
        )
        return [
            {
                "speaker": t.speaker,
                "message": t.message,
                "intent": t.intent,
                "timestamp": t.timestamp.isoformat() if t.timestamp else ""
            }
            for t in transcripts
        ]

    def update_call_status(
        self,
        db: Session,
        twilio_call_sid: str,
        status: str,
        duration: Optional[int] = None
    ) -> Optional[Call]:
        call = db.query(Call).filter(Call.twilio_call_sid == twilio_call_sid).first()
        if not call:
            return None

        call.call_status = status
        if duration is not None:
            call.duration = duration
        if status in ["completed", "failed", "busy", "no-answer"]:
            call.end_time = utc_now()
            if call.start_time and not duration:
                now = utc_now()
                st = call.start_time.replace(tzinfo=datetime.timezone.utc) if call.start_time.tzinfo is None else call.start_time
                call.duration = max(0, int((now - st).total_seconds()))

            session = db.query(ConversationSession).filter(ConversationSession.call_id == call.id).first()
            if session:
                session.session_status = "completed"

        db.commit()
        db.refresh(call)
        return call

    async def finalize_call(
        self,
        db: Session,
        call_id: int,
        final_intent: Optional[str] = None,
        booked: bool = False,
        resolved: bool = True
    ) -> Call:
        call = db.query(Call).filter(Call.id == call_id).first()
        if not call:
            return None

        if final_intent:
            call.detected_intent = final_intent
        if booked:
            call.booked_appointment = True
        if resolved:
            call.resolution_status = "resolved"

        if not call.call_summary:
            history = self.get_history(db, call_id)
            summary = await ai_provider_service.generate_call_summary(history)
            call.call_summary = summary

        db.commit()
        db.refresh(call)
        return call

    def get_state(self, db: Session, call_id: int) -> ConversationState:
        session = db.query(ConversationSession).filter(ConversationSession.call_id == call_id).first()
        if not session or not getattr(session, "state_json", None):
            return ConversationState()
        try:
            data = json.loads(session.state_json)
            return ConversationState(**data) if isinstance(data, dict) else ConversationState()
        except Exception:
            return ConversationState()

    def save_state(self, db: Session, call_id: int, state: ConversationState) -> None:
        session = db.query(ConversationSession).filter(ConversationSession.call_id == call_id).first()
        if not session:
            session = ConversationSession(
                call_id=call_id,
                context_json="[]",
                state_json=state.model_dump_json(),
                session_status="active"
            )
            db.add(session)
        else:
            session.state_json = state.model_dump_json()
            session.last_interaction = utc_now()
        db.commit()

conversation_service = ConversationService()
