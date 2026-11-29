import re
import logging
from typing import List, Dict, Any, Optional
from backend.app.config import settings
from backend.app.schemas.voice import AIResponseOutput
from backend.app.services.ollama_service import ollama_service
from backend.app.services.openai_service import OpenAIService, FALLBACK_KNOWLEDGE

logger = logging.getLogger("voice_agent.ai_provider")

class AIProviderService:
    """
    Unified AI Provider Orchestrator with automatic cascading fallback:
    1. Ollama local LLM (Primary when enabled/available)
    2. OpenAI GPT-4o-mini (Cloud alternative when configured)
    3. Rule-based conversational engine (Reliable zero-crash local fallback)
    """

    def __init__(self):
        self.ollama = ollama_service
        self.openai = OpenAIService()

    async def get_provider_status(self) -> Dict[str, Any]:
        """
        Returns full diagnostic status of all configured AI providers.
        """
        configured_mode = settings.AI_PROVIDER.lower().strip()
        ollama_diag = await self.ollama.check_availability()
        openai_configured = self.openai.is_configured()

        active_provider = "RULE_BASED"
        active_model = "rule-based-v1"
        status = "online"
        warning = None

        if configured_mode == "ollama":
            if ollama_diag["available"]:
                active_provider = "OLLAMA"
                active_model = settings.OLLAMA_MODEL
                status = "online"
            else:
                active_provider = "RULE_BASED"
                active_model = "rule-based-fallback"
                status = "fallback"
                warning = f"Ollama is selected ({settings.OLLAMA_MODEL}) but unreachable on {settings.OLLAMA_BASE_URL}. Running on local rule-based fallback."
        elif configured_mode == "openai":
            if openai_configured:
                active_provider = "OPENAI"
                active_model = settings.OPENAI_MODEL
                status = "online"
            else:
                active_provider = "RULE_BASED"
                active_model = "rule-based-fallback"
                status = "fallback"
                warning = "OpenAI is selected but API key is not configured. Running on local rule-based fallback."
        elif configured_mode == "rule_based":
            active_provider = "RULE_BASED"
            active_model = "rule-based-v1"
            status = "online"
        else:  # "auto" (default)
            if ollama_diag["available"]:
                active_provider = "OLLAMA"
                active_model = settings.OLLAMA_MODEL
                status = "online"
            elif openai_configured:
                active_provider = "OPENAI"
                active_model = settings.OPENAI_MODEL
                status = "online"
            else:
                active_provider = "RULE_BASED"
                active_model = "rule-based-fallback"
                status = "fallback"

        return {
            "active_provider": active_provider,
            "active_model": active_model,
            "status": status,
            "configured_mode": configured_mode,
            "ollama_available": ollama_diag["available"],
            "ollama_model_present": ollama_diag["model_present"],
            "ollama_endpoint": settings.OLLAMA_BASE_URL,
            "ollama_model": settings.OLLAMA_MODEL,
            "openai_configured": openai_configured,
            "openai_model": settings.OPENAI_MODEL,
            "warning": warning
        }

    async def generate_response(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]],
        custom_system_prompt: Optional[str] = None,
        custom_knowledge: Optional[str] = None,
        state_slots: Optional[Dict[str, Any]] = None
    ) -> AIResponseOutput:
        """
        Generates conversational response using the highest-priority available AI provider,
        augmented with verified RAG knowledge base context and strict hallucination prevention.
        Cascades gracefully on any error without crashing.
        """
        configured_mode = settings.AI_PROVIDER.lower().strip()
        retrieval = None

        if settings.RAG_ENABLED:
            from backend.app.services.rag_service import rag_service
            retrieval = rag_service.retrieve(
                query=user_message,
                top_k=settings.RAG_TOP_K,
                threshold=settings.RAG_SIMILARITY_THRESHOLD
            )
            # If query is completely ungrounded and not a simple conversational pleasantry:
            msg_lower = user_message.lower().strip()
            conversational_words = [
                "hello", "hi", "hey", "good morning", "good afternoon",
                "thanks", "thank you", "bye", "goodbye", "yes", "no", "sure", "ok", "okay"
            ]
            is_simple_conversational = any(
                msg_lower == w or msg_lower.startswith(f"{w} ") or msg_lower.endswith(f" {w}")
                for w in conversational_words
            )

            if not retrieval.is_grounded and not is_simple_conversational:
                # Before refusing, check if the query matches a known operational intent
                # (pricing, support, transfer, demo). These are action-driven requests
                # that the rule-based fallback can handle without KB grounding.
                _intent_keywords = {
                    "pricing": ["price", "prices", "pricing", "cost", "costs", "plan", "plans", "fee", "fees", "tier", "rate", "subscription", "charge", "affordable", "expensive"],
                    "support": ["help", "issue", "problem", "error", "fix", "troubleshoot", "broken", "bug", "reset", "account", "password", "login", "unauthorized", "denied", "ticket"],
                    "transfer": ["transfer", "human", "agent", "representative", "person", "manager", "supervisor", "someone", "operator", "speak", "talk", "connect", "escalate"],
                    "demo": ["demo", "demonstration", "book", "booking", "schedule", "appointment", "meeting", "reserve", "trial"],
                    "flight_search": ["flight", "flights", "fly", "flying", "airline", "airfare", "plane"],
                    "flight_booking": ["flight", "airline", "ticket", "tickets", "air ticket"],
                    "airport_info": ["airport", "terminal", "kempegowda", "blr", "baggage", "checkin", "lounge"],
                    "hotel_search": ["hotel", "hotels", "room", "rooms", "accommodation", "stay", "resort", "hostel", "lodge"],
                    "hotel_booking": ["hotel", "reservation", "resort", "hostel"],
                    "restaurant_search": ["restaurant", "restaurants", "food", "eat", "dining", "dinner", "lunch", "breakfast", "cafe", "dosa", "biryani", "cuisine"],
                    "restaurant_reservation": ["restaurant", "reservation", "table", "dineout", "eazydiner"],
                    "movie_search": ["movie", "movies", "cinema", "theatre", "theater", "film", "showtime", "pvr", "inox", "bookmyshow"],
                    "movie_booking": ["movie", "movies", "ticket", "tickets", "show", "shows", "cinema", "seat"],
                    "weather": ["weather", "temperature", "rain", "forecast", "climate"],
                }
                _msg_words = set(re.findall(r"\b[a-z]+\b", msg_lower))
                _matched_intent = None
                for _intent, _kws in _intent_keywords.items():
                    if _msg_words.intersection(_kws):
                        _matched_intent = _intent
                        break

                if _matched_intent is None:
                    logger.info(f"RAG: Query '{user_message[:60]}' is ungrounded. Returning verified refusal.")
                    return AIResponseOutput(
                        reply=retrieval.refusal_reply or "I don't have verified information about that at the moment. I can help connect you with our support team.",
                        detected_intent="general",
                        confidence=0.90,
                        rag_grounded=False,
                        rag_sources=[],
                        rag_scores=retrieval.retrieval_scores
                    )
                else:
                    logger.info(f"RAG: Query ungrounded but matches operational intent '{_matched_intent}'. Falling through to provider/fallback.")

            if retrieval.is_grounded and retrieval.top_chunks:
                grounded_ctx = rag_service.format_grounded_context(retrieval)
                custom_knowledge = (
                    f"{custom_knowledge}\n\n{grounded_ctx}"
                    if custom_knowledge
                    else grounded_ctx
                )

        # Phase 8: Query free live-data / official-link adapters when relevant
        live_record = None
        try:
            from backend.app.services.live_data.live_data_service import live_data_service
            intent_hint = (state_slots or {}).get("current_intent", "")
            if not intent_hint:
                msg_l = user_message.lower()
                if any(w in msg_l for w in ["weather", "temperature", "rain", "forecast"]):
                    intent_hint = "WEATHER"
                elif any(w in msg_l for w in ["flight", "airline", "fly", "airfare"]):
                    intent_hint = "FLIGHT_SEARCH"
                elif any(w in msg_l for w in ["airport", "terminal", "kempegowda", "blr"]):
                    intent_hint = "AIRPORT_INFO"
                elif any(w in msg_l for w in ["hotel", "room", "stay", "hostel", "resort"]):
                    intent_hint = "HOTEL_SEARCH"
                elif any(w in msg_l for w in ["restaurant", "dining", "dosa", "biryani", "cafe"]):
                    intent_hint = "RESTAURANT_SEARCH"
                elif any(w in msg_l for w in ["movie", "cinema", "theatre", "theater", "pvr", "inox"]):
                    intent_hint = "MOVIE_SEARCH"

            live_record = await live_data_service.query_for_intent(
                intent=intent_hint,
                user_message=user_message,
                slots=state_slots,
            )
            if live_record is not None:
                live_ctx = live_data_service.format_voice_context(live_record)
                custom_knowledge = (
                    f"{custom_knowledge}\n\n{live_ctx}"
                    if custom_knowledge
                    else live_ctx
                )
        except Exception as exc:
            logger.warning(f"Live data adapter query error (non-fatal): {exc}")
            live_record = None

        response = None

        # 1. Attempt Ollama if configured for ollama or auto
        if configured_mode in ["auto", "ollama"]:
            try:
                ollama_resp = await self.ollama.generate_response(
                    user_message=user_message,
                    conversation_history=conversation_history,
                    custom_system_prompt=custom_system_prompt,
                    custom_knowledge=custom_knowledge
                )
                if ollama_resp:
                    logger.info(f"Ollama ({self.ollama.model}) generated response successfully.")
                    response = ollama_resp
                else:
                    logger.info("Ollama returned None or was unavailable; evaluating secondary providers.")
            except Exception as e:
                logger.warning(f"Ollama generation exception: {e}; evaluating fallback.")

        # 2. Attempt OpenAI if configured or in auto mode
        if response is None and configured_mode in ["auto", "openai"] and self.openai.is_configured():
            try:
                openai_resp = await self.openai.generate_response(
                    user_message=user_message,
                    conversation_history=conversation_history,
                    custom_system_prompt=custom_system_prompt,
                    custom_knowledge=custom_knowledge
                )
                if openai_resp:
                    response = openai_resp
            except Exception as e:
                logger.warning(f"OpenAI generation error: {e}; falling back to rule-based engine.")

        # 3. Always-available deterministic rule-based fallback
        if response is None:
            logger.info("Using local rule-based fallback engine.")
            if live_record is not None and live_record.data_category == "weather":
                if live_record.is_live:
                    cur = live_record.data.get("current", {})
                    loc = live_record.data.get("location", "Bengaluru")
                    response = AIResponseOutput(
                        reply=(
                            f"Live weather for {loc} from {live_record.source_name}: "
                            f"{cur.get('temperature_c')} degrees Celsius, {cur.get('condition')}, "
                            f"with humidity at {cur.get('humidity_pct')} percent."
                        ),
                        detected_intent="general",
                        confidence=0.95,
                        action="Live Weather Retrieved",
                        rag_grounded=True,
                        rag_sources=[live_record.source_url],
                    )
                else:
                    response = AIResponseOutput(
                        reply=live_record.fallback_message or "Live weather is currently unavailable. Please check an official weather service.",
                        detected_intent="general",
                        confidence=0.85,
                        action="Live Weather Unavailable",
                    )
            else:
                response = self.openai._fallback_intent_engine(user_message)
                if live_record is not None and live_record.data_category == "flight":
                    dest = live_record.data.get("destination")
                    fare = live_record.data.get("sample_fare_range")
                    if dest and fare and "Not in Ava's" not in fare:
                        response.reply = (
                            f"For Bengaluru to {dest}, sample reference fares are {fare}, "
                            f"though live fares must be checked on the official airline website or MakeMyTrip. "
                            f"How many passengers will be travelling?"
                        )

        # Server-side Grounding Validation on generated output
        if settings.RAG_ENABLED and retrieval is not None and retrieval.is_grounded:
            from backend.app.services.rag_service import rag_service
            validation = rag_service.validate_and_ground_answer(
                query=user_message,
                proposed_reply=response.reply,
                retrieval=retrieval
            )
            response.reply = validation.final_reply
            response.rag_grounded = True
            response.rag_sources = validation.grounded_sources
            response.rag_scores = retrieval.retrieval_scores

        return response

    async def generate_call_summary(self, transcripts: List[Dict[str, str]]) -> str:
        """
        Generates call summary using Ollama -> OpenAI -> Rule-based summary.
        """
        if not transcripts:
            return "Caller connected and disconnected without conversation."

        configured_mode = settings.AI_PROVIDER.lower().strip()

        # Try Ollama
        if configured_mode in ["auto", "ollama"]:
            try:
                summary = await self.ollama.generate_call_summary(transcripts)
                if summary:
                    return summary
            except Exception as e:
                logger.warning(f"Ollama summary error: {e}")

        # Try OpenAI
        if configured_mode in ["auto", "openai"] and self.openai.is_configured():
            try:
                return await self.openai.generate_call_summary(transcripts)
            except Exception as e:
                logger.warning(f"OpenAI summary error: {e}")

        # Rule-based fallback summary
        customer_queries = [t.get("message", "") for t in transcripts if t.get("speaker") == "customer"]
        if customer_queries:
            return f"Customer inquired: '{customer_queries[0][:60]}...'"
        return "Call completed. Customer discussed inquiries with the AI agent."

ai_provider_service = AIProviderService()
