from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

from weather_proxy.config import get_settings
from weather_proxy.open_meteo import OpenMeteoClient, UpstreamServiceError
from weather_proxy.schemas import ForecastResponse, WeatherResponse


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=settings.open_meteo_base_url, timeout=settings.upstream_timeout_seconds
    ) as client:
        app.state.settings = settings
        app.state.client = OpenMeteoClient(client, settings)
        yield


app = FastAPI(title="Weather Proxy", version="0.1.0", lifespan=lifespan)


@app.exception_handler(UpstreamServiceError)
async def upstream_error_handler(
    request: object, exc: UpstreamServiceError
) -> JSONResponse:
    return JSONResponse(
        status_code=502,
        content={"detail": str(exc)},
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/weather")
async def weather(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
) -> WeatherResponse:
    client: OpenMeteoClient = app.state.client
    data = await client.current(latitude, longitude)
    return WeatherResponse(**data)


@app.get("/forecast")
async def forecast(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    days: int = Query(1, ge=1, le=7),
) -> ForecastResponse:
    client: OpenMeteoClient = app.state.client
    days_data = await client.forecast(latitude, longitude, days)
    return ForecastResponse(latitude=latitude, longitude=longitude, days=days_data)
