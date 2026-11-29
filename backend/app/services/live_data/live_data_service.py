"""
Unified Live Data Orchestrator for ApexVoice Phase 8
====================================================
Routes intents and slots from ConversationState to the appropriate
source adapter, returns structured DataRecord with freshness metadata,
and formats voice-friendly grounding context for Ava.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

from .base import DataRecord, CACHE_TTL, live_data_cache, LIVE_VERIFIED, STATIC_VERIFIED, SAMPLE_REFERENCE, UNAVAILABLE
from .weather_adapter import weather_adapter
from .flight_adapter import flight_adapter
from .airport_adapter import airport_adapter
from .hotel_adapter import hotel_adapter
from .restaurant_adapter import restaurant_adapter
from .movie_adapter import movie_adapter

logger = logging.getLogger("voice_agent.live_data.service")


class LiveDataService:
    """Orchestrates live/static source adapters for Ava and API routes."""

    def get_source_catalog(self) -> Dict[str, Any]:
        """Returns honest feasibility status of all configured data sources."""
        return {
            "weather": {
                "source": "Open-Meteo",
                "url": "https://open-meteo.com/",
                "mode": "LIVE_VERIFIED",
                "requires_key": False,
                "cache_ttl_seconds": CACHE_TTL["weather"],
                "notes": "Genuinely free, open-access weather API (CC BY 4.0) with no credentials required.",
            },
            "airport": {
                "source": "Kempegowda International Airport (BLR) Verified KB",
                "url": "https://www.bengaluruairport.com",
                "mode": "STATIC_VERIFIED",
                "requires_key": False,
                "cache_ttl_seconds": CACHE_TTL["airport"],
                "notes": "Official terminal split, address, helpline, and BMTC Vayu Vajra routes. Live FIDs require checking website.",
            },
            "flight": {
                "source": "Official Airline Links + Sample KB (Optional Aviationstack)",
                "url": "https://www.bengaluruairport.com/flight-information",
                "mode": "LIVE_VERIFIED (if AVIATIONSTACK_API_KEY set)" if flight_adapter._aviationstack_key else "SAMPLE_REFERENCE + Official Booking Links",
                "requires_key": "Optional free key for Aviationstack status only (no schedules/fares on free tier)",
                "cache_ttl_seconds": CACHE_TTL["flight"],
                "notes": "Live fares and schedules require paid APIs; Ava provides official airline links and sample fare ranges.",
            },
            "hotel": {
                "source": "ApexVoice Bengaluru Hotel KB + Booking Links",
                "url": "https://www.booking.com/city/in/bengaluru.html",
                "mode": "SAMPLE_REFERENCE",
                "requires_key": "Partner/affiliate API required for live rates",
                "cache_ttl_seconds": CACHE_TTL["hotel"],
                "notes": "Curated Bengaluru hotels with area/budget filters and official booking links.",
            },
            "restaurant": {
                "source": "ApexVoice Bengaluru Restaurant KB + Zomato/Dineout Links",
                "url": "https://www.zomato.com/bangalore",
                "mode": "SAMPLE_REFERENCE",
                "requires_key": "Zomato developer API deprecated; Google Places requires API key",
                "cache_ttl_seconds": CACHE_TTL["restaurant"],
                "notes": "Curated Bengaluru dining options with dietary/area filters and reservation links.",
            },
            "movie": {
                "source": "ApexVoice Bengaluru Theatre KB + BookMyShow Links (Optional TMDB)",
                "url": "https://in.bookmyshow.com/explore/movies-bengaluru",
                "mode": "STATIC_VERIFIED (Theatres) + SAMPLE_REFERENCE (Prices)",
                "requires_key": "Optional free TMDB_API_KEY for movie metadata; showtimes not available via free API",
                "cache_ttl_seconds": CACHE_TTL["movie"],
                "notes": "Verified theatre locations and official BookMyShow/PVR INOX links; never invents showtimes.",
            },
        }

    async def query_for_intent(
        self,
        intent: str,
        user_message: str,
        slots: Optional[Dict[str, Any]] = None,
    ) -> Optional[DataRecord]:
        """
        Fetches the relevant DataRecord for a detected intent and conversation slots.
        Returns None for non-travel/non-live intents (e.g. ApexCloud pricing/demo).
        """
        slots = slots or {}
        msg_l = (user_message or "").lower()
        msg_words = set(re.findall(r"\b[a-z]+\b", msg_l))
        intent_u = (intent or "").upper()

        # Weather query (explicit weather words via word-boundary match so "hot" never matches "hotel")
        if msg_words.intersection({"weather", "temperature", "rain", "forecast", "climate", "hot", "cold"}):
            loc = "airport" if msg_words.intersection({"airport", "blr", "devanahalli"}) else "city"
            return await weather_adapter.fetch_bengaluru(location=loc)

        if intent_u in ("AIRPORT_INFO", "airport_info"):
            include_weather = any(w in msg_l for w in ["weather", "rain", "fog"])
            return await airport_adapter.get_info(include_weather=include_weather)

        if intent_u in ("FLIGHT_SEARCH", "FLIGHT_BOOKING", "flight_search", "flight_booking"):
            return await flight_adapter.fetch_route(
                origin=slots.get("departure_city") or "Bengaluru",
                destination=slots.get("destination_city") or "",
                date=slots.get("travel_date"),
                airline=slots.get("preferred_airline"),
                passengers=slots.get("passenger_count") or 1,
            )

        if intent_u in ("HOTEL_SEARCH", "HOTEL_BOOKING", "hotel_search", "hotel_booking"):
            budget_raw = slots.get("hotel_budget")
            budget_int = int(budget_raw) if budget_raw and str(budget_raw).isdigit() else None
            return await hotel_adapter.search(
                area=slots.get("hotel_area"),
                budget_max=budget_int,
                star=slots.get("hotel_category"),
                checkin=slots.get("checkin_date"),
                checkout=slots.get("checkout_date"),
                guests=slots.get("num_guests") or 1,
            )

        if intent_u in ("RESTAURANT_SEARCH", "RESTAURANT_RESERVATION", "restaurant_search", "restaurant_reservation"):
            dietary = (slots.get("dietary_requirement") or "").lower()
            is_veg = True if ("veg" in dietary or "vegetarian" in msg_l) else None
            return await restaurant_adapter.search(
                area=slots.get("restaurant_area"),
                cuisine=slots.get("cuisine_preference"),
                vegetarian=is_veg,
            )

        if intent_u in ("MOVIE_SEARCH", "MOVIE_BOOKING", "movie_search", "movie_booking"):
            return await movie_adapter.search(
                area=slots.get("movie_area"),
                language=slots.get("movie_language"),
            )

        return None

    def format_voice_context(self, record: DataRecord) -> str:
        """
        Formats a DataRecord into a concise grounding snippet for LLM prompt injection
        or deterministic voice response augmentation.
        """
        status_label = record.verification_status
        lines = [
            f"[SOURCE: {record.source_name} | URL: {record.source_url} | STATUS: {status_label} | LIVE: {record.is_live} | RETRIEVED_AT: {record.retrieved_at}]"
        ]
        if record.verification_status == UNAVAILABLE and record.fallback_message:
            lines.append(f"UNAVAILABLE_NOTICE: {record.fallback_message}")
        elif record.data_category == "weather" and record.is_live:
            cur = record.data.get("current", {})
            lines.append(
                f"Live Weather ({record.data.get('location')}): {cur.get('temperature_c')}°C, "
                f"{cur.get('condition')}, humidity {cur.get('humidity_pct')}%, wind {cur.get('wind_kph')} km/h."
            )
        elif record.data_category == "flight":
            d = record.data
            lines.append(
                f"Route: {d.get('origin')} to {d.get('destination') or 'destination needed'}. "
                f"Sample fare range (not live): {d.get('sample_fare_range')}. "
                f"Official links available: {', '.join(l['name'] for l in record.booking_links[:3])}."
            )
        elif record.data_category == "hotel":
            matches = record.data.get("matches", [])
            names = ", ".join(m["name"] for m in matches[:3])
            lines.append(
                f"Sample hotels: {names}. Live room availability is not connected; check Booking.com or MakeMyTrip."
            )
        elif record.data_category == "restaurant":
            matches = record.data.get("matches", [])
            names = ", ".join(m["name"] for m in matches[:3])
            lines.append(
                f"Sample restaurants: {names}. Check Zomato or Swiggy Dineout for live hours and table reservations."
            )
        elif record.data_category == "movie":
            theatres = record.data.get("theatres", [])
            names = ", ".join(t["name"] for t in theatres[:3])
            lines.append(
                f"Theatres: {names}. Live showtimes and seat availability are not connected; check BookMyShow."
            )
        elif record.data_category == "airport":
            lines.append(
                f"BLR Airport ({record.data.get('address')}): T1 handles domestic IndiGo/Akasa/SpiceJet; "
                f"T2 handles all international flights and all Air India/AI Express flights. Helpline: {record.data.get('helpline')}."
            )
        return "\n".join(lines)


live_data_service = LiveDataService()
