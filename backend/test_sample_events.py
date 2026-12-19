"""
test_sample_events.py
---------------------
Quick local test snippet for the WinterShield AI Lambda backend.

Run from the backend/ directory:
    python test_sample_events.py

Covers four scenarios:
1. Valid coords (Bengaluru) -> expect 200 with weather + air_quality + risk.
2. Invalid coords (latitude out of range) -> expect 400.
3. Missing coords -> expect 400.
4. Upstream timeout/failure -> simulated by monkeypatching providers to raise;
   expect 200 with partial/error availability (other provider still runs).

This stubs out urllib so no real network is required.
"""

from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace
from typing import Any, Dict

# Ensure sibling modules (weather_api, air_quality, risk_engine, lambda_function)
# are importable regardless of the current working directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lambda_function  # noqa: E402


# ---------------------------------------------------------------------------
# Fake network responses
# ---------------------------------------------------------------------------


class _FakeResponse:
    def __init__(self, payload: Dict[str, Any], status: int = 200):
        self._payload = payload
        self.status = status

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _make_weather_payload(temp=28.0, wind=12.0, vis=5000.0, time="2026-01-01T10:00:00"):
    return {
        "current": {
            "time": time,
            "temperature_2m": temp,
            "wind_speed_10m": wind,
            "visibility": vis,
        }
    }


def _make_aq_payload(pm25=30.0, pm10=45.0, time="2026-01-01T10:00:00"):
    return {"current": {"time": time, "pm2_5": pm25, "pm10": pm10}}


class _FakeUrllib:
    """Stand-in for urllib.request that returns canned responses."""

    def __init__(self, weather_payload=None, aq_payload=None, raise_on=None):
        self.weather_payload = weather_payload
        self.aq_payload = aq_payload
        self.raise_on = raise_on or set()

    def Request(self, url, headers=None):
        return url

    def urlopen(self, req, timeout=None):
        if "air-quality" in req:
            if "air_quality" in self.raise_on:
                raise OSError("simulated air quality timeout")
            return _FakeResponse(self.aq_payload or _make_aq_payload())
        # weather endpoint
        if "weather" in self.raise_on:
            raise OSError("simulated weather timeout")
        return _FakeResponse(self.weather_payload or _make_weather_payload())


def _install_fake_urllib(fake):
    import weather_api  # noqa: E402
    import air_quality  # noqa: E402

    lambda_function.urllib = fake
    weather_api.urllib = fake
    air_quality.urllib = fake


def _event(lat=12.97, lon=77.59, location="Bengaluru"):
    params = {}
    if lat is not None:
        params["latitude"] = str(lat)
    if lon is not None:
        params["longitude"] = str(lon)
    if location is not None:
        params["location"] = location
    return {
        "httpMethod": "GET",
        "queryStringParameters": params,
    }


def run_scenario(name, setup, expected_status, checks):
    print(f"\n=== {name} ===")
    setup()
    event = _event()
    try:
        result = lambda_function.lambda_handler(event, None)
    except Exception as exc:  # pragma: no cover
        print(f"  FAILED with exception: {exc!r}")
        return False

    status = result.get("statusCode")
    body = json.loads(result.get("body", "{}"))
    ok = status == expected_status
    print(f"  statusCode={status} (expected {expected_status}) -> {'OK' if ok else 'MISMATCH'}")

    for label, fn in checks:
        try:
            passed = fn(body, result)
        except Exception as exc:  # pragma: no cover
            passed = False
            print(f"    {label}: ERROR {exc!r}")
        print(f"    {label}: {'PASS' if passed else 'FAIL'}")
        ok = ok and passed

    print(f"  body snippet: {json.dumps(body)[:300]}")
    return ok


def main():
    all_ok = True

    # 1. Valid coords (Bengaluru)
    def setup_valid():
        _install_fake_urllib(
            _FakeUrllib(
                weather_payload=_make_weather_payload(temp=28.0, wind=12.0, vis=5000.0),
                aq_payload=_make_aq_payload(pm25=30.0, pm10=45.0),
            )
        )

    all_ok &= run_scenario(
        "1. valid coords (Bengaluru)",
        setup_valid,
        200,
        [
            ("location == Bengaluru", lambda b, r: b.get("location") == "Bengaluru"),
            ("lat/lon echoed", lambda b, r: b.get("latitude") == 12.97 and b.get("longitude") == 77.59),
            ("weather ok", lambda b, r: b["weather"]["availability"] == "ok"),
            ("temperature present", lambda b, r: b["weather"]["temperature"] == 28.0),
            ("aqi label not CPCB", lambda b, r: "CPCB" not in b["air_quality"]["aqi_label"]),
            ("risk level valid", lambda b, r: b["risk"]["level"] in ("low", "moderate", "high", "critical")),
            ("disclaimer present", lambda b, r: "not a medical device" in b["disclaimer"].lower()),
        ],
    )

    # 2. Invalid coords (latitude out of range) -> 400
    all_ok &= run_scenario(
        "2. invalid coords (lat=200)",
        lambda: _install_fake_urllib(_FakeUrllib()),
        400,
        [
            ("error message present", lambda b, r: "error" in b),
        ],
    )
    event = _event(lat=200)
    result = lambda_function.lambda_handler(event, None)
    print("  statusCode=", result.get("statusCode"), "(expected 400)")
    all_ok &= result.get("statusCode") == 400

    # 3. Missing coords -> 400
    event = _event(lat=None, lon=None)
    result = lambda_function.lambda_handler(event, None)
    print("\n=== 3. missing coords ===")
    print("  statusCode=", result.get("statusCode"), "(expected 400)")
    all_ok &= result.get("statusCode") == 400

    # 4. Upstream timeout/failure -> partial/error, other provider still runs
    def setup_weather_down():
        _install_fake_urllib(
            _FakeUrllib(
                weather_payload=None,
                aq_payload=_make_aq_payload(pm25=10.0, pm10=20.0),
                raise_on={"weather"},
            )
        )

    all_ok &= run_scenario(
        "4. weather provider timeout (air quality still runs)",
        setup_weather_down,
        200,
        [
            ("weather availability error", lambda b, r: b["weather"]["availability"] == "error"),
            ("weather error message", lambda b, r: b["weather"]["error"] is not None),
            ("air quality ok", lambda b, r: b["air_quality"]["availability"] == "ok"),
            ("risk still computed", lambda b, r: b["risk"]["level"] in ("low", "moderate", "high", "critical")),
        ],
    )

    print("\n" + ("ALL SCENARIOS PASSED" if all_ok else "SOME SCENARIOS FAILED"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
