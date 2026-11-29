import asyncio
import time
import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.live_data.base import (
    BaseSourceAdapter,
    DataRecord,
    _TTLCache,
    live_data_cache,
    LIVE_VERIFIED,
    STATIC_VERIFIED,
    SAMPLE_REFERENCE,
    UNAVAILABLE,
)
from backend.app.services.live_data.weather_adapter import WeatherAdapter
from backend.app.services.live_data.flight_adapter import FlightAdapter
from backend.app.services.live_data.hotel_adapter import HotelAdapter
from backend.app.services.live_data.restaurant_adapter import RestaurantAdapter
from backend.app.services.live_data.movie_adapter import MovieAdapter
from backend.app.services.live_data.airport_adapter import AirportAdapter
from backend.app.services.live_data.live_data_service import live_data_service
from backend.app.services.ai_provider import ai_provider_service


@pytest.fixture(autouse=True)
def clear_cache():
    live_data_cache.clear()
    yield
    live_data_cache.clear()


@pytest.mark.asyncio
async def test_weather_source_available_mocked():
    """1. Source available: Open-Meteo returns LIVE_VERIFIED weather with provenance."""
    adapter = WeatherAdapter()
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "current": {
            "time": "2026-11-28T22:30",
            "temperature_2m": 23.5,
            "apparent_temperature": 24.0,
            "relative_humidity_2m": 68,
            "rain": 0.0,
            "weather_code": 2,
            "wind_speed_10m": 11.2,
        },
        "daily": {
            "time": ["2026-11-28", "2026-11-29"],
            "temperature_2m_max": [27.0, 28.0],
            "temperature_2m_min": [17.5, 18.0],
            "precipitation_sum": [0.0, 1.2],
            "weather_code": [2, 61],
        },
    }
    adapter._client.get = AsyncMock(return_value=mock_resp)

    rec = await adapter.fetch_bengaluru(location="city")
    assert rec.is_live is True
    assert rec.verification_status == LIVE_VERIFIED
    assert rec.source_name == "Open-Meteo"
    assert rec.source_url == "https://open-meteo.com/"
    assert rec.data["current"]["temperature_c"] == 23.5
    assert rec.data["current"]["condition"] == "partly cloudy"
    assert rec.cache_hit is False

    # Second call should hit cache
    rec2 = await adapter.fetch_bengaluru(location="city")
    assert rec2.cache_hit is True
    assert adapter._client.get.await_count == 1
    await adapter.close()


@pytest.mark.asyncio
async def test_source_unavailable_network_error():
    """2. Source unavailable: network failure returns UNAVAILABLE with fallback message."""
    adapter = WeatherAdapter()
    adapter._client.get = AsyncMock(side_effect=httpx.ConnectError("DNS failed"))

    rec = await adapter.fetch_bengaluru(location="city")
    assert rec.is_live is False
    assert rec.verification_status == UNAVAILABLE
    assert rec.fallback_message is not None
    assert "unavailable" in rec.fallback_message.lower()
    await adapter.close()


@pytest.mark.asyncio
async def test_source_timeout_and_retry():
    """3. Timeout handling: retries once then degrades gracefully to UNAVAILABLE."""
    adapter = WeatherAdapter()
    adapter._client.get = AsyncMock(side_effect=asyncio.TimeoutError())

    rec = await adapter.fetch_bengaluru(location="airport")
    assert rec.is_live is False
    assert rec.verification_status == UNAVAILABLE
    assert adapter._client.get.await_count == 2  # initial + 1 retry
    await adapter.close()


@pytest.mark.asyncio
async def test_invalid_source_response_malformed_json_and_http_500():
    """4. Invalid source response: HTTP 500 or malformed JSON degrades safely."""
    adapter = WeatherAdapter()
    req = httpx.Request("GET", "https://api.open-meteo.com/v1/forecast")
    resp_500 = httpx.Response(500, request=req)
    adapter._client.get = AsyncMock(side_effect=httpx.HTTPStatusError("Server Error", request=req, response=resp_500))

    rec = await adapter.fetch_bengaluru(location="city")
    assert rec.is_live is False
    assert rec.verification_status == UNAVAILABLE
    assert adapter._client.get.await_count == 1  # HTTP error does not retry

    live_data_cache.clear()
    bad_json_resp = MagicMock()
    bad_json_resp.raise_for_status = MagicMock()
    bad_json_resp.json.side_effect = ValueError("Invalid JSON")
    adapter._client.get = AsyncMock(return_value=bad_json_resp)

    rec2 = await adapter.fetch_bengaluru(location="city")
    assert rec2.is_live is False
    assert rec2.verification_status == UNAVAILABLE
    await adapter.close()


def test_expired_cache_eviction():
    """5. Expired cache: TTL expiry evicts stale entry and forces fresh retrieval."""
    cache = _TTLCache()
    cache.set("k1", "v1", ttl_seconds=1)
    assert cache.get("k1") == "v1"
    # Simulate time passing beyond TTL
    expires_at, val = cache._store["k1"]
    cache._store["k1"] = (time.monotonic() - 0.1, val)
    assert cache.get("k1") is None


@pytest.mark.asyncio
async def test_no_live_fare_availability():
    """6. Flights: never fabricates live fares; returns SAMPLE_REFERENCE + official links."""
    adapter = FlightAdapter()
    rec = await adapter.fetch_route(origin="Bengaluru", destination="Delhi", airline="IndiGo", passengers=2)
    assert rec.is_live is False
    assert rec.verification_status == SAMPLE_REFERENCE
    assert rec.data["live_data_available"] is False
    assert "₹3,500" in rec.data["sample_fare_range"]
    assert any("goindigo.in" in l["url"] for l in rec.booking_links)

    # Live status without key returns UNAVAILABLE honestly
    status_rec = await adapter.fetch_live_status("6E204")
    assert status_rec.is_live is False
    assert status_rec.verification_status == UNAVAILABLE
    await adapter.close()


@pytest.mark.asyncio
async def test_no_hotel_availability():
    """7. Hotels: returns SAMPLE_REFERENCE with official booking links, never confirms rooms."""
    adapter = HotelAdapter()
    rec = await adapter.search(area="Koramangala", budget_max=3000)
    assert rec.is_live is False
    assert rec.verification_status == SAMPLE_REFERENCE
    assert rec.data["live_availability"] is False
    assert len(rec.data["matches"]) >= 1
    assert any("booking.com" in l["url"] or "zostel.com" in l["url"] for l in rec.booking_links)
    await adapter.close()


@pytest.mark.asyncio
async def test_no_movie_showtime_availability():
    """8. Movies: returns STATIC_VERIFIED theatres + BookMyShow links, live_showtimes=False."""
    adapter = MovieAdapter()
    rec = await adapter.search(area="Koramangala", language="Kannada")
    assert rec.is_live is False
    assert rec.verification_status == STATIC_VERIFIED
    assert rec.data["live_showtimes"] is False
    assert any("PVR Forum Mall" in t["name"] for t in rec.data["theatres"])
    assert any("bookmyshow.com" in l["url"] for l in rec.booking_links)
    await adapter.close()


@pytest.mark.asyncio
async def test_restaurant_adapter_filtering():
    """9. Restaurants: vegetarian + area filtering returns SAMPLE_REFERENCE + Zomato links."""
    adapter = RestaurantAdapter()
    rec = await adapter.search(vegetarian=True)
    assert rec.is_live is False
    assert rec.verification_status == SAMPLE_REFERENCE
    assert all(r["is_veg"] for r in rec.data["matches"])
    assert any("zomato.com" in l["url"] for l in rec.booking_links)
    await adapter.close()


@pytest.mark.asyncio
async def test_airport_adapter_verified_static():
    """10. Airport: returns STATIC_VERIFIED BLR terminal info and BMTC routes."""
    adapter = AirportAdapter()
    rec = await adapter.get_info(include_weather=False)
    assert rec.is_live is False
    assert rec.verification_status == STATIC_VERIFIED
    assert rec.data["iata"] == "BLR"
    assert "Air India" in rec.data["terminals"]["T2"]
    assert any(r["route"] == "KIA-9" for r in rec.data["bmtc_vayu_vajra"])
    await adapter.close()


@pytest.mark.asyncio
async def test_ai_provider_voice_integration_with_live_weather_and_flights():
    """11. Voice & RAG integration: Ava uses live weather when available and honest flight links."""
    mock_weather = DataRecord(
        source_name="Open-Meteo",
        source_url="https://open-meteo.com/",
        data_category="weather",
        is_live=True,
        verification_status=LIVE_VERIFIED,
        data={
            "location": "Bengaluru city centre",
            "current": {"temperature_c": 24.2, "condition": "clear sky", "humidity_pct": 60, "wind_kph": 9.0},
        },
    )
    with patch("backend.app.services.live_data.weather_adapter.weather_adapter.fetch_bengaluru", new=AsyncMock(return_value=mock_weather)), \
         patch.object(ai_provider_service.ollama, "generate_response", new=AsyncMock(return_value=None)):
        resp = await ai_provider_service.generate_response("What is the weather in Bengaluru today?", [])
        assert "24.2" in resp.reply
        assert "Open-Meteo" in resp.reply
        assert resp.rag_grounded is True
        assert "https://open-meteo.com/" in resp.rag_sources

    with patch.object(ai_provider_service.ollama, "generate_response", new=AsyncMock(return_value=None)):
        resp_flight = await ai_provider_service.generate_response(
            "Find a flight to Delhi tomorrow",
            [],
            state_slots={"current_intent": "FLIGHT_SEARCH", "departure_city": "Bengaluru", "destination_city": "Delhi"},
        )
        assert "Delhi" in resp_flight.reply
        assert "official airline website" in resp_flight.reply.lower() or "makemytrip" in resp_flight.reply.lower()


def test_live_data_fastapi_endpoints():
    """12. FastAPI endpoints: /api/live-data/sources, /flights, /hotels, /restaurants, /movies, /airport."""
    client = TestClient(app)

    r_sources = client.get("/api/live-data/sources")
    assert r_sources.status_code == 200
    body = r_sources.json()
    assert body["paid_apis_used"] is False
    assert "weather" in body["sources"]
    assert "flight" in body["sources"]

    r_airport = client.get("/api/live-data/airport")
    assert r_airport.status_code == 200
    assert r_airport.json()["verification_status"] == STATIC_VERIFIED

    r_flights = client.get("/api/live-data/flights?destination=Delhi&airline=IndiGo")
    assert r_flights.status_code == 200
    assert r_flights.json()["verification_status"] == SAMPLE_REFERENCE
    assert r_flights.json()["is_live"] is False

    r_hotels = client.get("/api/live-data/hotels?area=Koramangala")
    assert r_hotels.status_code == 200
    assert r_hotels.json()["verification_status"] == SAMPLE_REFERENCE

    r_rest = client.get("/api/live-data/restaurants?vegetarian=true")
    assert r_rest.status_code == 200
    assert r_rest.json()["verification_status"] == SAMPLE_REFERENCE

    r_movies = client.get("/api/live-data/movies?area=Koramangala")
    assert r_movies.status_code == 200
    assert r_movies.json()["verification_status"] == STATIC_VERIFIED
    assert r_movies.json()["data"]["live_showtimes"] is False

    r_clear = client.post("/api/live-data/cache/clear")
    assert r_clear.status_code == 200
    assert r_clear.json()["status"] == "cleared"
