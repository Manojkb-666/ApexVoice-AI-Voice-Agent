"""
Flight Adapter — Feasibility-Honest, Zero-Paid-API
====================================================

FEASIBILITY AUDIT RESULTS (Phase 8):
--------------------------------------
SOURCE                  | STATUS
------------------------|-------------------------------------------------------
Aviationstack free tier | Requires free API key; 100 req/month; NO schedules on free tier → REQUIRES_OPTIONAL_KEY
OpenSky Network API     | No key for anonymous; non-commercial use only per ToS → NOT SUITABLE for production assistant
GoIndigo / Air India    | No public developer API; booking done on official sites → NO_API
MakeMyTrip / Cleartrip | No free public API → NO_API
BLR Airport FIDs        | HTML page only, no structured API → NO_SCRAPING (ToS)

CONCLUSION:
  Live fare / schedule data requires either a paid API key OR manual website lookup.
  This adapter provides:
  1. Official airline booking links (always available, zero API cost)
  2. Sample fare ranges from KB (SAMPLE_REFERENCE, clearly labelled)
  3. If AVIATIONSTACK_API_KEY is set in .env, fetches live flight status (optional)

The adapter NEVER fabricates prices, PNRs, or availability.
"""

from __future__ import annotations

import os
import logging
from typing import Optional

from .base import BaseSourceAdapter, DataRecord, LIVE_VERIFIED, SAMPLE_REFERENCE, UNAVAILABLE

logger = logging.getLogger("voice_agent.live_data.flight")

# Official booking links — always available, zero cost
AIRLINE_LINKS: dict[str, dict] = {
    "indigo":          {"name": "IndiGo",           "url": "https://www.goindigo.in",             "terminal": "T1 (domestic) / T2 (international)"},
    "air india":       {"name": "Air India",         "url": "https://www.airindia.com",            "terminal": "T2 (all flights)"},
    "air india express": {"name": "Air India Express", "url": "https://www.airindiaexpress.com",   "terminal": "T2 (all flights)"},
    "akasa":           {"name": "Akasa Air",         "url": "https://www.akasaair.com",            "terminal": "T1 (domestic)"},
    "spicejet":        {"name": "SpiceJet",          "url": "https://www.spicejet.com",            "terminal": "T1 (domestic)"},
    "emirates":        {"name": "Emirates",          "url": "https://www.emirates.com",            "terminal": "T2 (international)"},
    "singapore airlines": {"name": "Singapore Airlines", "url": "https://www.singaporeair.com",   "terminal": "T2 (international)"},
    "qatar airways":   {"name": "Qatar Airways",     "url": "https://www.qatarairways.com",        "terminal": "T2 (international)"},
}

# Booking aggregators — free for users
AGGREGATOR_LINKS = [
    {"name": "MakeMyTrip",  "url": "https://www.makemytrip.com/flights/"},
    {"name": "Cleartrip",   "url": "https://www.cleartrip.com/flights/"},
    {"name": "Goibibo",     "url": "https://www.goibibo.com/flights/"},
    {"name": "Yatra",       "url": "https://www.yatra.com/flights"},
    {"name": "BLR Airport Flight Info", "url": "https://www.bengaluruairport.com/flight-information"},
]

# Sample fare ranges from verified KB (Phase 7)
SAMPLE_ROUTES = {
    ("bengaluru", "delhi"):   {"duration": "2h 40m", "sample_fare": "₹3,500 – ₹12,000", "airlines": ["IndiGo", "Air India", "Akasa Air"]},
    ("bengaluru", "mumbai"):  {"duration": "1h 50m", "sample_fare": "₹3,000 – ₹10,000", "airlines": ["IndiGo", "Air India", "Akasa Air"]},
    ("bengaluru", "goa"):     {"duration": "1h 15m", "sample_fare": "₹2,500 – ₹8,000",  "airlines": ["IndiGo", "Air India", "SpiceJet"]},
    ("bengaluru", "chennai"): {"duration": "1h 00m", "sample_fare": "₹2,500 – ₹7,000",  "airlines": ["IndiGo", "Air India"]},
    ("bengaluru", "hyderabad"): {"duration": "1h 15m", "sample_fare": "₹2,500 – ₹8,000", "airlines": ["IndiGo", "Air India", "Akasa Air"]},
    ("bengaluru", "kolkata"): {"duration": "2h 45m", "sample_fare": "₹4,000 – ₹13,000", "airlines": ["IndiGo", "Air India"]},
    ("bengaluru", "kochi"):   {"duration": "1h 10m", "sample_fare": "₹2,500 – ₹7,000",  "airlines": ["IndiGo", "Air India"]},
    ("bengaluru", "jaipur"):  {"duration": "2h 30m", "sample_fare": "₹4,000 – ₹12,000", "airlines": ["IndiGo", "Air India"]},
    ("bengaluru", "pune"):    {"duration": "1h 40m", "sample_fare": "₹3,000 – ₹9,000",  "airlines": ["IndiGo", "Air India"]},
    ("bengaluru", "dubai"):   {"duration": "4h 00m", "sample_fare": "₹12,000 – ₹35,000","airlines": ["Air India Express", "Emirates", "IndiGo"]},
    ("bengaluru", "singapore"):{"duration":"4h 30m", "sample_fare": "₹14,000 – ₹40,000","airlines": ["Singapore Airlines", "IndiGo", "Scoot"]},
}


class FlightAdapter(BaseSourceAdapter):
    category    = "flight"
    source_name = "Official Airline Booking Links"
    source_url  = "https://www.bengaluruairport.com/flight-information"

    # Optional: live flight status via Aviationstack free key (100 req/month)
    _aviationstack_key: Optional[str] = None

    def __init__(self) -> None:
        super().__init__()
        self._aviationstack_key = os.environ.get("AVIATIONSTACK_API_KEY", "").strip() or None
        if self._aviationstack_key:
            logger.info("Flight adapter: Aviationstack key configured (optional live flight status enabled)")
        else:
            logger.info("Flight adapter: No Aviationstack key — using booking links + sample fares only")

    async def _fetch(self, **kwargs) -> DataRecord:
        # This adapter doesn't make a real HTTP call in the base flow;
        # flight data is assembled from static KB + booking links.
        # Optional live status call happens in fetch_live_status().
        return self._build_route_record(**kwargs)

    def _build_route_record(
        self,
        origin: str = "bengaluru",
        destination: str = "",
        date: Optional[str] = None,
        airline: Optional[str] = None,
        passengers: int = 1,
    ) -> DataRecord:
        origin_l = origin.lower().strip()
        dest_l   = destination.lower().strip()

        route_key = (origin_l, dest_l)
        route_info = SAMPLE_ROUTES.get(route_key) or SAMPLE_ROUTES.get((dest_l, origin_l))

        # Build airline-specific links
        booking_links = []
        if airline:
            al = airline.lower()
            matched = next((v for k, v in AIRLINE_LINKS.items() if k in al or al in k), None)
            if matched:
                booking_links.append({"name": matched["name"], "url": matched["url"]})

        booking_links += [{"name": a["name"], "url": a["url"]} for a in AGGREGATOR_LINKS]

        if route_info:
            data = {
                "origin": origin.title(),
                "destination": destination.title(),
                "date": date or "check with airline",
                "passengers": passengers,
                "airline_preference": airline or "any",
                "estimated_duration": route_info["duration"],
                "sample_fare_range": route_info["sample_fare"],
                "sample_fare_note": (
                    "SAMPLE REFERENCE — Actual fares vary by date, demand, and booking time. "
                    "Check official airline sites or aggregators for current prices."
                ),
                "airlines_on_route": route_info["airlines"],
                "live_data_available": False,
                "live_data_note": (
                    "Real-time fare and seat availability require checking the airline or booking platform directly. "
                    "Ava cannot access live fares without a paid flight API subscription."
                ),
            }
            verification_status = SAMPLE_REFERENCE
        else:
            data = {
                "origin": origin.title(),
                "destination": destination.title(),
                "date": date or "check with airline",
                "passengers": passengers,
                "sample_fare_range": "Not in Ava's reference database",
                "live_data_available": False,
                "live_data_note": (
                    "This route is not in Ava's reference database. "
                    "Please check the airline websites or booking platforms for current availability."
                ),
            }
            verification_status = UNAVAILABLE

        return DataRecord(
            source_name=self.source_name,
            source_url=self.source_url,
            data_category=self.category,
            is_live=False,
            verification_status=verification_status,
            last_verified_at="2026-11-28T00:00:00+05:30",
            data=data,
            booking_links=booking_links,
            fallback_message=(
                f"I can share sample fare ranges and direct you to official booking sites. "
                f"For exact current prices and availability, please check the airline site or "
                f"a booking platform like MakeMyTrip or Cleartrip."
            ),
        )

    async def fetch_route(
        self,
        origin: str = "bengaluru",
        destination: str = "",
        date: Optional[str] = None,
        airline: Optional[str] = None,
        passengers: int = 1,
    ) -> DataRecord:
        cache_key = self._make_key(origin, destination, date or "any", airline or "any", str(passengers))
        return await self.fetch(cache_key, origin=origin, destination=destination,
                                date=date, airline=airline, passengers=passengers)

    async def fetch_live_status(self, flight_number: str) -> DataRecord:
        """
        Optional: fetch live flight status via Aviationstack free key.
        Returns UNAVAILABLE if no key is configured.
        """
        if not self._aviationstack_key:
            return DataRecord(
                source_name="Aviationstack (not configured)",
                source_url="https://aviationstack.com",
                data_category=self.category,
                is_live=False,
                verification_status=UNAVAILABLE,
                fallback_message=(
                    "Live flight status is not available in this installation. "
                    "To enable it, set AVIATIONSTACK_API_KEY in your .env file (free tier: 100 requests/month). "
                    "Check https://www.bengaluruairport.com/flight-information for live departure/arrival boards."
                ),
            )

        cache_key = f"flight:{self._make_key('status', flight_number)}"
        from .base import live_data_cache, CACHE_TTL
        cached = live_data_cache.get(cache_key)
        if cached is not None:
            cached.cache_hit = True
            return cached

        try:
            resp = await self._client.get(
                "http://api.aviationstack.com/v1/flights",
                params={"access_key": self._aviationstack_key, "flight_iata": flight_number.upper()},
                timeout=8.0,
            )
            resp.raise_for_status()
            raw = resp.json()
            flights = raw.get("data", [])
            if not flights:
                return self._unavailable("no data returned for flight number")
            fl = flights[0]
            data = {
                "flight_number": flight_number.upper(),
                "airline": fl.get("airline", {}).get("name"),
                "status":  fl.get("flight_status"),
                "departure": {
                    "airport": fl.get("departure", {}).get("airport"),
                    "iata":    fl.get("departure", {}).get("iata"),
                    "scheduled": fl.get("departure", {}).get("scheduled"),
                    "actual":    fl.get("departure", {}).get("actual"),
                    "delay_min": fl.get("departure", {}).get("delay"),
                },
                "arrival": {
                    "airport": fl.get("arrival", {}).get("airport"),
                    "iata":    fl.get("arrival", {}).get("iata"),
                    "scheduled": fl.get("arrival", {}).get("scheduled"),
                    "estimated": fl.get("arrival", {}).get("estimated"),
                    "delay_min": fl.get("arrival", {}).get("delay"),
                },
            }
            record = DataRecord(
                source_name="Aviationstack",
                source_url="https://aviationstack.com",
                data_category=self.category,
                is_live=True,
                verification_status=LIVE_VERIFIED,
                data=data,
                booking_links=AGGREGATOR_LINKS,
            )
            live_data_cache.set(cache_key, record, CACHE_TTL.get("flight", 300))
            return record
        except Exception as exc:
            logger.warning(f"Aviationstack call failed: {exc}")
            return self._unavailable(str(exc))


flight_adapter = FlightAdapter()
