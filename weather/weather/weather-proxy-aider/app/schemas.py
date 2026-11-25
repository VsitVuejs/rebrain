"""Pydantic-модели ответов сервиса."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Ответ health check."""

    status: str


class CurrentWeather(BaseModel):
    """Нормализованные данные текущей погоды."""

    latitude: float
    longitude: float
    temperature: float
    wind_speed: float
    source: str


class DailyForecastItem(BaseModel):
    """Прогноз на один день."""

    date: str
    temperature_max: float
    temperature_min: float
    wind_speed_max: float


class ForecastResponse(BaseModel):
    """Нормализованный прогноз на несколько дней."""

    latitude: float
    longitude: float
    days: list[DailyForecastItem]
    source: str
