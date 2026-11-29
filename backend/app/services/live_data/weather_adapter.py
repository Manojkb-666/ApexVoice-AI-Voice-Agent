"""
Weather Adapter — Open-Meteo (genuinely free, no key, open licence)
====================================================================
API: https://open-meteo.com/
Licence: CC BY 4.0 for non-commercial use; free for non-commercial projects.
Rate limits: Liberal; we cache 15 minutes to be polite.
"""

from __future__ import annotations

from .base import BaseSourceAdapter, DataRecord, LIVE_VERIFIED

# BLR Airport coordinates (Devanahalli)
BLR_LAT = 13.1979
BLR_LON = 77.7063

# City-centre coordinates (for general Bengaluru weather)
BLR_CITY_LAT = 12.9716
BLR_CITY_LON = 77.5946

WMO_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "depositing rime fog",
    51: "light drizzle", 53: "moderate drizzle", 55: "dense drizzle",
    61: "slight rain", 63: "moderate rain", 65: "heavy rain",
    71: "slight snow", 73: "moderate snow", 75: "heavy snow",
    77: "snow grains",
    80: "slight showers", 81: "moderate showers", 82: "violent showers",
    95: "thunderstorm", 96: "thunderstorm with slight hail",
    99: "thunderstorm with heavy hail",
}


class WeatherAdapter(BaseSourceAdapter):
    category    = "weather"
    source_name = "Open-Meteo"
    source_url  = "https://open-meteo.com/"

    async def fetch_bengaluru(self, location: str = "city") -> DataRecord:
        lat = BLR_CITY_LAT if location == "city" else BLR_LAT
        lon = BLR_CITY_LON if location == "city" else BLR_LON
        label = "Bengaluru city centre" if location == "city" else "Kempegowda International Airport"
        cache_key = self._make_key("bengaluru", location)
        return await self.fetch(cache_key, lat=lat, lon=lon, label=label)

    async def _fetch(self, lat: float, lon: float, label: str = "Bengaluru") -> DataRecord:
        resp = await self._client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude":  lat,
                "longitude": lon,
                "current":   "temperature_2m,relative_humidity_2m,apparent_temperature,rain,weather_code,wind_speed_10m",
                "daily":     "temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code",
                "timezone":  "Asia/Kolkata",
                "forecast_days": 3,
            },
        )
        resp.raise_for_status()
        raw = resp.json()

        cur = raw.get("current", {})
        daily = raw.get("daily", {})
        wmo = cur.get("weather_code", 0)
        condition = WMO_CODES.get(wmo, "unknown")

        data = {
            "location": label,
            "current": {
                "temperature_c":    cur.get("temperature_2m"),
                "feels_like_c":     cur.get("apparent_temperature"),
                "humidity_pct":     cur.get("relative_humidity_2m"),
                "rain_mm":          cur.get("rain"),
                "wind_kph":         cur.get("wind_speed_10m"),
                "condition":        condition,
                "condition_code":   wmo,
            },
            "forecast_3day": [
                {
                    "date":    (daily.get("time") or [])[i] if i < len(daily.get("time", [])) else None,
                    "max_c":   (daily.get("temperature_2m_max") or [])[i] if i < len(daily.get("temperature_2m_max", [])) else None,
                    "min_c":   (daily.get("temperature_2m_min") or [])[i] if i < len(daily.get("temperature_2m_min", [])) else None,
                    "rain_mm": (daily.get("precipitation_sum") or [])[i] if i < len(daily.get("precipitation_sum", [])) else None,
                    "condition": WMO_CODES.get((daily.get("weather_code") or [])[i] if i < len(daily.get("weather_code", [])) else 0, "unknown"),
                }
                for i in range(min(3, len(daily.get("time", []))))
            ],
        }

        return DataRecord(
            source_name=self.source_name,
            source_url=self.source_url,
            data_category=self.category,
            is_live=True,
            verification_status=LIVE_VERIFIED,
            last_verified_at=cur.get("time"),
            data=data,
            booking_links=[],
        )


weather_adapter = WeatherAdapter()
