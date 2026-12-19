"""
risk_engine.py
--------------
Transparent, deterministic, rule-based caution engine for WinterShield AI.

Design contract:
- Pure rules. No ML, no database, no external calls.
- Thresholds are configurable (module-level constants) so operators can tune
  them without touching logic.
- Returns a risk level and an explicit list of reasons for EVERY triggered rule.
- Handles missing indicators safely: a missing value is treated as "unknown"
  and is never assumed to be safe. Unknown indicators do NOT trigger rules on
  their own, but they are recorded so the caller knows data is incomplete.

Levels (ordered by severity):
    low < moderate < high < critical

Risk bands (configurable):
    temperature: hot >= 35 °C, cold <= 5 °C
    wind_speed: high >= 20 km/h
    visibility: low <= 1000 m
    pm25: elevated >= 35 µg/m³  (24h-reference style, informational only)
    pm10: elevated >= 50 µg/m³  (24h-reference style, informational only)

Non-medical / informational disclaimer:
    This engine provides general environmental information only. It is not a
    medical device, not a substitute for professional health advice, and not
    intended for diagnosis, treatment, or emergency decision-making. Users with
    health concerns should consult qualified professionals.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Configurable thresholds
# ---------------------------------------------------------------------------
TEMP_HOT_C = 35.0
TEMP_COLD_C = 5.0
WIND_HIGH_KMH = 20.0
VISIBILITY_LOW_M = 1000.0
PM25_ELEVATED_UGM3 = 35.0
PM10_ELEVATED_UGM3 = 50.0

# Severity ordering for level rollup.
SEVERITY_ORDER = ["low", "moderate", "high", "critical"]


def _rollup_level(levels: List[str]) -> str:
    """Return the most severe level present; default 'low' when empty."""
    most_severe = "low"
    for lvl in levels:
        if SEVERITY_ORDER.index(lvl) > SEVERITY_ORDER.index(most_severe):
            most_severe = lvl
    return most_severe


def assess_risk(
    temperature: Optional[float] = None,
    wind_speed: Optional[float] = None,
    visibility: Optional[float] = None,
    pm25: Optional[float] = None,
    pm10: Optional[float] = None,
) -> Dict[str, object]:
    """
    Evaluate environmental risk from indicator values.

    Args:
        temperature: °C (None if missing)
        wind_speed: km/h (None if missing)
        visibility: m (None if missing; real 0 preserved)
        pm25: µg/m³ (None if missing)
        pm10: µg/m³ (None if missing)

    Returns:
        {
            "level": "low" | "moderate" | "high" | "critical",
            "reasons": [str, ...],   # explicit reason per triggered rule
            "indicators": {...},     # echo of inputs incl. missing flags
            "missing": [str, ...],   # indicator names that were None
        }

    Missing indicators are never assumed safe; they are listed under "missing"
    but do not by themselves trigger a rule.
    """
    reasons: List[str] = []
    triggered_levels: List[str] = []
    missing: List[str] = []

    indicators: Dict[str, object] = {}

    # Temperature rules.
    if temperature is None:
        missing.append("temperature")
        indicators["temperature"] = None
    else:
        indicators["temperature"] = temperature
        if temperature >= TEMP_HOT_C:
            reasons.append(
                f"High temperature {temperature:.1f}°C >= {TEMP_HOT_C:.1f}°C"
            )
            triggered_levels.append("moderate")
        elif temperature <= TEMP_COLD_C:
            reasons.append(
                f"Low temperature {temperature:.1f}°C <= {TEMP_COLD_C:.1f}°C"
            )
            triggered_levels.append("moderate")

    # Wind rule.
    if wind_speed is None:
        missing.append("wind_speed")
        indicators["wind_speed"] = None
    else:
        indicators["wind_speed"] = wind_speed
        if wind_speed >= WIND_HIGH_KMH:
            reasons.append(
                f"High wind speed {wind_speed:.1f} km/h >= {WIND_HIGH_KMH:.1f} km/h"
            )
            triggered_levels.append("moderate")

    # Visibility rule.
    if visibility is None:
        missing.append("visibility")
        indicators["visibility"] = None
    else:
        indicators["visibility"] = visibility
        if visibility <= VISIBILITY_LOW_M:
            reasons.append(
                f"Low visibility {visibility:.1f} m <= {VISIBILITY_LOW_M:.1f} m"
            )
            triggered_levels.append("high")

    # PM2.5 rule.
    if pm25 is None:
        missing.append("pm25")
        indicators["pm25"] = None
    else:
        indicators["pm25"] = pm25
        if pm25 >= PM25_ELEVATED_UGM3:
            reasons.append(
                f"Elevated PM2.5 {pm25:.1f} µg/m³ >= {PM25_ELEVATED_UGM3:.1f} µg/m³"
            )
            triggered_levels.append("moderate")

    # PM10 rule.
    if pm10 is None:
        missing.append("pm10")
        indicators["pm10"] = None
    else:
        indicators["pm10"] = pm10
        if pm10 >= PM10_ELEVATED_UGM3:
            reasons.append(
                f"Elevated PM10 {pm10:.1f} µg/m³ >= {PM10_ELEVATED_UGM3:.1f} µg/m³"
            )
            triggered_levels.append("moderate")

    level = _rollup_level(triggered_levels) if triggered_levels else "low"

    return {
        "level": level,
        "reasons": reasons,
        "indicators": indicators,
        "missing": missing,
    }
