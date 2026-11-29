"""
Live Data API Routes (ApexVoice Phase 8)
========================================
Provides REST endpoints to inspect source feasibility, query live weather
(Open-Meteo), query travel/hospitality/cinema adapters, and manage cache.
Zero paid APIs or credentials required.
"""

from typing import Optional
from fastapi import APIRouter, Query
from backend.app.services.live_data.base import live_data_cache
from backend.app.services.live_data.live_data_service import live_data_service
from backend.app.services.live_data.weather_adapter import weather_adapter
from backend.app.services.live_data.flight_adapter import flight_adapter
from backend.app.services.live_data.airport_adapter import airport_adapter
from backend.app.services.live_data.hotel_adapter import hotel_adapter
from backend.app.services.live_data.restaurant_adapter import restaurant_adapter
from backend.app.services.live_data.movie_adapter import movie_adapter

router = APIRouter(prefix="/live-data")


@router.get("/sources")
async def get_live_data_sources():
    """Returns the feasibility catalog and cache policies for all data sources."""
    return {
        "status": "ok",
        "paid_apis_used": False,
        "sources": live_data_service.get_source_catalog(),
    }


@router.get("/weather")
async def get_bengaluru_weather(
    location: str = Query("city", description="'city' or 'airport'")
):
    """Fetches live weather for Bengaluru city centre or BLR airport via Open-Meteo (free, no key)."""
    record = await weather_adapter.fetch_bengaluru(location=location)
    return record.model_dump()


@router.get("/airport")
async def get_airport_info(include_weather: bool = Query(False)):
    """Returns verified BLR airport terminal, helpline, and BMTC Vayu Vajra info."""
    record = await airport_adapter.get_info(include_weather=include_weather)
    return record.model_dump()


@router.get("/flights")
async def search_flights(
    origin: str = Query("Bengaluru"),
    destination: str = Query("Delhi"),
    date: Optional[str] = Query(None),
    airline: Optional[str] = Query(None),
    passengers: int = Query(1, ge=1, le=9),
):
    """Returns sample fare range and official airline booking links (no live fare API)."""
    record = await flight_adapter.fetch_route(
        origin=origin,
        destination=destination,
        date=date,
        airline=airline,
        passengers=passengers,
    )
    return record.model_dump()


@router.get("/hotels")
async def search_hotels(
    area: Optional[str] = Query(None),
    budget_max: Optional[int] = Query(None),
    star: Optional[str] = Query(None),
):
    """Returns curated Bengaluru hotel references and official booking links."""
    record = await hotel_adapter.search(area=area, budget_max=budget_max, star=star)
    return record.model_dump()


@router.get("/restaurants")
async def search_restaurants(
    area: Optional[str] = Query(None),
    cuisine: Optional[str] = Query(None),
    vegetarian: Optional[bool] = Query(None),
):
    """Returns curated Bengaluru restaurant references and Zomato/Dineout links."""
    record = await restaurant_adapter.search(area=area, cuisine=cuisine, vegetarian=vegetarian)
    return record.model_dump()


@router.get("/movies")
async def search_movies(
    area: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    screen_type: Optional[str] = Query(None),
):
    """Returns verified Bengaluru cinema locations and BookMyShow links."""
    record = await movie_adapter.search(area=area, language=language, screen_type=screen_type)
    return record.model_dump()


@router.post("/cache/clear")
async def clear_live_data_cache():
    """Clears the in-process live data TTL cache."""
    live_data_cache.clear()
    return {"status": "cleared"}
