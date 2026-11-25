from typing import Any

import httpx

from weather_proxy.config import Settings


class UpstreamServiceError(Exception):
    """Raised when the upstream API is unavailable, times out or returns an unexpected format."""


class OpenMeteoClient:
    """Thin async wrapper around the Open-Meteo API."""

    def __init__(self, client: httpx.AsyncClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def current(self, latitude: float, longitude: float) -> dict[str, Any]:
        """Fetch and validate the current weather payload for the given coordinates."""
        data = await self._request(
            "/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,wind_speed_10m",
            },
        )
        try:
            current = data["current"]
            return {
                "latitude": float(data["latitude"]),
                "longitude": float(data["longitude"]),
                "temperature": float(current["temperature_2m"]),
                "wind_speed": float(current["wind_speed_10m"]),
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise UpstreamServiceError(
                "Unexpected response format from upstream API"
            ) from exc

    async def forecast(
        self, latitude: float, longitude: float, days: int
    ) -> list[dict[str, Any]]:
        """Fetch and validate a multi-day forecast payload for the given coordinates."""
        data = await self._request(
            "/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "daily": "temperature_2m_max,temperature_2m_min,wind_speed_10m_max",
                "forecast_days": days,
            },
        )
        try:
            daily = data["daily"]
            dates = daily["time"]
            t_min = daily["temperature_2m_min"]
            t_max = daily["temperature_2m_max"]
            wind_max = daily["wind_speed_10m_max"]
            if not all(
                isinstance(seq, list) for seq in (dates, t_min, t_max, wind_max)
            ):
                raise TypeError("daily fields are not lists")
            if not len(dates) == len(t_min) == len(t_max) == len(wind_max) or not dates:
                raise ValueError("daily fields have mismatched or empty lengths")
            return [
                {
                    "date": dates[i],
                    "temperature_min": float(t_min[i]),
                    "temperature_max": float(t_max[i]),
                    "wind_speed_max": float(wind_max[i]),
                }
                for i in range(len(dates))
            ]
        except (KeyError, TypeError, ValueError) as exc:
            raise UpstreamServiceError(
                "Unexpected response format from upstream API"
            ) from exc

    async def _request(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._settings.open_meteo_base_url}{path}"
        try:
            response = await self._client.get(
                url, params=params, timeout=self._settings.upstream_timeout_seconds
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise UpstreamServiceError(
                f"Upstream API returned an error: HTTP {exc.response.status_code}"
            ) from exc
        except httpx.TimeoutException as exc:
            raise UpstreamServiceError("Upstream API request timed out") from exc
        except httpx.HTTPError as exc:
            raise UpstreamServiceError(f"Upstream API is unavailable: {exc}") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise UpstreamServiceError(
                "Upstream API returned a non-JSON response"
            ) from exc
        if not isinstance(payload, dict):
            raise UpstreamServiceError("Unexpected response format from upstream API")
        return payload
