"""
lambda_function.py
------------------
AWS Lambda handler for the WinterShield AI backend API.

Endpoint contract:
    GET /api/conditions?latitude=12.97&longitude=77.59&location=Bengaluru

Response JSON (top-level):
    {
        "location": str | None,
        "latitude": float,
        "longitude": float,
        "weather": {
            "temperature": float | None,   # °C
            "wind_speed": float | None,    # km/h
            "visibility": float | None,    # m
            "units": {...},
            "provider_updated_at": str | None,
            "availability": "ok" | "partial" | "error",
            "error": str | None,
        },
        "air_quality": {
            "pm25": float | None,          # µg/m³
            "pm10": float | None,          # µg/m³
            "units": {...},
            "provider_updated_at": str | None,
            "availability": "ok" | "partial" | "error",
            "aqi_label": str,
            "error": str | None,
        },
        "risk": {
            "level": "low" | "moderate" | "high" | "critical",
            "reasons": [str, ...],
            "indicators": {...},
            "missing": [str, ...],
        },
        "units": {...},
        "timestamps": {"requested_at": str, "provider_updated_at": str | None},
        "availability": {"weather": str, "air_quality": str},
        "disclaimer": str,
    }

Behavior:
- Parses and validates query params. Returns 400 when latitude/longitude are
  missing or invalid (latitude: -90..90, longitude: -180..180).
- Calls weather_api, air_quality, and risk_engine.
- Supports partial-data responses: if one provider times out or errors, the
  other still runs and the response includes availability/error details.
- Returns JSON with CORS headers.
- Contains zero secrets (no API keys, tokens, or credentials).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from air_quality import fetch_air_quality
from risk_engine import assess_risk
from weather_api import fetch_weather

# ---------------------------------------------------------------------------
# CORS / response headers
# ---------------------------------------------------------------------------
CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Content-Type": "application/json",
}

INFORMATIONAL_DISCLAIMER = (
    "WinterShield AI provides general environmental information only. "
    "It is not a medical device, not a substitute for professional health "
    "advice, and not intended for diagnosis, treatment, or emergency "
    "decision-making. Users with health concerns should consult qualified "
    "professionals."
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(body, default=str),
    }


def _error_response(status_code: int, message: str) -> Dict[str, Any]:
    return _response(status_code, {"error": message, "disclaimer": INFORMATIONAL_DISCLAIMER})


def _extract_query_params(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Pull query string parameters from API Gateway v1/v2 or a direct test event.
    Supports event["queryStringParameters"] and a top-level flattened shape.
    """
    params: Dict[str, Any] = {}
    raw = event.get("queryStringParameters") or {}
    if isinstance(raw, dict):
        params.update(raw)
    # Allow flattened invocation for local testing: event["latitude"] etc.
    for key in ("latitude", "longitude", "location"):
        if key not in params and key in event:
            params[key] = event[key]
    return params


def _parse_coords(
    params: Dict[str, Any],
) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    """
    Validate latitude/longitude. Returns (lat, lon, error_message).
    error_message is None when valid.
    """
    lat_raw = params.get("latitude")
    lon_raw = params.get("longitude")

    if lat_raw is None or lon_raw is None:
        return None, None, "latitude and longitude are required"

    try:
        lat = float(lat_raw)
        lon = float(lon_raw)
    except (TypeError, ValueError):
        return None, None, "latitude and longitude must be numeric"

    if not (-90.0 <= lat <= 90.0):
        return None, None, "latitude must be between -90 and 90"
    if not (-180.0 <= lon <= 180.0):
        return None, None, "longitude must be between -180 and 180"

    return lat, lon, None


def _build_provider_block(
    result: Dict[str, Any],
    data_key_map: Dict[str, str],
) -> Dict[str, Any]:
    """
    Convert a provider result dict into the API contract block with
    availability/error fields. data_key_map maps contract field -> provider
    data field (e.g. {"temperature": "temperature"}).
    """
    data = result.get("data", {}) or {}
    block: Dict[str, Any] = {
        "units": result.get("units", {}),
        "provider_updated_at": result.get("provider_updated_at"),
        "availability": result.get("status", "error"),
        "error": result.get("error"),
    }
    for contract_field, provider_field in data_key_map.items():
        block[contract_field] = data.get(provider_field)
    return block


# ---------------------------------------------------------------------------
# Handler
# ---------------------------------------------------------------------------


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    AWS Lambda entry point.

    Handles GET /api/conditions. Returns 400 on invalid/missing coordinates,
    200 with data (possibly partial) on success, and CORS headers throughout.
    """
    requested_at = _iso_now()

    # Preflight support for browser CORS.
    if event.get("httpMethod") == "OPTIONS":
        return _response(200, {"message": "CORS preflight"})

    params = _extract_query_params(event)
    location = params.get("location")

    lat, lon, coord_error = _parse_coords(params)
    if coord_error:
        return _error_response(400, coord_error)

    # --- Weather ---
    weather_result = fetch_weather(lat, lon)
    weather_block = _build_provider_block(
        weather_result,
        {"temperature": "temperature", "wind_speed": "wind_speed", "visibility": "visibility"},
    )

    # --- Air quality ---
    aq_result = fetch_air_quality(lat, lon)
    aq_block = _build_provider_block(
        aq_result,
        {"pm25": "pm25", "pm10": "pm10"},
    )
    aq_block["aqi_label"] = aq_result.get("aqi_label", "")

    # --- Risk engine ---
    risk = assess_risk(
        temperature=weather_block.get("temperature"),
        wind_speed=weather_block.get("wind_speed"),
        visibility=weather_block.get("visibility"),
        pm25=aq_block.get("pm25"),
        pm10=aq_block.get("pm10"),
    )

    provider_updated_at = (
        weather_result.get("provider_updated_at")
        or aq_result.get("provider_updated_at")
    )

    body: Dict[str, Any] = {
        "location": location,
        "latitude": lat,
        "longitude": lon,
        "weather": weather_block,
        "air_quality": aq_block,
        "risk": risk,
        "units": {
            "temperature": "°C",
            "wind_speed": "km/h",
            "visibility": "m",
            "pm25": "µg/m³",
            "pm10": "µg/m³",
        },
        "timestamps": {
            "requested_at": requested_at,
            "provider_updated_at": provider_updated_at,
        },
        "availability": {
            "weather": weather_block.get("availability", "error"),
            "air_quality": aq_block.get("availability", "error"),
        },
        "disclaimer": INFORMATIONAL_DISCLAIMER,
    }

    return _response(200, body)
