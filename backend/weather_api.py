"""
weather_api.py
--------------
Fetch current weather from Open-Meteo for a given latitude/longitude.

Open-Meteo endpoint (public, no API key required):
    https://api.open-meteo.com/v1/forecast
    params: latitude, longitude, current=temperature_2m,wind_speed_10m,visibility

Design notes:
- Uses only the Python standard library (urllib.request) so no external
  dependencies are needed on AWS Lambda.
- Real zero values (e.g. visibility = 0 m, wind_speed = 0 km/h) are preserved
  as 0.0 and are never confused with missing data. Missing values are None.
- Units are normalized: temperature in °C, wind_speed in km/h, visibility in m.
- On failure returns a clear status/error rather than inventing values.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

# Sentinel used to distinguish "explicitly missing / not provided" from a real
# numeric zero. Missing indicators are represented as None downstream.
MISSING: Any = object()

OPEN_METEO_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

# Normalized unit labels returned to the caller.
UNITS = {
    "temperature": "°C",
    "wind_speed": "km/h",
    "visibility": "m",
}

DEFAULT_TIMEOUT_SECONDS = 10


def _fetch_json(url: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Dict[str, Any]:
    """GET a JSON endpoint and return the parsed dict, or raise on failure."""
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
    return json.loads(body.decode("utf-8"))


def fetch_weather(
    latitude: float,
    longitude: float,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Fetch current weather for lat/lon from Open-Meteo.

    Returns a dict:
        {
            "ok": bool,
            "status": "ok" | "partial" | "error",
            "data": {
                "temperature": float | None,   # °C, None if missing
                "wind_speed": float | None,    # km/h, None if missing
                "visibility": float | None,    # m, None if missing (real 0 preserved)
            },
            "units": {...},
            "provider_updated_at": str | None,  # ISO-8601 UTC or None
            "error": str | None,
        }

    Never invents values: a missing field is None, never a fabricated number.
    """
    result: Dict[str, Any] = {
        "ok": False,
        "status": "error",
        "data": {
            "temperature": None,
            "wind_speed": None,
            "visibility": None,
        },
        "units": dict(UNITS),
        "provider_updated_at": None,
        "error": None,
    }

    params = (
        f"?latitude={latitude}"
        f"&longitude={longitude}"
        f"&current=temperature_2m,wind_speed_10m,visibility"
    )
    url = OPEN_METEO_WEATHER_URL + params

    try:
        payload = _fetch_json(url, timeout=timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
        result["error"] = f"weather provider request failed: {exc}"
        result["status"] = "error"
        return result
    except (ValueError, json.JSONDecodeError) as exc:
        result["error"] = f"weather provider returned invalid JSON: {exc}"
        result["status"] = "error"
        return result
    except Exception as exc:  # pragma: no cover - defensive
        result["error"] = f"weather provider unexpected error: {exc}"
        result["status"] = "error"
        return result

    current = payload.get("current", {}) if isinstance(payload, dict) else {}
    if not isinstance(current, dict):
        result["error"] = "weather provider missing 'current' block"
        result["status"] = "error"
        return result

    def _num(key: str) -> Optional[float]:
        val = current.get(key, MISSING)
        if val is MISSING or val is None:
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    temperature = _num("temperature_2m")
    wind_speed = _num("wind_speed_10m")
    visibility = _num("visibility")

    # Open-Meteo does not always expose a current-observation timestamp in this
    # block; use the 'current' time field if present.
    updated = current.get("time")
    provider_updated_at = str(updated) if updated is not None else None

    data = {
        "temperature": temperature,
        "wind_speed": wind_speed,
        "visibility": visibility,
    }

    # Determine status: all present = ok; some present = partial; none = error.
    present = sum(1 for v in data.values() if v is not None)
    if present == 3:
        result["status"] = "ok"
        result["ok"] = True
    elif present >= 1:
        result["status"] = "partial"
        result["ok"] = True
    else:
        result["status"] = "error"
        result["error"] = "weather provider returned no usable fields"
        result["ok"] = False

    result["data"] = data
    result["provider_updated_at"] = provider_updated_at
    return result
