# WinterShield AI — Enhanced Frontend

A responsive, interactive frontend using only HTML5, CSS3 and vanilla JavaScript.

## Files
- `index.html` — dashboard layout and accessible controls
- `style.css` — responsive styling, theme variants, animations and component states
- `app.js` — Open-Meteo city suggestions/geocoding, browser geolocation, API fetch, rendering and interactions

## Run
1. Extract this folder and open it in VS Code.
2. Run `index.html` with Live Server.
3. Search a city. City suggestions use Open-Meteo Geocoding.

## Connect your backend
In `app.js`, replace:
`const API_URL = "PASTE_API_GATEWAY_URL_HERE";`
with the AWS API Gateway endpoint provided by Member 3.

The frontend expects common response fields as an initial adapter:
- weather: `temperature_2m`, `relative_humidity_2m`, `wind_speed_10m`, `visibility`
- air_quality: `pm2_5`, `pm10`, `us_aqi` or `european_aqi`
- caution: `level`, `reasons`
- tips: array of strings or objects with `title` and `text`

These names are not a confirmed contract. Ask Member 3 for a sample JSON response and map the exact field names in `renderDashboard()`.

## Interactions included
- City autocomplete suggestions
- Manual city search and browser geolocation
- Refresh last selected location
- Light/dark theme switch
- Clickable weather metric cards with detail dialog
- AQI gauge and caution level visual states
- Responsive sidebar navigation and mobile layout

## Important
- Missing values display “Unavailable”, not zero.
- AQI is labelled US AQI or European AQI when identified; it is never called CPCB India AQI.
- Browser geolocation requires permission and a secure context (HTTPS or localhost).
- The required IMD/CPCB disclaimer is included.
- No API keys, AWS credentials, React, or other frontend framework are included.
