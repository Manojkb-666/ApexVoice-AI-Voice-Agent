"""
Movie/Theatre Adapter — KB Reference + Official Booking Links
=============================================================

FEASIBILITY AUDIT RESULTS (Phase 8):
--------------------------------------
SOURCE                   | STATUS
-------------------------|-------------------------------------------------------
BookMyShow API           | No public API; undocumented endpoints break frequently; ToS prohibits scraping → NOT SUITABLE
PVR INOX API             | No public API → NO_API
Cinepolis API            | No public API → NO_API
IMDb API                 | No free public API for showtimes → NO_API
TMDB API                 | Free API key required; provides movie metadata but NOT showtimes → OPTIONAL_KEY

CONCLUSION:
  Live showtimes, seat maps, and real-time ticket prices are NOT accessible
  without paid partnerships or ToS-violating scraping.

  This adapter provides:
  1. Theatre listings with areas, screen types, and booking links (STATIC_VERIFIED)
  2. General ticket price ranges from KB (SAMPLE_REFERENCE)
  3. Direct BookMyShow and PVR INOX app links
  4. TMDB movie metadata (title, overview, genre, rating) if TMDB_API_KEY set in .env

Ava NEVER claims specific showtimes, seat availability, or current movie titles.
"""

from __future__ import annotations

import os
from typing import Optional

from .base import BaseSourceAdapter, DataRecord, STATIC_VERIFIED, SAMPLE_REFERENCE, LIVE_VERIFIED, UNAVAILABLE

BOOKING_LINKS = [
    {"name": "BookMyShow Bengaluru Movies", "url": "https://in.bookmyshow.com/explore/movies-bengaluru"},
    {"name": "PVR INOX App",               "url": "https://www.pvrcinemas.com"},
    {"name": "Cinepolis App",               "url": "https://www.cinepoliscinemas.com"},
    {"name": "Paytm Movies",               "url": "https://paytm.com/movies"},
]

THEATRE_KB: list[dict] = [
    # Verified theatre names and locations — these change rarely
    {"name": "PVR Forum Mall", "area": "Koramangala", "chain": "PVR INOX",
     "address": "Forum Mall, 21 Hosur Rd, Koramangala, Bengaluru",
     "screens": "11 screens incl. IMAX and Gold Class",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["imax", "gold class", "koramangala", "forum mall"]},

    {"name": "PVR Orion Mall", "area": "Rajajinagar", "chain": "PVR INOX",
     "address": "Orion Mall, Dr Rajkumar Rd, Rajajinagar, Bengaluru",
     "screens": "Multiple screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["rajajinagar", "orion mall"]},

    {"name": "INOX Garuda Mall", "area": "MG Road / Ashok Nagar", "chain": "PVR INOX",
     "address": "Garuda Mall, Magrath Rd, Ashok Nagar, Bengaluru",
     "screens": "Multiple screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["mg road", "ashok nagar", "garuda mall"]},

    {"name": "INOX Mantri Square", "area": "Malleshwaram", "chain": "PVR INOX",
     "address": "Mantri Square Mall, Sampige Rd, Malleshwaram, Bengaluru",
     "screens": "Multiple screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["malleshwaram", "mantri square", "metro-accessible"]},

    {"name": "Cinepolis Royal Meenakshi Mall", "area": "Bannerghatta Road", "chain": "Cinepolis",
     "address": "Royal Meenakshi Mall, Bannerghatta Main Rd, Bengaluru",
     "screens": "Multiple screens incl. 4DX",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["4dx", "bannerghatta road", "royal meenakshi"]},

    {"name": "Cinepolis Nexus Shantiniketan", "area": "Whitefield", "chain": "Cinepolis",
     "address": "Nexus Shantiniketan Mall, Whitefield Main Rd, Bengaluru",
     "screens": "IMAX and premium screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["imax", "whitefield", "nexus shantiniketan"]},

    {"name": "Innovative Multiplex", "area": "Marathahalli", "chain": "Innovative",
     "address": "ITPL Main Rd, Marathahalli, Bengaluru",
     "screens": "Multiple screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["marathahalli", "east bengaluru"]},

    {"name": "PVR Phoenix Marketcity", "area": "Whitefield", "chain": "PVR INOX",
     "address": "Phoenix Marketcity, Whitefield Main Rd, Bengaluru",
     "screens": "Multiple screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["whitefield", "phoenix marketcity"]},

    {"name": "Gopalan Cinemas (JP Nagar)", "area": "JP Nagar", "chain": "Gopalan",
     "address": "Gopalan Signature Mall, JP Nagar, Bengaluru",
     "screens": "Multiple screens",
     "bms_url": "https://in.bookmyshow.com/explore/cinemas-bengaluru",
     "tags": ["jp nagar", "south bengaluru"]},
]

# Sample ticket price ranges from verified KB (Phase 7)
TICKET_PRICES = {
    "standard":  "₹150 – ₹350",
    "recliner":  "₹350 – ₹700",
    "imax":      "₹400 – ₹900",
    "4dx":       "₹500 – ₹1,000",
    "gold":      "₹600 – ₹1,200",
}


class MovieAdapter(BaseSourceAdapter):
    category    = "movie"
    source_name = "ApexVoice Bengaluru Theatre Knowledge Base"
    source_url  = "https://in.bookmyshow.com/explore/movies-bengaluru"

    _tmdb_key: Optional[str] = None

    def __init__(self) -> None:
        super().__init__()
        self._tmdb_key = os.environ.get("TMDB_API_KEY", "").strip() or None
        if self._tmdb_key:
            import logging
            logging.getLogger("voice_agent.live_data.movie").info(
                "Movie adapter: TMDB key configured (optional movie metadata enabled)"
            )

    async def _fetch(self, **kwargs) -> DataRecord:
        if "_tmdb_title" in kwargs:
            return await self._fetch_tmdb(kwargs["_tmdb_title"])
        return self._search(**kwargs)

    def _search(
        self,
        area: Optional[str] = None,
        language: Optional[str] = None,
        screen_type: Optional[str] = None,
    ) -> DataRecord:
        results = list(THEATRE_KB)

        if area:
            area_l = area.lower()
            filtered = [t for t in results if area_l in t["area"].lower() or any(area_l in tag for tag in t["tags"])]
            if filtered:
                results = filtered

        if screen_type:
            st_l = screen_type.lower()
            filtered = [t for t in results if any(st_l in tag for tag in t["tags"])]
            if filtered:
                results = filtered

        top = results[:4]

        return DataRecord(
            source_name=self.source_name,
            source_url=self.source_url,
            data_category=self.category,
            is_live=False,
            verification_status=STATIC_VERIFIED,
            last_verified_at="2026-11-28T00:00:00+05:30",
            data={
                "theatres": top,
                "search_params": {"area": area, "language": language, "screen_type": screen_type},
                "ticket_price_ranges": TICKET_PRICES,
                "live_showtimes": False,
                "note": (
                    "Theatre information is static reference. "
                    "SHOWTIMES, CURRENT MOVIES, and SEAT AVAILABILITY must be checked on BookMyShow "
                    "or the theatre's official app. Ava cannot access live showtime data."
                ),
                "languages_available": ["Kannada", "Hindi", "English", "Tamil", "Telugu", "Malayalam"],
            },
            booking_links=BOOKING_LINKS,
            fallback_message=(
                "I can tell you which theatres are near your preferred area. "
                "For current movies, showtimes, and tickets, please check BookMyShow "
                "at in.bookmyshow.com/explore/movies-bengaluru or the theatre's app."
            ),
        )

    async def search(
        self,
        area: Optional[str] = None,
        language: Optional[str] = None,
        screen_type: Optional[str] = None,
    ) -> DataRecord:
        cache_key = self._make_key(area or "", language or "", screen_type or "")
        return await self.fetch(cache_key, area=area, language=language, screen_type=screen_type)

    async def fetch_movie_metadata(self, title: str) -> DataRecord:
        """
        Optional: fetch movie metadata (overview, genre, rating) from TMDB free API.
        Returns UNAVAILABLE if no key configured.
        Note: TMDB does NOT provide showtimes or ticket prices.
        """
        if not self._tmdb_key:
            return DataRecord(
                source_name="TMDB (not configured)",
                source_url="https://www.themoviedb.org",
                data_category=self.category,
                is_live=False,
                verification_status=UNAVAILABLE,
                fallback_message=(
                    "Movie metadata lookup is not configured. To enable it, set TMDB_API_KEY in your .env file "
                    "(free TMDB account required). For current showtimes, check BookMyShow."
                ),
            )

        cache_key = self._make_key("tmdb", title)
        return await self.fetch(
            cache_key, ttl=86400,  # Movie metadata is very stable — cache 24h
            _tmdb_title=title
        )

    async def _fetch_tmdb(self, _tmdb_title: str) -> DataRecord:
        resp = await self._client.get(
            "https://api.themoviedb.org/3/search/movie",
            params={"api_key": self._tmdb_key, "query": _tmdb_title, "region": "IN"},
        )
        resp.raise_for_status()
        raw = resp.json()
        results = raw.get("results", [])
        if not results:
            return self._unavailable("no TMDB results for title")
        m = results[0]
        return DataRecord(
            source_name="TMDB",
            source_url="https://www.themoviedb.org",
            data_category=self.category,
            is_live=True,
            verification_status=LIVE_VERIFIED,
            data={
                "title":          m.get("title"),
                "original_title": m.get("original_title"),
                "overview":       m.get("overview"),
                "release_date":   m.get("release_date"),
                "rating":         m.get("vote_average"),
                "genre_ids":      m.get("genre_ids", []),
                "showtimes_note": "TMDB does not provide showtimes — check BookMyShow for current shows.",
            },
            booking_links=BOOKING_LINKS,
        )


movie_adapter = MovieAdapter()
