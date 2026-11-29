import json
import logging
from typing import List, Dict, Any, Optional
from openai import AsyncOpenAI
from backend.app.config import settings
from backend.app.schemas.voice import AIResponseOutput

logger = logging.getLogger("voice_agent.openai")

FALLBACK_KNOWLEDGE = {
    "pricing": {
        "reply": "In this demo environment, sample reference plans start at $29 per month for Starter and $99 per month for Pro, though final pricing requires confirmation with our team. Would you like to request a demo or speak with a specialist?",
        "intent": "pricing",
        "action": "Sample Pricing Info Provided"
    },
    "demo": {
        "reply": "I can log a demo request for you. In this demo environment, sample slots are listed as 10 AM or 2 PM, though live calendar availability still needs confirmation from our team. What time would you prefer?",
        "intent": "demo",
        "action": "Demo Request Logged",
        "booked": True
    },
    "support": {
        "reply": "I understand and I'm sorry you are experiencing issues. I have logged a support request for our engineering team to review and confirm next steps. Could you share any details about the error?",
        "intent": "support",
        "action": "Support Request Logged"
    },
    "transfer": {
        "reply": "Certainly, let me connect you with one of our human specialists right away. Please hold for just a moment.",
        "intent": "transfer",
        "action": "Human Representative Transfer",
        "transfer": True
    },
    "farewell": {
        "reply": "Thank you for calling ApexCloud Solutions. Have a wonderful day, goodbye!",
        "intent": "general",
        "action": "Call Completed",
        "call_ended": True
    },
    "general": {
        "reply": "Thanks for asking! We specialize in automated multi-cloud data sync and enterprise cloud operations. I can answer questions about our pricing, book a demo, or create a support ticket. How can I help?",
        "intent": "general",
        "action": "General Inquiries"
    },
    "flight_search": {
        "reply": "I can help you explore flight options from Kempegowda International Airport (BLR). What destination and travel date do you have in mind?",
        "intent": "flight_search",
        "action": "Flight Search Initiated"
    },
    "flight_booking": {
        "reply": "I can assist you with flight details and provide official airline booking links. What is your destination, travel date, and preferred airline like IndiGo or Air India?",
        "intent": "flight_booking",
        "action": "Flight Booking Assistance"
    },
    "airport_info": {
        "reply": "Kempegowda International Airport in Bengaluru features Terminal 1 for domestic flights and Terminal 2 for international and select domestic flights. How can I assist you with airport details?",
        "intent": "airport_info",
        "action": "Airport Information"
    },
    "hotel_search": {
        "reply": "Bengaluru has wonderful accommodation options across Indiranagar, Koramangala, Whitefield, and near the airport. Which area and budget per night do you prefer?",
        "intent": "hotel_search",
        "action": "Hotel Search Initiated"
    },
    "hotel_booking": {
        "reply": "I can help collect your stay preferences and provide official reservation links. What are your check-in dates, preferred area, and number of guests?",
        "intent": "hotel_booking",
        "action": "Hotel Booking Assistance"
    },
    "restaurant_search": {
        "reply": "Bengaluru offers a vibrant dining scene from legendary South Indian spots like Vidyarthi Bhavan and MTR to modern cafes and fine dining. What cuisine and area would you like?",
        "intent": "restaurant_search",
        "action": "Restaurant Search Initiated"
    },
    "restaurant_reservation": {
        "reply": "I can help find dining options and provide table reservation links for Zomato, Swiggy Dineout, or EazyDiner. For reservations, what area, cuisine, date, and party size do you need?",
        "intent": "restaurant_reservation",
        "action": "Restaurant Reservation Assistance"
    },
    "movie_search": {
        "reply": "Bengaluru multiplexes screen films in Kannada, English, Hindi, Tamil, and Telugu across PVR, INOX, and Cinepolis. What language or cinema area are you looking for?",
        "intent": "movie_search",
        "action": "Movie Search Initiated"
    },
    "movie_booking": {
        "reply": "I can assist you with movie theatre details and direct you to BookMyShow or Paytm Movies to select seats and book tickets. Which theatre, movie, or showtime would you like?",
        "intent": "movie_booking",
        "action": "Movie Booking Assistance"
    }
}

class OpenAIService:
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.model = settings.OPENAI_MODEL
        self.client = AsyncOpenAI(api_key=self.api_key) if self.api_key and not self.api_key.startswith("sk-your_") else None

    def is_configured(self) -> bool:
        return self.client is not None

    def _fallback_intent_engine(self, user_text: str) -> AIResponseOutput:
        """
        Graceful local fallback if OpenAI API key is missing or encounters a network issue.
        Ensures the phone call and demo NEVER crash.
        """
        t = user_text.lower().strip()

        # Check for farewell / call completion
        if any(w in t for w in ["bye", "goodbye", "that's all", "that is all", "nothing else", "hang up", "have a nice day", "have a good day", "done for now"]):
            item = FALLBACK_KNOWLEDGE["farewell"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"],
                call_ended=True
            )
        elif any(w in t for w in ["human", "agent", "person", "representative", "transfer", "operator"]):
            item = FALLBACK_KNOWLEDGE["transfer"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"],
                transfer_requested=True
            )
        elif any(w in t for w in ["soc", "hipaa", "iso 27001", "certified", "certification", "compliance"]):
            return AIResponseOutput(
                reply="ApexCloud Solutions is a demonstration platform and does not possess SOC 2 certification in this demo environment. For enterprise compliance audits, please contact our security team.",
                detected_intent="compliance",
                action="Compliance Inquiry"
            )
        elif any(w in t for w in ["refund", "money back", "cancellation policy", "money-back"]):
            return AIResponseOutput(
                reply="Under our sample policy for this demo, monthly subscriptions offer a 14-day sample evaluation period upon written request, while enterprise contracts are governed by custom MSA terms.",
                detected_intent="refund",
                action="Refund Policy Inquiry"
            )
        # Explicit demo check before general travel keywords
        elif "demo" in t or "demonstration" in t:
            item = FALLBACK_KNOWLEDGE["demo"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"],
                appointment_booked=True
            )
        elif any(w in t for w in ["flight", "airline", "airfare"]):
            if any(w in t for w in ["book", "reserve", "ticket"]):
                item = FALLBACK_KNOWLEDGE["flight_booking"]
            else:
                item = FALLBACK_KNOWLEDGE["flight_search"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        elif any(w in t for w in ["airport", "terminal", "kempegowda", "blr airport"]):
            item = FALLBACK_KNOWLEDGE["airport_info"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        elif any(w in t for w in ["hotel", "hostel", "resort", "accommodation"]):
            if any(w in t for w in ["book", "reserve"]):
                item = FALLBACK_KNOWLEDGE["hotel_booking"]
            else:
                item = FALLBACK_KNOWLEDGE["hotel_search"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        elif any(w in t for w in ["restaurant", "dining", "dinner", "lunch", "cafe", "dosa", "biryani", "cuisine", "table"]):
            if any(w in t for w in ["reserve", "reservation", "table", "book"]):
                item = FALLBACK_KNOWLEDGE["restaurant_reservation"]
            else:
                item = FALLBACK_KNOWLEDGE["restaurant_search"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        elif any(w in t for w in ["movie", "cinema", "theatre", "theater", "showtime", "pvr", "inox", "cinepolis"]) or ("show" in t and "ticket" in t):
            if any(w in t for w in ["book", "ticket", "tickets", "purchase", "buy", "seat"]):
                item = FALLBACK_KNOWLEDGE["movie_booking"]
            else:
                item = FALLBACK_KNOWLEDGE["movie_search"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        elif any(w in t for w in ["price", "pricing", "cost", "how much", "fee", "plan", "subscription", "quote"]):
            item = FALLBACK_KNOWLEDGE["pricing"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        elif any(w in t for w in ["demo", "book", "meeting", "schedule", "appointment", "reserve", "tomorrow", "10 am", "2 pm"]):
            item = FALLBACK_KNOWLEDGE["demo"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"],
                appointment_booked=True
            )
        elif any(w in t for w in ["help", "support", "issue", "problem", "broken", "bug", "down", "error", "not working"]):
            item = FALLBACK_KNOWLEDGE["support"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )
        else:
            item = FALLBACK_KNOWLEDGE["general"]
            return AIResponseOutput(
                reply=item["reply"],
                detected_intent=item["intent"],
                action=item["action"]
            )

    async def generate_response(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]],
        custom_system_prompt: Optional[str] = None,
        custom_knowledge: Optional[str] = None
    ) -> AIResponseOutput:
        """
        Uses OpenAI GPT-4o-mini to generate natural, conversational responses with structured JSON output.
        """
        if not self.is_configured():
            logger.info("OpenAI API key not configured or placeholder detected; utilizing fallback conversational engine.")
            return self._fallback_intent_engine(user_message)

        raw_prompt = custom_system_prompt or settings.SYSTEM_PROMPT
        system_instruction = raw_prompt.replace("{agent_name}", settings.AGENT_NAME).replace("{business_name}", settings.BUSINESS_NAME)
        knowledge = custom_knowledge or settings.BUSINESS_KNOWLEDGE

        messages = [
            {
                "role": "system",
                "content": (
                    f"{system_instruction}\n\n"
                    f"BUSINESS KNOWLEDGE:\n{knowledge}\n\n"
                    "You MUST return a valid JSON object matching this schema:\n"
                    "{\n"
                    '  "reply": "Spoken sentence for caller (max 2-3 short sentences, clean spoken prose, no markdown/bullets)",\n'
                    '  "detected_intent": "pricing | demo | support | transfer | general",\n'
                    '  "confidence": 0.95,\n'
                    '  "action": "Optional action label (e.g. Demo Booked, Support Ticket Created)",\n'
                    '  "call_resolved": true,\n'
                    '  "appointment_booked": false,\n'
                    '  "transfer_requested": false,\n'
                    '  "call_ended": false,\n'
                    '  "summary_note": "Brief 1-sentence note of what user asked"\n'
                    "}"
                )
            }
        ]

        # Append last 6 turns of conversation history for multi-turn dialogue memory
        for turn in conversation_history[-6:]:
            role = "assistant" if turn.get("speaker") == "agent" else "user"
            messages.append({"role": role, "content": turn.get("message", "")})

        # Append current user message
        messages.append({"role": "user", "content": user_message})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=300,
                timeout=8.0
            )
            raw_content = response.choices[0].message.content
            parsed = json.loads(raw_content)

            # Extra check for explicit farewell in case LLM didn't flag call_ended
            t = user_message.lower().strip()
            farewell_detected = any(w in t for w in ["bye", "goodbye", "that's all", "that is all", "nothing else", "hang up"])

            return AIResponseOutput(
                reply=parsed.get("reply", "I am happy to assist you with that."),
                detected_intent=parsed.get("detected_intent", "general"),
                confidence=float(parsed.get("confidence", 0.95)),
                action=parsed.get("action"),
                call_resolved=bool(parsed.get("call_resolved", True)),
                appointment_booked=bool(parsed.get("appointment_booked", False)),
                transfer_requested=bool(parsed.get("transfer_requested", False)),
                call_ended=bool(parsed.get("call_ended", False)) or farewell_detected,
                summary_note=parsed.get("summary_note")
            )
        except Exception as e:
            logger.error(f"Error calling OpenAI API: {e}. Falling back to rule-based engine.")
            return self._fallback_intent_engine(user_message)

    async def generate_call_summary(self, transcripts: List[Dict[str, str]]) -> str:
        """
        Generates a concise 1-2 sentence call summary from transcripts.
        """
        if not transcripts:
            return "Caller connected and disconnected without conversation."

        text_block = "\n".join([f"{t.get('speaker', 'user')}: {t.get('message', '')}" for t in transcripts])

        if not self.is_configured():
            customer_queries = [t.get('message', '') for t in transcripts if t.get('speaker') == 'customer']
            return f"Customer inquired: '{customer_queries[0][:60]}...'" if customer_queries else "General customer support inquiry."

        try:
            prompt = [
                {"role": "system", "content": "You are a call analytics assistant. Summarize this telephone conversation in 1 concise sentence highlighting the customer's intent and resolution."},
                {"role": "user", "content": text_block}
            ]
            res = await self.client.chat.completions.create(
                model=self.model,
                messages=prompt,
                max_tokens=100,
                temperature=0.2
            )
            return res.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"Failed to generate OpenAI summary: {e}")
            return "Call completed. Customer discussed inquiries with the AI agent."

openai_service = OpenAIService()
