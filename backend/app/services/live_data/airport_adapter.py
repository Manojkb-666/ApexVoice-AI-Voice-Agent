"""
Airport Adapter — Kempegowda International Airport (BLR)
======================================================

FEASIBILITY AUDIT RESULTS (Phase 8):
--------------------------------------
SOURCE                             | STATUS
-----------------------------------|--------------------------------------------
bengaluruairport.com               | No free JSON API; HTML FIDs only → STATIC_VERIFIED + official link
BMTC Vayu Vajra                    | Static route schedule verified; no live bus GPS API → STATIC_VERIFIED
Open-Meteo (BLR Airport 13.1979°N) | Free, no API key, CC BY 4.0 → LIVE_VERIFIED (optional weather enrichment)

This adapter provides verified static airport info (terminals, helpline,
BMTC Vayu Vajra routes) and can optionally attach live airport weather.
"""

from __future__ import annotations

from typing import Optional

from .base import BaseSourceAdapter, DataRecord, STATIC_VERIFIED
from .weather_adapter import weather_adapter

AIRPORT_INFO = {
    "name": "Kempegowda International Airport (BLR)",
    "iata": "BLR",
    "icao": "VOBL",
    "address": "Devanahalli, Bengaluru, Karnataka 560300, India",
    "helpline": "+91 80 6678 2727",
    "website": "https://www.bengaluruairport.com",
    "terminals": {
        "T1": "Domestic flights for IndiGo (domestic only), Akasa Air, SpiceJet, and Alliance Air.",
        "T2": "ALL international flights (including IndiGo international) plus ALL Air India and Air India Express flights (both domestic and international).",
        "inter_terminal_shuttle": "Free 24/7 shuttle buses operate between T1 and T2 every 10-15 minutes.",
    },
    "bmtc_vayu_vajra": [
        {"route": "KIA-9", "destination": "Majestic (Kempegowda Bus Station) via Hebbal (24/7)"},
        {"route": "KIA-5", "destination": "Banashankari TTMC via Jayanagar"},
        {"route": "KIA-8", "destination": "Electronic City Phase 1 via Silk Board & Marathahalli"},
        {"route": "KIA-4 / KIA-4A", "destination": "HAL Main Gate / Whitefield TTMC via Indiranagar"},
        {"route": "KIA-7 / KIA-7A", "destination": "HSR Layout (BDA Complex) via Silk Board / Domlur"},
        {"route": "KIA-10", "destination": "Mysore Road Satellite Bus Station"},
        {"route": "KIA-14", "destination": "Royal Meenakshi Mall (Bannerghatta Road)"},
    ],
    "sample_transport_fares": {
        "bmtc_vayu_vajra": "₹250 – ₹360 (sample range; UPI & cash accepted)",
        "taxi_ola_uber": "₹800 – ₹1,500 to city centre (approx. 60-90 mins depending on traffic)",
    },
    "namma_metro": "Airport Line under construction; no direct metro link yet.",
}

AIRPORT_LINKS = [
    {"name": "BLR Airport Official Site", "url": "https://www.bengaluruairport.com"},
    {"name": "BLR Live Flight Information", "url": "https://www.bengaluruairport.com/flight-information"},
    {"name": "BMTC Official Site", "url": "https://mybmtc.karnataka.gov.in"},
]


class AirportAdapter(BaseSourceAdapter):
    category    = "airport"
    source_name = "Kempegowda International Airport (Verified Static KB)"
    source_url  = "https://www.bengaluruairport.com"

    async def _fetch(self, **kwargs) -> DataRecord:
        include_weather = kwargs.get("include_weather", False)
        data = dict(AIRPORT_INFO)
        if include_weather:
            weather_rec = await weather_adapter.fetch_bengaluru(location="airport")
            data["airport_weather"] = {
                "is_live": weather_rec.is_live,
                "verification_status": weather_rec.verification_status,
                "source_name": weather_rec.source_name,
                "current": weather_rec.data.get("current") if weather_rec.is_live else None,
                "fallback_message": weather_rec.fallback_message,
            }
        return DataRecord(
            source_name=self.source_name,
            source_url=self.source_url,
            data_category=self.category,
            is_live=False,
            verification_status=STATIC_VERIFIED,
            last_verified_at="2026-11-28T00:00:00+05:30",
            data=data,
            booking_links=AIRPORT_LINKS,
        )

    async def get_info(self, include_weather: bool = False) -> DataRecord:
        cache_key = self._make_key("blr", str(include_weather))
        # Do not cache weather inside long airport cache if include_weather is True;
        # weather_adapter manages its own 15m TTL.
        ttl = 900 if include_weather else 3600
        return await self.fetch(cache_key, ttl=ttl, include_weather=include_weather)


airport_adapter = AirportAdapter()
