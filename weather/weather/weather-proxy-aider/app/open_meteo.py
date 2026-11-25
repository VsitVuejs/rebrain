"""Клиент Open-Meteo API: запросы через httpx.AsyncClient и нормализация ответа."""

import httpx

from .config import OPEN_METEO_BASE_URL
from .schemas import CurrentWeather, DailyForecastItem, ForecastResponse

SOURCE = "open-meteo"


class ExternalAPIError(Exception):
    """Внешний API недоступен или ответил таймаутом."""


class UnexpectedResponseError(Exception):
    """Внешний API вернул неожиданный формат ответа."""


async def fetch_current_weather(
    client: httpx.AsyncClient,
    latitude: float,
    longitude: float,
) -> CurrentWeather:
    """Запрашивает текущую погоду в Open-Meteo и возвращает нормализованный ответ."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,wind_speed_10m",
    }
    data = await _request(client, params)

    current = data.get("current")
    if not isinstance(current, dict):
        raise UnexpectedResponseError("В ответе отсутствует блок 'current'")

    try:
        return CurrentWeather(
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            temperature=float(current["temperature_2m"]),
            wind_speed=float(current["wind_speed_10m"]),
            source=SOURCE,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise UnexpectedResponseError(f"Неожиданный формат ответа: {exc}") from exc


async def fetch_forecast(
    client: httpx.AsyncClient,
    latitude: float,
    longitude: float,
    days: int,
) -> ForecastResponse:
    """Запрашивает прогноз в Open-Meteo и возвращает нормализованный ответ."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "temperature_2m_max,temperature_2m_min,wind_speed_10m_max",
        "forecast_days": days,
    }
    data = await _request(client, params)

    daily = data.get("daily")
    if not isinstance(daily, dict):
        raise UnexpectedResponseError("В ответе отсутствует блок 'daily'")

    try:
        items = [
            DailyForecastItem(
                date=str(daily["time"][index]),
                temperature_max=float(daily["temperature_2m_max"][index]),
                temperature_min=float(daily["temperature_2m_min"][index]),
                wind_speed_max=float(daily["wind_speed_10m_max"][index]),
            )
            for index in range(len(daily["time"]))
        ]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise UnexpectedResponseError(f"Неожиданный формат ответа: {exc}") from exc

    return ForecastResponse(
        latitude=float(data["latitude"]),
        longitude=float(data["longitude"]),
        days=items,
        source=SOURCE,
    )


async def _request(client: httpx.AsyncClient, params: dict) -> dict:
    """Выполняет GET-запрос к Open-Meteo и возвращает разобранный JSON."""
    try:
        response = await client.get(OPEN_METEO_BASE_URL, params=params)
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise ExternalAPIError("Внешний API не ответил за отведённое время") from exc
    except httpx.HTTPError as exc:
        raise ExternalAPIError(f"Внешний API недоступен: {exc}") from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise UnexpectedResponseError("Внешний API вернул ответ не в JSON") from exc

    if not isinstance(data, dict):
        raise UnexpectedResponseError("Внешний API вернул не объект JSON")

    return data
