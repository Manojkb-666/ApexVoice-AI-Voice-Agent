"""
Restaurant Adapter — KB Reference + Official Links
===================================================

FEASIBILITY AUDIT RESULTS (Phase 8):
--------------------------------------
SOURCE                   | STATUS
-------------------------|-------------------------------------------------------
Zomato Developer API     | DEPRECATED — shut down. No public API available.
Swiggy API               | No public developer API.
Google Places API        | Free tier (200 USD/month credit) requires API key → OPTIONAL_KEY
Yelp Fusion API          | India coverage poor; requires free key → OPTIONAL_KEY

CONCLUSION:
  No zero-credential live restaurant data API exists for Bengaluru.
  This adapter provides:
  1. Curated restaurant listings from KB (STATIC_VERIFIED / SAMPLE_REFERENCE)
  2. Official discovery links: Zomato, Swiggy Dineout, EazyDiner
  3. Cuisine, area, dietary filtering
  4. Clear indication of SAMPLE_REFERENCE status

Ava never claims table availability or confirms reservations.
"""

from __future__ import annotations

from typing import Optional

from .base import BaseSourceAdapter, DataRecord, STATIC_VERIFIED, SAMPLE_REFERENCE

RESERVATION_PLATFORMS = [
    {"name": "Zomato Bengaluru",   "url": "https://www.zomato.com/bangalore"},
    {"name": "Swiggy Dineout",     "url": "https://www.swiggy.com/dineout"},
    {"name": "EazyDiner Bengaluru","url": "https://www.eazydiner.com/bangalore"},
]

RESTAURANT_KB: list[dict] = [
    # --- VERIFIED (genuinely iconic Bengaluru institutions) ---
    {
        "name": "MTR (Mavalli Tiffin Rooms)",
        "area": "Lalbagh", "cuisine": "South Indian Vegetarian",
        "is_veg": True, "sample_price": "₹150 – ₹350/person",
        "website": "https://www.mavallitiffinrooms.com",
        "zomato": "https://www.zomato.com/bangalore/mavalli-tiffin-room-mtr-basavanagudi",
        "tags": ["vegetarian", "south indian", "heritage", "iconic", "dosa", "idli", "breakfast"],
        "verification_status": STATIC_VERIFIED,
        "note": "Operating since 1924. Famous for rava idli and masala dosa.",
    },
    {
        "name": "Vidyarthi Bhavan",
        "area": "Basavanagudi / Gandhi Bazaar", "cuisine": "South Indian Vegetarian",
        "is_veg": True, "sample_price": "₹100 – ₹250/person",
        "website": "https://vidyarthibhavan.in",
        "zomato": "https://www.zomato.com/bangalore/vidyarthi-bhavan-basavanagudi",
        "tags": ["vegetarian", "south indian", "heritage", "dosa", "breakfast"],
        "verification_status": STATIC_VERIFIED,
        "note": "Established 1943. Legendary crispy ghee masala dosa.",
    },
    {
        "name": "CTR (Central Tiffin Room)",
        "area": "Malleshwaram", "cuisine": "South Indian Vegetarian",
        "is_veg": True, "sample_price": "₹80 – ₹200/person",
        "website": None,
        "zomato": "https://www.zomato.com/bangalore/central-tiffin-room-malleshwaram",
        "tags": ["vegetarian", "south indian", "heritage", "benne dosa", "breakfast"],
        "verification_status": STATIC_VERIFIED,
        "note": "Famous for benne (butter) dosa.",
    },
    # --- SAMPLE_REFERENCE (real restaurants, prices approximate) ---
    {
        "name": "Meghana Foods",
        "area": "Koramangala / Indiranagar", "cuisine": "Andhra / Biryani",
        "is_veg": False, "sample_price": "₹300 – ₹600/person",
        "website": "https://meghanafoods.co.in",
        "zomato": "https://www.zomato.com/bangalore/meghana-foods-koramangala-5th-block",
        "tags": ["non-vegetarian", "biryani", "andhra", "popular"],
        "verification_status": SAMPLE_REFERENCE,
    },
    {
        "name": "Toit Brewpub",
        "area": "Indiranagar (100 Feet Road)", "cuisine": "Craft Beer / Continental / Pub",
        "is_veg": False, "sample_price": "₹800 – ₹1,800/person",
        "website": "https://toit.in",
        "zomato": "https://www.zomato.com/bangalore/toit-indiranagar",
        "tags": ["craft beer", "pub", "continental", "indiranagar", "brewpub"],
        "verification_status": SAMPLE_REFERENCE,
    },
    {
        "name": "Empire Restaurant",
        "area": "Multiple locations (MG Road, Indiranagar, etc.)", "cuisine": "Biryani / Kebabs",
        "is_veg": False, "sample_price": "₹300 – ₹600/person",
        "website": None,
        "zomato": "https://www.zomato.com/bangalore/empire-restaurant-mg-road",
        "tags": ["non-vegetarian", "biryani", "kebabs", "late-night"],
        "verification_status": SAMPLE_REFERENCE,
    },
    {
        "name": "Brahmin's Coffee Bar",
        "area": "Shankarapuram", "cuisine": "South Indian Vegetarian",
        "is_veg": True, "sample_price": "₹50 – ₹150/person",
        "website": None,
        "zomato": "https://www.zomato.com/bangalore/brahmins-coffee-bar-basavanagudi",
        "tags": ["vegetarian", "south indian", "idli", "coffee", "budget"],
        "verification_status": SAMPLE_REFERENCE,
    },
    {
        "name": "Third Wave Coffee",
        "area": "Multiple locations across Bengaluru", "cuisine": "Coffee / Cafe",
        "is_veg": True, "sample_price": "₹200 – ₹600/person",
        "website": "https://thirdwavecoffee.in",
        "zomato": "https://www.zomato.com/bangalore/third-wave-coffee-indiranagar",
        "tags": ["cafe", "coffee", "vegetarian-friendly", "specialty coffee"],
        "verification_status": SAMPLE_REFERENCE,
    },
    {
        "name": "Karavalli (The Gateway Hotel)",
        "area": "Residency Road", "cuisine": "Coastal / Fine Dining",
        "is_veg": False, "sample_price": "₹2,000 – ₹4,000/person",
        "website": "https://www.ihg.com",
        "zomato": "https://www.zomato.com/bangalore/karavalli-residency-road",
        "tags": ["fine dining", "coastal", "seafood", "award-winning"],
        "verification_status": SAMPLE_REFERENCE,
    },
    {
        "name": "Truffles (Burgers)",
        "area": "Indiranagar / Koramangala / multiple", "cuisine": "Burgers / American",
        "is_veg": False, "sample_price": "₹400 – ₹900/person",
        "website": None,
        "zomato": "https://www.zomato.com/bangalore/truffles-indiranagar",
        "tags": ["burgers", "american", "casual", "popular"],
        "verification_status": SAMPLE_REFERENCE,
    },
]


class RestaurantAdapter(BaseSourceAdapter):
    category    = "restaurant"
    source_name = "ApexVoice Bengaluru Restaurant Knowledge Base"
    source_url  = "https://www.zomato.com/bangalore"

    async def _fetch(self, **kwargs) -> DataRecord:
        return self._search(**kwargs)

    def _search(
        self,
        area: Optional[str] = None,
        cuisine: Optional[str] = None,
        vegetarian: Optional[bool] = None,
        budget_max_per_person: Optional[int] = None,
        occasion: Optional[str] = None,
    ) -> DataRecord:
        results = list(RESTAURANT_KB)

        if area:
            area_l = area.lower()
            filtered = [r for r in results if area_l in r["area"].lower() or any(area_l in t for t in r["tags"])]
            if filtered:
                results = filtered

        if vegetarian is True:
            veg = [r for r in results if r["is_veg"]]
            if veg:
                results = veg

        if cuisine:
            cuis_l = cuisine.lower()
            filtered = [r for r in results if cuis_l in r["cuisine"].lower() or any(cuis_l in t for t in r["tags"])]
            if filtered:
                results = filtered

        if occasion:
            occ_l = occasion.lower()
            filtered = [r for r in results if any(occ_l in t for t in r["tags"])]
            if filtered:
                results = filtered

        top = results[:4]

        booking_links = []
        for r in top:
            if r.get("zomato"):
                booking_links.append({"name": r["name"] + " on Zomato", "url": r["zomato"]})
        booking_links += RESERVATION_PLATFORMS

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
                    "area": area, "cuisine": cuisine,
                    "vegetarian": vegetarian, "occasion": occasion,
                },
                "live_availability": False,
                "note": (
                    "SAMPLE REFERENCE — Prices, hours, and availability change. "
                    "Check Zomato, Swiggy Dineout, or EazyDiner for current information and table bookings."
                ),
            },
            booking_links=booking_links,
            fallback_message=(
                "I found some restaurant options. These are sample reference details — "
                "check Zomato or Swiggy Dineout for current menus, prices, and table availability."
            ),
        )

    async def search(
        self,
        area: Optional[str] = None,
        cuisine: Optional[str] = None,
        vegetarian: Optional[bool] = None,
        budget_max_per_person: Optional[int] = None,
        occasion: Optional[str] = None,
    ) -> DataRecord:
        cache_key = self._make_key(area or "", cuisine or "", str(vegetarian), str(budget_max_per_person or ""), occasion or "")
        return await self.fetch(cache_key, area=area, cuisine=cuisine, vegetarian=vegetarian,
                                budget_max_per_person=budget_max_per_person, occasion=occasion)


restaurant_adapter = RestaurantAdapter()
