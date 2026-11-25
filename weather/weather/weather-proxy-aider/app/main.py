"""Точка входа сервиса weather-proxy на FastAPI."""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from .config import EXTERNAL_TIMEOUT_SECONDS
from .open_meteo import (
    ExternalAPIError,
    UnexpectedResponseError,
    fetch_current_weather,
    fetch_forecast,
)
from .schemas import CurrentWeather, ForecastResponse, HealthResponse


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Создаёт общий httpx.AsyncClient на время работы приложения."""
    application.state.http_client = httpx.AsyncClient(timeout=EXTERNAL_TIMEOUT_SECONDS)
    yield
    await application.state.http_client.aclose()


app = FastAPI(title="weather-proxy", lifespan=lifespan)


@app.exception_handler(ExternalAPIError)
async def handle_external_api_error(
    request: Request,
    exc: ExternalAPIError,
) -> JSONResponse:
    """Внешний API недоступен или ответил таймаутом — отдаём 502."""
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(UnexpectedResponseError)
async def handle_unexpected_response_error(
    request: Request,
    exc: UnexpectedResponseError,
) -> JSONResponse:
    """Неожиданный формат ответа внешнего API — отдаём 502."""
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Health check сервиса."""
    return HealthResponse(status="ok")


@app.get("/weather", response_model=CurrentWeather)
async def weather(
    latitude: float = Query(..., ge=-90, le=90, description="Широта"),
    longitude: float = Query(..., ge=-180, le=180, description="Долгота"),
) -> CurrentWeather:
    """Текущая погода: проксирует запрос в Open-Meteo и нормализует ответ."""
    return await fetch_current_weather(app.state.http_client, latitude, longitude)


@app.get("/forecast", response_model=ForecastResponse)
async def forecast(
    latitude: float = Query(..., ge=-90, le=90, description="Широта"),
    longitude: float = Query(..., ge=-180, le=180, description="Долгота"),
    days: int = Query(3, ge=1, le=7, description="Число дней от 1 до 7"),
) -> ForecastResponse:
    """Прогноз на указанное число дней."""
    return await fetch_forecast(app.state.http_client, latitude, longitude, days)
