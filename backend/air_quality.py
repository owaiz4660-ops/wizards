"""
air_quality.py
--------------
Fetch current air quality (pm25, pm10) from Open-Meteo for a given latitude/longitude.

Open-Meteo air quality endpoint (public, no API key required):
    https://air-quality-api.open-meteo.com/v1/air-quality
    params: latitude, longitude, current=pm2_5,pm10

Design notes:
- Uses only the Python standard library (urllib.request).
- pm25 and pm10 are handled independently: a missing pm25 does NOT break pm10,
  and vice versa. Missing values are None; real zeros are preserved.
- Open-Meteo returns US AQI-like categories. This module NEVER relabels any
  AQI variant as "CPCB India AQI". It reports raw concentrations only, with an
  explicit label documenting the source convention (Open-Meteo / US-style
  concentration bands), so callers cannot misinterpret it as an official Indian
  CPCB index.
- Returns clear status/error on failure rather than inventing values.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

MISSING: Any = object()

OPEN_METEO_AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

UNITS = {"pm25": "µg/m³", "pm10": "µg/m³"}

DEFAULT_TIMEOUT_SECONDS = 10


def _fetch_json(url: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Dict[str, Any]:
    """GET a JSON endpoint and return the parsed dict, or raise on failure."""
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
    return json.loads(body.decode("utf-8"))


def fetch_air_quality(
    latitude: float,
    longitude: float,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Fetch current air quality for lat/lon from Open-Meteo.

    Returns a dict:
        {
            "ok": bool,
            "status": "ok" | "partial" | "error",
            "data": {
                "pm25": float | None,   # µg/m³, None if missing (real 0 preserved)
                "pm10": float | None,   # µg/m³, None if missing (real 0 preserved)
            },
            "units": {...},
            "provider_updated_at": str | None,
            "aqi_label": str,            # explicit source convention, NEVER CPCB
            "error": str | None,
        }

    Handles missing/partial data independently. Never relabels AQI as CPCB.
    """
    result: Dict[str, Any] = {
        "ok": False,
        "status": "error",
        "data": {"pm25": None, "pm10": None},
        "units": dict(UNITS),
        "provider_updated_at": None,
        "aqi_label": (
            "Open-Meteo air-quality concentrations (raw µg/m³). "
            "No AQI index computed here; never labeled as CPCB India AQI."
        ),
        "error": None,
    }

    params = (
        f"?latitude={latitude}"
        f"&longitude={longitude}"
        f"&current=pm2_5,pm10"
    )
    url = OPEN_METEO_AQ_URL + params

    try:
        payload = _fetch_json(url, timeout=timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
        result["error"] = f"air quality provider request failed: {exc}"
        result["status"] = "error"
        return result
    except (ValueError, json.JSONDecodeError) as exc:
        result["error"] = f"air quality provider returned invalid JSON: {exc}"
        result["status"] = "error"
        return result
    except Exception as exc:  # pragma: no cover - defensive
        result["error"] = f"air quality provider unexpected error: {exc}"
        result["status"] = "error"
        return result

    current = payload.get("current", {}) if isinstance(payload, dict) else {}
    if not isinstance(current, dict):
        result["error"] = "air quality provider missing 'current' block"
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

    pm25 = _num("pm2_5")
    pm10 = _num("pm10")

    updated = current.get("time")
    provider_updated_at = str(updated) if updated is not None else None

    data = {"pm25": pm25, "pm10": pm10}

    present = sum(1 for v in data.values() if v is not None)
    if present == 2:
        result["status"] = "ok"
        result["ok"] = True
    elif present >= 1:
        result["status"] = "partial"
        result["ok"] = True
    else:
        result["status"] = "error"
        result["error"] = "air quality provider returned no usable fields"
        result["ok"] = False

    result["data"] = data
    result["provider_updated_at"] = provider_updated_at
    return result
