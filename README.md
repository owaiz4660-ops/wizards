# WinterShield AI

**Intelligent Winter Travel Environmental Monitoring and Safety Advisory System**

---

## Project Overview

WinterShield AI is a web-based environmental monitoring and winter travel advisory platform that helps travellers understand weather and air-quality conditions before and during their journeys. The platform collects location-based environmental information from external data providers and presents it through a centralized dashboard.

**Core purpose:** Provide accessible, understandable, and location-based environmental information that supports better-informed winter travel decisions.

---

## Technology Stack

| Layer | Technology / Service |
|-------|----------------------|
| **Frontend** | HTML, CSS, JavaScript |
| **Backend** | Python (AWS Lambda) |
| **Cloud compute** | AWS Lambda, Amazon API Gateway |
| **Weather data** | Open-Meteo Weather API |
| **Air-quality data** | Open-Meteo Air Quality API |
| **Permissions & monitoring** | AWS IAM, Amazon CloudWatch |

---

## Architecture

WinterShield AI follows a layered client-server architecture:

1. **Frontend** — HTML/CSS/JS dashboard that collects location input and displays environmental data
2. **Backend (Lambda)** — Python processing layer that:
   - Validates location parameters
   - Retrieves weather and air-quality measurements from Open-Meteo
   - Normalizes and validates data
   - Evaluates a transparent, rule-based risk engine
   - Returns structured JSON response
3. **API Gateway** — HTTPS interface between browser and Lambda

**Key principles:**
- Separation of concerns (frontend presents, backend owns data)
- Single stable API contract (frontend consumes consistent JSON regardless of provider format)
- Serverless execution (no dedicated server managed by the team)
- Transparent assessment (reasons returned alongside caution level)
- Graceful degradation (partial/unavailable data indicated rather than invented)

---

## API Contract

### Request

```
GET /api/conditions?latitude=12.97&longitude=77.59&location=Bengaluru
```

### Response (Illustrative)

```json
{
  "location": "Bengaluru",
  "latitude": 12.97,
  "longitude": 77.59,
  "weather": {
    "temperature": 18,
    "wind_speed": 12,
    "visibility": 8000,
    "units": {
      "temperature": "°C",
      "wind_speed": "km/h",
      "visibility": "m"
    },
    "availability": "ok"
  },
  "air_quality": {
    "pm25": 35,
    "pm10": 48,
    "units": {
      "pm25": "µg/m³",
      "pm10": "µg/m³"
    },
    "availability": "ok"
  },
  "risk": {
    "level": "Moderate",
    "reasons": ["Air quality requires attention"]
  }
}
```

**Important:**
- Numerical values in examples are placeholders — not live readings
- Use `null` for unavailable values
- Describe partial results explicitly
- Do not fabricate fallback measurements

---

## Backend Structure (Python / Lambda)

```
backend/
├── lambda_function.py    # Lambda handler — parses query params, validates coords,
                         # calls weather/air-quality/risk engine, returns JSON + CORS
├── weather_api.py        # Open-Meteo weather fetch; extracts needed fields;
                         # normalizes units; distinguishes real 0 from None/missing
├── air_quality.py        # Open-Meteo air quality fetch for pm25/pm10;
                         # handles missing/partial data independently;
                         # never relabels as CPCB India AQI
├── risk_engine.py        # Deterministic rule-based caution engine;
                         # configurable thresholds; returns level + explicit reasons;
                         # handles missing indicators safely
├── requirements.txt      # Dependencies (standard library only — no third-party deps)
└── test_sample_events.py # Local test snippet covering valid/invalid/missing coords
                         # and upstream timeout/failure scenarios
```

---

## Risk Assessment Approach

- **Deterministic, rule-based** — no ML, no database
- **Configurable thresholds** (temperature, wind speed, visibility, PM2.5, PM10)
- **Returns level + explicit reasons** for every triggered rule
- **Missing indicators** are listed but never assumed safe
- **Caution levels:** Low → Moderate → High (no official warning or guarantee)

**Disclaimer:** *WinterShield provides informational environmental indicators based on third-party data. It is not an official weather warning, medical assessment, or guarantee of road safety. Conditions can change quickly. Follow local authorities and official advisories.*

---

## AWS Infrastructure

| Component | Purpose |
|-----------|---------|
| **AWS Lambda** | Runs the Python backend handler and processing functions |
| **Amazon API Gateway** | Exposes HTTP endpoint and routes requests to Lambda |
| **AWS IAM** | Controls permissions through roles/policies (least privilege) |
| **Amazon CloudWatch** | Collects Lambda logs and monitoring information |

---

## Project Limitations (Summary)

- Dependence on external providers (API availability, coverage, update frequency)
- Internet connectivity required
- Rule-based assessment is informational only
- Limited environmental parameters (temperature, wind, visibility, PM2.5, PM10)
- Provider measurement resolution may not match exact local conditions
- **No official emergency alert integration**
- No historical analysis in MVP

---

## Target Users

- Travellers and tourists
- Daily commuters
- Long-distance drivers
- Outdoor activity enthusiasts
- Travel and tourism organizations

---

## Quick Start (Local)

```bash
# 1. Install Python 3.x
# 2. Run the test snippet:
python backend/test_sample_events.py

# 3. The endpoint contract:
# GET /api/conditions?latitude=<lat>&longitude=<lon>&location=<name>
```

---

## Safety Disclaimer (Suggested for UI)

> "WinterShield provides informational environmental indicators based on third-party data. It is not an official weather warning, medical assessment or guarantee of road safety. Conditions can change quickly. Follow local authorities and official IMD/CPCB advisories."

---

## Folder Structure (Suggested)

```
wizards/
├── frontend/           # index.html, style.css, script.js
├── backend/            # (see above)
├── aws/                # deployment configs, IAM policies
├── docs/               # architecture.md, api-contract.md
├── README.md           # This file
└── .gitignore
```

---

*WinterShield AI – Understand the conditions. Travel more informed.*