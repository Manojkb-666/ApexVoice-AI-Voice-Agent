import datetime
import re
from typing import Optional, Tuple
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.schemas.voice import AIResponseOutput
from backend.app.services.datetime_parser import (
    ParsedDateTimeResult,
    extract_date_and_time,
)

INTENT_GENERAL = "GENERAL"
INTENT_SUPPORT = "SUPPORT"
INTENT_PRICING = "PRICING"
INTENT_DEMO = "DEMO"
INTENT_TRANSFER = "TRANSFER"
INTENT_END_CALL = "END_CALL"
INTENT_FLIGHT_SEARCH = "FLIGHT_SEARCH"
INTENT_FLIGHT_BOOKING = "FLIGHT_BOOKING"
INTENT_AIRPORT_INFO = "AIRPORT_INFO"
INTENT_HOTEL_SEARCH = "HOTEL_SEARCH"
INTENT_HOTEL_BOOKING = "HOTEL_BOOKING"
INTENT_RESTAURANT_SEARCH = "RESTAURANT_SEARCH"
INTENT_RESTAURANT_RESERVATION = "RESTAURANT_RESERVATION"
INTENT_MOVIE_SEARCH = "MOVIE_SEARCH"
INTENT_MOVIE_BOOKING = "MOVIE_BOOKING"

BOOKING_NOT_STARTED = "NOT_STARTED"
BOOKING_COLLECTING_DATE = "COLLECTING_DATE"
BOOKING_COLLECTING_TIME = "COLLECTING_TIME"
BOOKING_AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
BOOKING_PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
BOOKING_COLLECTING_DESTINATION = "COLLECTING_DESTINATION"
BOOKING_COLLECTING_PASSENGERS = "COLLECTING_PASSENGERS"
BOOKING_COLLECTING_AREA = "COLLECTING_AREA"
BOOKING_COLLECTING_BUDGET = "COLLECTING_BUDGET"
BOOKING_COLLECTING_CUISINE = "COLLECTING_CUISINE"
BOOKING_COLLECTING_LANGUAGE = "COLLECTING_LANGUAGE"

TRANSFER_NOT_REQUESTED = "NOT_REQUESTED"
TRANSFER_REQUESTED = "REQUESTED"
TRANSFER_READY = "READY_FOR_TRANSFER"
TRANSFER_FAILED = "TRANSFER_FAILED"
TRANSFER_COMPLETED = "TRANSFER_COMPLETED"

SUPPORT_NOT_REQUESTED = "NOT_REQUESTED"
SUPPORT_REQUESTED = "REQUESTED"
SUPPORT_LOGGED = "LOGGED"


class ConversationState(BaseModel):
    current_intent: str = INTENT_GENERAL
    customer_name: Optional[str] = None
    customer_question: Optional[str] = None
    requested_demo_date: Optional[str] = None
    requested_demo_time: Optional[str] = None
    booking_status: str = BOOKING_NOT_STARTED
    support_request_status: str = SUPPORT_NOT_REQUESTED
    transfer_request_status: str = TRANSFER_NOT_REQUESTED
    last_confirmed_preference: Optional[str] = None
    # Travel fields
    departure_city: Optional[str] = None
    destination_city: Optional[str] = None
    travel_date: Optional[str] = None
    return_date: Optional[str] = None
    trip_type: Optional[str] = None
    passenger_count: Optional[int] = None
    preferred_airline: Optional[str] = None
    cabin_class: Optional[str] = None
    # Hotel fields
    hotel_area: Optional[str] = None
    hotel_category: Optional[str] = None
    hotel_budget: Optional[str] = None
    checkin_date: Optional[str] = None
    checkout_date: Optional[str] = None
    num_rooms: Optional[int] = None
    num_guests: Optional[int] = None
    # Restaurant fields
    cuisine_preference: Optional[str] = None
    restaurant_area: Optional[str] = None
    restaurant_budget: Optional[str] = None
    party_size: Optional[int] = None
    dietary_requirement: Optional[str] = None
    # Movie fields
    movie_language: Optional[str] = None
    movie_genre: Optional[str] = None
    movie_area: Optional[str] = None
    num_tickets: Optional[int] = None


def extract_customer_name(text: str) -> Optional[str]:
    if not text:
        return None
    m = re.search(
        r"\b(?:my name is|this is|call me)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
        text
    )
    if m:
        candidate = m.group(1).strip()
        if candidate.lower() not in {"sorry", "interested", "calling", "looking", "ready"}:
            return candidate
    return None


def is_affirmative(text: str) -> bool:
    t = (text or "").lower().strip()
    return bool(re.search(
        r"\b(yes|yeah|yep|yup|correct|confirm|confirmed|sounds good|please do|that works|right|ok|okay|sure)\b",
        t
    ))


def is_correction_or_negative(text: str) -> bool:
    t = (text or "").lower().strip()
    return bool(re.search(
        r"\b(no|nope|not|sorry|i mean|actually|instead|change|wrong|correction)\b",
        t
    ))


def classify_intent(
    user_message: str,
    state: ConversationState,
    parsed_dt: Optional[ParsedDateTimeResult] = None
) -> str:
    t = (user_message or "").lower().strip()

    # 1. Explicit farewell
    if any(w in t for w in ["bye", "goodbye", "that's all", "that is all", "nothing else", "hang up", "have a nice day", "have a good day", "done for now"]):
        return INTENT_END_CALL

    # 2. Explicit human transfer request
    if any(w in t for w in ["human", "agent", "person", "representative", "transfer", "operator", "live specialist"]):
        return INTENT_TRANSFER

    # 3. Explicit pricing inquiry
    if any(w in t for w in ["price", "pricing", "cost", "how much", "fee", "plan", "subscription", "quote"]):
        return INTENT_PRICING

    # 4. Explicit demo booking request
    if any(w in t for w in ["demo", "demonstration"]):
        return INTENT_DEMO

    # 5. Bengaluru Travel & Hospitality Intents (Specific categories checked before generic ones)
    words_in_text = set(re.findall(r"\b[a-z0-9_\-]+\b", t))

    # Hotel takes precedence over airport (e.g. "hotel near airport")
    if words_in_text.intersection({"hotel", "hotels", "room", "rooms", "stay", "hostel", "hostels", "resort", "resorts", "accommodation"}):
        if words_in_text.intersection({"book", "booking", "reserve", "reservation"}):
            return INTENT_HOTEL_BOOKING
        return INTENT_HOTEL_SEARCH

    # Restaurant / dining / table reservation
    if words_in_text.intersection({"restaurant", "restaurants", "dining", "dinner", "lunch", "breakfast", "cafe", "cuisine", "dosa", "biryani", "idli", "table"}):
        if words_in_text.intersection({"reserve", "reservation", "table", "book", "booking"}):
            return INTENT_RESTAURANT_RESERVATION
        return INTENT_RESTAURANT_SEARCH

    # Cinema and movie theatres
    if words_in_text.intersection({"movie", "movies", "cinema", "cinemas", "theatre", "theatres", "theater", "theaters", "film", "films", "showtime", "showtimes", "imax", "pvr", "inox", "bookmyshow", "show", "shows"}) or "show time" in t or "show ticket" in t:
        if words_in_text.intersection({"book", "ticket", "tickets", "purchase", "buy"}):
            return INTENT_MOVIE_BOOKING
        return INTENT_MOVIE_SEARCH

    # Airport / Terminal information takes precedence over generic flight verb (e.g. "which terminal does IndiGo fly from?")
    if words_in_text.intersection({"terminal", "terminals", "kempegowda", "blr"}) or "airport" in t or "check-in" in t:
        return INTENT_AIRPORT_INFO

    # Flight booking and flight search
    if words_in_text.intersection({"flight", "flights", "fly", "flying", "airline", "airlines", "airfare", "plane"}):
        if words_in_text.intersection({"book", "booking", "reserve", "ticket", "tickets", "purchase"}):
            return INTENT_FLIGHT_BOOKING
        return INTENT_FLIGHT_SEARCH

    # 6. Explicit support issue
    if any(w in t for w in ["support", "issue", "problem", "broken", "bug", "down", "error", "not working", "outage"]) or "support ticket" in t or ("ticket" in words_in_text and not words_in_text.intersection({"movie", "movies", "show", "shows", "cinema", "flight", "flights", "airline", "pvr", "inox"})):
        return INTENT_SUPPORT

    # 7. General booking / schedule fallback for demo
    if any(w in t for w in ["book", "schedule", "appointment", "meeting", "reserve"]):
        return INTENT_DEMO

    # 6. State-aware retention for active demo booking flow
    if state.current_intent == INTENT_DEMO or state.booking_status in (
        BOOKING_COLLECTING_DATE,
        BOOKING_COLLECTING_TIME,
        BOOKING_AWAITING_CONFIRMATION,
    ):
        has_dt = parsed_dt is not None and (
            parsed_dt.parsed_date is not None
            or parsed_dt.parsed_time is not None
            or parsed_dt.needs_clarification
        )
        if has_dt or is_affirmative(t) or is_correction_or_negative(t):
            return INTENT_DEMO

    # 7. State-aware retention for active Bengaluru booking flows
    bengaluru_active_intents = {
        INTENT_FLIGHT_SEARCH, INTENT_FLIGHT_BOOKING,
        INTENT_HOTEL_SEARCH, INTENT_HOTEL_BOOKING,
        INTENT_RESTAURANT_SEARCH, INTENT_RESTAURANT_RESERVATION,
        INTENT_MOVIE_SEARCH, INTENT_MOVIE_BOOKING
    }
    if state.current_intent in bengaluru_active_intents:
        # Retain intent for follow-up answers (dates, locations, corrections)
        has_dt = parsed_dt is not None and (
            parsed_dt.parsed_date is not None
            or parsed_dt.parsed_time is not None
        )
        bengaluru_areas = [
            "indiranagar", "koramangala", "whitefield", "electronic city",
            "jayanagar", "jp nagar", "marathahalli", "hebbal", "yelahanka",
            "rajajinagar", "malleshwaram", "mg road", "brigade", "hsr",
            "majestic", "devanahalli", "bannerghatta"
        ]
        has_area = any(area in t for area in bengaluru_areas)
        if has_dt or has_area or is_affirmative(t) or is_correction_or_negative(t):
            return state.current_intent

    # 8. General help keyword fallback
    if "help" in t:
        return INTENT_SUPPORT

    return INTENT_GENERAL


def is_valid_transfer_destination(phone: Optional[str]) -> bool:
    if not phone:
        return False
    cleaned = re.sub(r"[\s\-\(\)]", "", phone.strip())
    if "your_" in cleaned.lower() or "placeholder" in cleaned.lower():
        return False
    return bool(re.match(r"^\+?[1-9]\d{6,14}$", cleaned))


def process_state_turn(
    user_message: str,
    state: ConversationState,
    call_type: str = "DEMO",
    reference_date: Optional[datetime.date] = None,
    timezone_name: Optional[str] = None,
    transfer_phone_number: Optional[str] = None,
) -> Tuple[ConversationState, Optional[AIResponseOutput]]:
    """
    Deterministically updates ConversationState and handles structured workflows
    (Date/Time extraction, Demo 6-step booking, Human Handoff, End Call).
    Returns (updated_state, deterministic_ai_output_or_None).
    """
    parsed_dt = extract_date_and_time(
        user_message,
        reference_date=reference_date,
        timezone_name=timezone_name
    )
    intent = classify_intent(user_message, state, parsed_dt)
    state.current_intent = intent

    name = extract_customer_name(user_message)
    if name:
        state.customer_name = name

    state.customer_question = (user_message or "").strip()[:300]

    # ---- END CALL ----
    if intent == INTENT_END_CALL:
        return state, AIResponseOutput(
            reply="Thank you for calling ApexCloud Solutions. Have a wonderful day, goodbye!",
            detected_intent="general",
            confidence=0.98,
            action="Call Completed",
            call_ended=True,
            summary_note="Customer concluded the call."
        )

    # ---- HUMAN TRANSFER WORKFLOW ----
    if intent == INTENT_TRANSFER:
        state.transfer_request_status = TRANSFER_REQUESTED
        dest = transfer_phone_number if transfer_phone_number is not None else settings.TRANSFER_PHONE_NUMBER

        if call_type == "DEMO":
            state.transfer_request_status = TRANSFER_READY
            return state, AIResponseOutput(
                reply=(
                    "I have logged your human handoff request. Because this is a browser demo session, "
                    "a live telephone transfer cannot be placed, but your request is marked ready for a specialist."
                ),
                detected_intent="transfer",
                confidence=0.98,
                action="Demo Human Handoff Requested",
                transfer_requested=True,
                summary_note="Human handoff requested in DEMO session."
            )

        # REAL call validation
        if not is_valid_transfer_destination(dest):
            state.transfer_request_status = TRANSFER_FAILED
            return state, AIResponseOutput(
                reply=(
                    "I'm sorry, I cannot complete the telephone transfer right now because no valid "
                    "transfer destination is configured. How else can I assist you?"
                ),
                detected_intent="transfer",
                confidence=0.95,
                action="Human Transfer Failed",
                transfer_requested=False,
                summary_note="Human transfer failed: invalid destination."
            )

        state.transfer_request_status = TRANSFER_READY
        return state, AIResponseOutput(
            reply="Certainly, I am initiating a transfer to one of our human specialists now. Please hold for a moment.",
            detected_intent="transfer",
            confidence=0.98,
            action="Human Transfer Initiated",
            transfer_requested=True,
            summary_note="Initiated Twilio transfer to human specialist."
        )

    # ---- DEMO BOOKING WORKFLOW ----
    if intent == INTENT_DEMO:
        # Handle past or invalid/ambiguous date first (do NOT preserve conflicting old date if corrected)
        if parsed_dt.is_past:
            # Clear stale/conflicting date so it doesn't stick
            state.requested_demo_date = None
            state.booking_status = BOOKING_COLLECTING_DATE
            if parsed_dt.parsed_time:
                state.requested_demo_time = parsed_dt.parsed_time
            return state, AIResponseOutput(
                reply=(
                    f"It looks like {parsed_dt.raw_date_phrase or parsed_dt.parsed_date} is already in the past. "
                    "Could you please share a future date you would prefer for your demo?"
                ),
                detected_intent="demo",
                confidence=0.96,
                action="Date Clarification Requested",
                appointment_booked=False,
                summary_note="Requested future demo date."
            )

        if parsed_dt.needs_clarification:
            state.booking_status = BOOKING_COLLECTING_DATE
            return state, AIResponseOutput(
                reply=(
                    "I want to make sure I note the exact day for your demo request. "
                    "Could you please clarify the specific date you have in mind?"
                ),
                detected_intent="demo",
                confidence=0.92,
                action="Date Clarification Requested",
                appointment_booked=False,
                summary_note="Asked for specific demo date."
            )

        # Capture/replace date and time cleanly (date correction replaces old date!)
        date_updated = False
        time_updated = False
        if parsed_dt.parsed_date:
            if state.requested_demo_date != parsed_dt.parsed_date:
                state.requested_demo_date = parsed_dt.parsed_date
                date_updated = True
                if state.booking_status == BOOKING_PENDING_CONFIRMATION:
                    state.booking_status = BOOKING_AWAITING_CONFIRMATION
        if parsed_dt.parsed_time:
            if state.requested_demo_time != parsed_dt.parsed_time:
                state.requested_demo_time = parsed_dt.parsed_time
                time_updated = True

        # Step 6: Check if user is confirming an awaiting request (without introducing a new correction)
        if (
            state.booking_status == BOOKING_AWAITING_CONFIRMATION
            and state.requested_demo_date
            and state.requested_demo_time
            and not date_updated
            and not time_updated
            and is_affirmative(user_message)
            and not is_correction_or_negative(user_message)
        ):
            state.booking_status = BOOKING_PENDING_CONFIRMATION
            state.last_confirmed_preference = f"{state.requested_demo_date} ({state.requested_demo_time})"
            return state, AIResponseOutput(
                reply=(
                    f"Your demo request has been recorded for {state.requested_demo_date} "
                    f"({state.requested_demo_time}). Our team will need to confirm the availability."
                ),
                detected_intent="demo",
                confidence=0.98,
                action="Demo Request Pending Confirmation",
                appointment_booked=True,
                summary_note=f"Demo request recorded (PENDING_CONFIRMATION): {state.last_confirmed_preference}"
            )

        # Step 1: Need preferred date
        if not state.requested_demo_date:
            state.booking_status = BOOKING_COLLECTING_DATE
            return state, AIResponseOutput(
                reply="I would be happy to log a product demonstration request for you. What date would you prefer?",
                detected_intent="demo",
                confidence=0.95,
                action="Collecting Demo Date",
                appointment_booked=False,
                summary_note="Collecting preferred demo date."
            )

        # Step 2: Need preferred time
        if not state.requested_demo_time:
            state.booking_status = BOOKING_COLLECTING_TIME
            return state, AIResponseOutput(
                reply=(
                    f"I have {state.requested_demo_date} noted as your preferred date. "
                    "What time of day works best for you, such as morning, afternoon, or a specific time?"
                ),
                detected_intent="demo",
                confidence=0.95,
                action="Collecting Demo Time",
                appointment_booked=False,
                summary_note="Collecting preferred demo time."
            )

        # Step 3 & 4: Both date and time captured -> Repeat details and ask for confirmation
        state.booking_status = BOOKING_AWAITING_CONFIRMATION
        return state, AIResponseOutput(
            reply=(
                f"You requested a demo on {state.requested_demo_date} ({state.requested_demo_time}). "
                "Is that correct so I can record your request for our team to confirm?"
            ),
            detected_intent="demo",
            confidence=0.96,
            action="Awaiting Demo Confirmation",
            appointment_booked=False,
            summary_note=f"Awaiting confirmation for {state.requested_demo_date} {state.requested_demo_time}"
        )

    # ---- BENGALURU TRAVEL WORKFLOWS ----
    # Extract contextual details for Bengaluru intents and pass to RAG/LLM
    bengaluru_intents = {
        INTENT_FLIGHT_SEARCH, INTENT_FLIGHT_BOOKING, INTENT_AIRPORT_INFO,
        INTENT_HOTEL_SEARCH, INTENT_HOTEL_BOOKING,
        INTENT_RESTAURANT_SEARCH, INTENT_RESTAURANT_RESERVATION,
        INTENT_MOVIE_SEARCH, INTENT_MOVIE_BOOKING
    }
    if intent in bengaluru_intents:
        t_lower = (user_message or "").lower()
        # Extract city names for flights
        if intent in (INTENT_FLIGHT_SEARCH, INTENT_FLIGHT_BOOKING):
            state.departure_city = state.departure_city or "Bengaluru"
            cities = {
                "delhi": "Delhi", "mumbai": "Mumbai", "chennai": "Chennai",
                "hyderabad": "Hyderabad", "kolkata": "Kolkata", "goa": "Goa",
                "kochi": "Kochi", "jaipur": "Jaipur", "pune": "Pune",
                "ahmedabad": "Ahmedabad", "dubai": "Dubai", "singapore": "Singapore",
                "london": "London", "bangkok": "Bangkok"
            }
            for key, city in cities.items():
                if key in t_lower:
                    state.destination_city = city
                    break
            # Extract passenger count (digits or spelled-out words)
            word_num_map = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
            m_pax = re.search(r"(\d+|one|two|three|four|five|six)(?:\s+(?:flight|airline|economy|business|premium))?\s+(?:passenger|passengers|person|people|ticket|tickets|adult|adults)", t_lower)
            if m_pax:
                val = m_pax.group(1)
                state.passenger_count = int(val) if val.isdigit() else word_num_map.get(val, 1)
            # Extract airline preference
            airlines = {"indigo": "IndiGo", "air india": "Air India", "akasa": "Akasa Air",
                        "spicejet": "SpiceJet", "air india express": "Air India Express"}
            for key, airline in airlines.items():
                if key in t_lower:
                    state.preferred_airline = airline
                    break
            if "one way" in t_lower or "one-way" in t_lower:
                state.trip_type = "one-way"
            elif "round trip" in t_lower or "round-trip" in t_lower or "return" in t_lower:
                state.trip_type = "round-trip"
            if "business" in t_lower:
                state.cabin_class = "Business"
            elif "premium" in t_lower:
                state.cabin_class = "Premium Economy"
            if parsed_dt.parsed_date:
                state.travel_date = parsed_dt.parsed_date

        # Extract hotel details
        elif intent in (INTENT_HOTEL_SEARCH, INTENT_HOTEL_BOOKING):
            bengaluru_areas_map = {
                "indiranagar": "Indiranagar", "koramangala": "Koramangala",
                "whitefield": "Whitefield", "electronic city": "Electronic City",
                "jayanagar": "Jayanagar", "jp nagar": "JP Nagar",
                "marathahalli": "Marathahalli", "hebbal": "Hebbal",
                "mg road": "MG Road", "rajajinagar": "Rajajinagar",
                "malleshwaram": "Malleshwaram", "majestic": "Majestic",
                "near airport": "Near Airport", "airport": "Near Airport",
                "yelahanka": "Yelahanka",
            }
            for key, area in bengaluru_areas_map.items():
                if key in t_lower:
                    state.hotel_area = area
                    break
            if not state.hotel_area:
                for city in ["mumbai", "delhi", "chennai", "hyderabad", "goa", "pune", "kolkata"]:
                    if city in t_lower:
                        state.hotel_area = city.capitalize()
                        break
            if parsed_dt.parsed_date:
                state.checkin_date = parsed_dt.parsed_date
            m_budget = re.search(r"(?:under|below|within|budget)\s*(?:₹|rs\.?|inr)?\s*(\d[\d,]*)", t_lower)
            if m_budget:
                state.hotel_budget = m_budget.group(1).replace(",", "")
            categories = {"5 star": "5-star", "5-star": "5-star", "luxury": "5-star",
                          "4 star": "4-star", "4-star": "4-star", "3 star": "3-star",
                          "budget": "Budget", "hostel": "Hostel"}
            for key, cat in categories.items():
                if key in t_lower:
                    state.hotel_category = cat
                    break

        # Extract restaurant details
        elif intent in (INTENT_RESTAURANT_SEARCH, INTENT_RESTAURANT_RESERVATION):
            cuisines = {"south indian": "South Indian", "north indian": "North Indian",
                        "chinese": "Chinese", "italian": "Italian", "dosa": "South Indian",
                        "biryani": "Non-Vegetarian", "vegetarian": "Vegetarian", "veg": "Vegetarian",
                        "non-veg": "Non-Vegetarian", "cafe": "Cafe", "fast food": "Fast Food",
                        "fine dining": "Fine Dining"}
            for key, cuisine in cuisines.items():
                if key in t_lower:
                    state.cuisine_preference = cuisine
                    break
            bengaluru_areas_map2 = {
                "indiranagar": "Indiranagar", "koramangala": "Koramangala",
                "whitefield": "Whitefield", "jayanagar": "Jayanagar",
                "malleshwaram": "Malleshwaram", "mg road": "MG Road",
                "hsr": "HSR Layout", "jp nagar": "JP Nagar",
                "marathahalli": "Marathahalli", "electronic city": "Electronic City",
            }
            for key, area in bengaluru_areas_map2.items():
                if key in t_lower:
                    state.restaurant_area = area
                    break
            m_party = re.search(r"(?:for|table for|party of)\s*(\d+)", t_lower)
            if m_party:
                state.party_size = int(m_party.group(1))

        # Extract movie details
        elif intent in (INTENT_MOVIE_SEARCH, INTENT_MOVIE_BOOKING):
            languages = {"kannada": "Kannada", "hindi": "Hindi", "english": "English",
                         "tamil": "Tamil", "telugu": "Telugu", "malayalam": "Malayalam"}
            for key, lang in languages.items():
                if key in t_lower:
                    state.movie_language = lang
                    break
            movie_areas = {
                "koramangala": "Koramangala", "whitefield": "Whitefield",
                "rajajinagar": "Rajajinagar", "jayanagar": "Jayanagar",
                "marathahalli": "Marathahalli", "mg road": "MG Road",
                "malleshwaram": "Malleshwaram", "yelahanka": "Yelahanka",
            }
            for key, area in movie_areas.items():
                if key in t_lower:
                    state.movie_area = area
                    break
            word_num_map = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
            m_tickets = re.search(r"(?:(\d+|one|two|three|four|five|six)\s*(?:ticket|seat)s?|(?:tickets?|seats?)\s*(?:for\s*)?(\d+|one|two|three|four|five|six))", t_lower)
            if m_tickets:
                val = m_tickets.group(1) or m_tickets.group(2)
                state.num_tickets = int(val) if val.isdigit() else word_num_map.get(val, 1)

        # Let RAG/LLM generate the response with enriched state context
        return state, None

    # ---- SUPPORT ----
    if intent == INTENT_SUPPORT:
        state.support_request_status = SUPPORT_LOGGED
        return state, None

    # ---- PRICING / GENERAL ----
    return state, None
