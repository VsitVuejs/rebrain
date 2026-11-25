from datetime import date

from pydantic import BaseModel, Field


class WeatherResponse(BaseModel):
    """Normalized current weather."""

    latitude: float
    longitude: float
    temperature: float
    wind_speed: float
    source: str = "open-meteo"


class ForecastDay(BaseModel):
    """Normalized forecast for a single day."""

    date: date
    temperature_min: float
    temperature_max: float
    wind_speed_max: float


class ForecastResponse(BaseModel):
    """Normalized multi-day forecast."""

    latitude: float
    longitude: float
    days: list[ForecastDay] = Field(min_length=1)
    source: str = "open-meteo"
