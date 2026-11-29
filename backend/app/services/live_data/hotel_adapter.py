"""
Hotel Adapter — Booking Link + KB Reference Only
=================================================

FEASIBILITY AUDIT RESULTS (Phase 8):
--------------------------------------
SOURCE                   | STATUS
-------------------------|-------------------------------------------------------
Booking.com API          | Requires affiliate partner account → NOT FREE
MakeMyTrip API           | No public API → NO_API
OYO API                  | No public API → NO_API
Agoda API                | Requires partner account → NOT FREE
Hotels.com API           | Requires partnership → NOT FREE

CONCLUSION:
  No zero-credential live hotel availability API exists for India.
  This adapter provides:
  1. Curated hotel listings from KB (STATIC_VERIFIED / SAMPLE_REFERENCE)
  2. Official booking links to external platforms
  3. Area and budget filtering from conversation state
  4. Clear indication that prices/availability must be checked on the platform

No availability or rate is ever claimed as confirmed.
"""

from __future__ import annotations

from typing import Optional

from .base import BaseSourceAdapter, DataRecord, STATIC_VERIFIED, SAMPLE_REFERENCE

BOOKING_PLATFORMS = [
    {"name": "Booking.com Bengaluru", "url": "https://www.booking.com/city/in/bengaluru.html"},
    {"name": "MakeMyTrip Hotels",     "url": "https://www.makemytrip.com/hotels/hotel-listing/?city=BANG"},
    {"name": "OYO Bengaluru",         "url": "https://www.oyorooms.com/hotels-in-bangalore/"},
    {"name": "Agoda Bengaluru",       "url": "https://www.agoda.com/city/bangalore-in.html"},
    {"name": "Goibibo Hotels",        "url": "https://www.goibibo.com/hotels/hotels-in-bengaluru/"},
]

# Static KB records — SAMPLE_REFERENCE (prices are illustrative)
HOTEL_KB: list[dict] = [
    {
        "name": "The Leela Palace Bengaluru",
        "area": "Old Airport Road", "star": "5-star",
        "sample_price": "₹15,000 – ₹45,000/night",
        "website": "https://www.theleela.com",
        "booking_url": "https://www.booking.com/hotel/in/the-leela-palace-bangalore.html",
        "tags": ["luxury", "5-star", "spa", "fine dining"],
    },
    {
        "name": "ITC Gardenia",
        "area": "Residency Road", "star": "5-star",
        "sample_price": "₹12,000 – ₹35,000/night",
        "website": "https://www.itchotels.com",
        "booking_url": "https://www.booking.com",
        "tags": ["luxury", "5-star", "business"],
    },
    {
        "name": "Taj West End",
        "area": "Race Course Road", "star": "5-star",
        "sample_price": "₹12,000 – ₹30,000/night",
        "website": "https://www.tajhotels.com",
        "booking_url": "https://www.booking.com",
        "tags": ["luxury", "5-star", "heritage", "garden"],
    },
    {
        "name": "Lemon Tree Premier (Ulsoor Lake)",
        "area": "Ulsoor", "star": "4-star",
        "sample_price": "₹4,500 – ₹8,500/night",
        "website": "https://www.lemontreehotels.com",
        "booking_url": "https://www.booking.com/hotel/in/lemon-tree-premier-ulsoor-lake-bangalore.html",
        "tags": ["business", "4-star", "pool", "gym"],
    },
    {
        "name": "Courtyard by Marriott Bengaluru",
        "area": "Outer Ring Road / Hebbal", "star": "4-star",
        "sample_price": "₹5,000 – ₹10,000/night",
        "website": "https://www.marriott.com",
        "booking_url": "https://www.booking.com",
        "tags": ["business", "4-star", "it-corridor"],
    },
    {
        "name": "Treebo Hotels (Multiple Locations)",
        "area": "Various", "star": "3-star",
        "sample_price": "₹2,000 – ₹4,500/night",
        "website": "https://www.treebo.com",
        "booking_url": "https://www.treebo.com/hotels/bangalore/",
        "tags": ["mid-range", "3-star", "clean"],
    },
    {
        "name": "Ginger Hotels (Whitefield / Electronics City)",
        "area": "Whitefield / Electronics City", "star": "3-star",
        "sample_price": "₹2,500 – ₹4,000/night",
        "website": "https://www.gingerhotels.com",
        "booking_url": "https://www.gingerhotels.com",
        "tags": ["budget-friendly", "3-star", "it-corridor"],
    },
    {
        "name": "OYO Rooms (Budget, Multiple Locations)",
        "area": "Various", "star": "Budget",
        "sample_price": "₹800 – ₹2,500/night",
        "website": "https://www.oyorooms.com",
        "booking_url": "https://www.oyorooms.com/hotels-in-bangalore/",
        "tags": ["budget", "affordable"],
    },
    {
        "name": "Zostel Bengaluru (Koramangala)",
        "area": "Koramangala", "star": "Hostel",
        "sample_price": "₹800 – ₹2,500/night",
        "website": "https://www.zostel.com",
        "booking_url": "https://www.zostel.com",
        "tags": ["hostel", "backpacker", "social", "budget"],
    },
    {
        "name": "Airport Transit Hotels (Near BLR Airport)",
        "area": "Devanahalli / Near Airport", "star": "3-4 star",
        "sample_price": "₹3,000 – ₹8,000/night",
        "website": "https://www.booking.com",
        "booking_url": "https://www.booking.com/searchresults/in/bengaluru.html?ss=Bangalore+Airport",
        "tags": ["airport", "transit", "early-flight", "layover"],
    },
]


class HotelAdapter(BaseSourceAdapter):
    category    = "hotel"
    source_name = "ApexVoice Bengaluru Hotel Knowledge Base"
    source_url  = "https://www.booking.com/city/in/bengaluru.html"

    async def _fetch(self, **kwargs) -> DataRecord:
        return self._search(**kwargs)

    def _search(
        self,
        area: Optional[str] = None,
        budget_max: Optional[int] = None,
        star: Optional[str] = None,
        checkin: Optional[str] = None,
        checkout: Optional[str] = None,
        guests: int = 1,
    ) -> DataRecord:
        results = list(HOTEL_KB)

        # Filter by area
        if area:
            area_l = area.lower()
            filtered = [h for h in results if area_l in h["area"].lower() or
                        any(area_l in t for t in h["tags"])]
            if filtered:
                results = filtered

        # Filter by budget
        if budget_max:
            affordable = [h for h in results if int(h["sample_price"].split("₹")[1].replace(",", "").split()[0]) <= budget_max]
            if affordable:
                results = affordable

        # Filter by star rating
        if star:
            star_l = star.lower()
            filtered = [h for h in results if star_l in h["star"].lower() or any(star_l in t for t in h["tags"])]
            if filtered:
                results = filtered

        top = results[:4]

        booking_links = [{"name": h["name"], "url": h["booking_url"]} for h in top]
        booking_links += BOOKING_PLATFORMS[:3]

        return DataRecord(
            source_name=self.source_name,
            source_url=self.source_url,
            data_category=self.category,
            is_live=False,
            verification_status=SAMPLE_REFERENCE,
            last_verified_at="2026-11-28T00:00:00+05:30",
            data={
                "matches": top,
                "search_params": {
                    "area": area, "budget_max": budget_max,
                    "star": star, "checkin": checkin,
                    "checkout": checkout, "guests": guests,
                },
                "live_availability": False,
                "note": (
                    "SAMPLE REFERENCE — Prices and availability must be confirmed on the booking platform. "
                    "Ava cannot reserve rooms or verify current rates."
                ),
            },
            booking_links=booking_links,
            fallback_message=(
                "I found some accommodation options matching your preferences. "
                "Prices shown are sample reference ranges — please check the booking "
                "platform for current availability and exact rates."
            ),
        )

    async def search(
        self,
        area: Optional[str] = None,
        budget_max: Optional[int] = None,
        star: Optional[str] = None,
        checkin: Optional[str] = None,
        checkout: Optional[str] = None,
        guests: int = 1,
    ) -> DataRecord:
        cache_key = self._make_key(area or "", str(budget_max or ""), star or "", checkin or "", checkout or "")
        return await self.fetch(cache_key, area=area, budget_max=budget_max, star=star,
                                checkin=checkin, checkout=checkout, guests=guests)


hotel_adapter = HotelAdapter()
