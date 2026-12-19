// WinterShield AI — vanilla JavaScript frontend
// Replace this placeholder with the AWS API Gateway URL supplied by Member 3.
const GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search";
const API_URL = "https://slt05v9745.execute-api.ap-south-1.amazonaws.com/api/conditions";
const $ = (id) => document.getElementById(id);
let lastLocation = null;
let busy = false;
let suggestionTimer = null;
let suggestionItems = [];

const detailCopy = {
  temperature: ["Temperature", "Air temperature is displayed in degrees Celsius. Check local forecasts and official advisories before making outdoor plans."],
  humidity: ["Relative humidity", "Relative humidity describes how much water vapour is in the air compared with the maximum amount the air can hold at that temperature."],
  wind: ["Wind speed", "Near-surface wind speed is shown in kilometres per hour. Wind can affect comfort and travel conditions."],
  visibility: ["Visibility", "Visibility is converted from metres to kilometres when supplied by the service. Reduced visibility can make travel more difficult."]
};

function setStatus(message, type = "") {
  $("status-message").className = `message-bar ${type}`.trim();
  $("status-text").textContent = message;
}
function setBusy(value) {
  busy = value;
  $("search-button").disabled = value;
  $("location-button").disabled = value;
  $("refresh-button").disabled = value || !lastLocation;
  document.querySelectorAll(".metric-card, .air-panel, .aqi-panel").forEach(card => card.classList.toggle("is-loading", value));
  $("search-button").innerHTML = value ? "Loading…" : 'Search <span>↗</span>';
}
function metricValue(value, unit = "") {
  if (value === null || value === undefined || value === "" || !Number.isFinite(Number(value))) return "Unavailable";
  return `${value}${unit ? ` ${unit}` : ""}`;
}
function setMetric(id, value, unit = "") {
  const el = $(id);
  el.replaceChildren();
  if (value === null || value === undefined || value === "" || !Number.isFinite(Number(value))) {
    el.textContent = "Unavailable";
    return;
  }
  el.append(document.createTextNode(String(value)));
  if (unit) {
    const small = document.createElement("small");
    small.textContent = unit;
    el.append(small);
  }
}
function updateClock() {
  const now = new Date();
  $("current-date").textContent = now.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  $("current-time").textContent = now.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}
updateClock();
setInterval(updateClock, 30000);

async function geocodeCity(cityName, count = 5) {
  const url = `${GEOCODE_URL}?name=${encodeURIComponent(cityName)}&count=${count}&language=en&format=json`;
  const response = await fetch(url);
  if (!response.ok) throw new Error("City lookup failed. Please try again.");
  const data = await response.json();
  return (data.results || []).map(place => ({
    lat: place.latitude, lon: place.longitude,
    label: [place.name, place.admin1, place.country].filter(Boolean).join(", "),
    detail: [place.admin1, place.country].filter(Boolean).join(" · ")
  }));
}
function closeSuggestions() {
  $("suggestions").hidden = true;
  $("suggestions").replaceChildren();
}
function showSuggestions(items) {
  suggestionItems = items;
  const box = $("suggestions");
  box.replaceChildren();
  items.forEach((place, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "suggestion";
    button.innerHTML = `<span></span><small></small>`;
    button.querySelector("span").textContent = place.label;
    button.querySelector("small").textContent = place.detail || "Location";
    button.addEventListener("click", async () => {
      $("city-input").value = place.label;
      closeSuggestions();
      await chooseLocation(place);
    });
    box.append(button);
  });
  box.hidden = !items.length;
}
$("city-input").addEventListener("input", () => {
  clearTimeout(suggestionTimer);
  const query = $("city-input").value.trim();
  if (query.length < 2) { closeSuggestions(); return; }
  suggestionTimer = setTimeout(async () => {
    try { showSuggestions(await geocodeCity(query, 5)); }
    catch (_) { closeSuggestions(); }
  }, 300);
});
document.addEventListener("click", (event) => {
  if (!event.target.closest(".search-wrap")) closeSuggestions();
});

function getBrowserLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject(new Error("Location is not supported by this browser. Search for a city instead."));
    navigator.geolocation.getCurrentPosition(
      pos => resolve({ lat: pos.coords.latitude, lon: pos.coords.longitude, label: "Your Current Location", detail: "Browser location" }),
      () => reject(new Error("Location permission was denied. Search for a city manually.")),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  });
}

// Map the team's exact response schema here after Member 3 shares a sample JSON response.
function renderDashboard(data, location) {
  const weather = data.weather || data.current_weather || data.current || data;
  const air = data.air_quality || data.airQuality || data.air || {};
  const caution = data.caution || data.risk || {};
  const metrics = data.metrics || {};

  $("location-name").textContent = location.label;
  $("location-detail").textContent = location.detail || "Environmental conditions for this location";
  $("side-city").textContent = location.label;

  const temp = weather.temperature_2m ?? weather.temperature ?? metrics.temperature;
  const humidity = weather.relative_humidity_2m ?? weather.relative_humidity ?? weather.humidity ?? metrics.humidity;
  const wind = weather.wind_speed_10m ?? weather.wind_speed ?? weather.wind ?? metrics.wind_speed;
  const visibilityM = weather.visibility ?? metrics.visibility;
  const visibilityKm = visibilityM == null ? null : (Number(visibilityM) / 1000).toFixed(1);

  setMetric("temperature", temp, "°C");
  setMetric("humidity", humidity, "%");
  setMetric("wind", wind, "km/h");
  setMetric("visibility", visibilityKm, "km");
  $("side-temp").textContent = temp == null ? "--°" : `${temp}°`;

  setMetric("pm25", air.pm2_5 ?? air.pm25 ?? metrics.pm25);
  setMetric("pm10", air.pm10 ?? metrics.pm10);

  const aqi = air.us_aqi ?? air.european_aqi ?? air.aqi ?? metrics.aqi;
  setMetric("aqi", aqi);
  $("aqi-label").textContent = air.us_aqi !== undefined ? "US AQI" :
    air.european_aqi !== undefined ? "European AQI" :
    (air.aqi_type ? `${air.aqi_type} AQI` : "AQI type not supplied");
  updateGauge(aqi);

  const level = String(caution.level || data.caution_level || data.risk_level || "UNAVAILABLE").toUpperCase();
  const reasons = caution.reasons || data.reasons || [];
  showCaution(level, Array.isArray(reasons) ? reasons.join(" ") : String(reasons || ""));
  const tips = data.tips || data.safety_tips || data.guidance || [];
  renderTips(Array.isArray(tips) && tips.length ? tips : [
    "Check local conditions before starting your journey.",
    "In fog, slow down and keep a safe distance from other vehicles.",
    "Use appropriate lighting and avoid unnecessary outdoor exposure when visibility is poor.",
    "Follow official local advisories if conditions change."
  ]);
  $("updated-at").textContent = new Date().toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}
function updateGauge(value) {
  const progress = $("gauge-progress");
  const numeric = Number(value);
  if (value == null || !Number.isFinite(numeric)) {
    progress.style.strokeDashoffset = "276.5";
    progress.style.stroke = "#76d8c5";
    return;
  }
  const ratio = Math.max(0, Math.min(numeric, 300)) / 300;
  progress.style.strokeDashoffset = String(276.5 * (1 - ratio));
  progress.style.stroke = numeric <= 50 ? "#76d8c5" : numeric <= 100 ? "#f0c16c" : "#f27e79";
}
function showCaution(level, reason) {
  const card = $("caution-card");
  card.className = "risk-card";
  const valid = ["LOW", "MODERATE", "HIGH"].includes(level) ? level : "UNAVAILABLE";
  if (valid !== "UNAVAILABLE") card.classList.add(valid.toLowerCase());
  $("caution-level").textContent = valid === "UNAVAILABLE" ? "Assessment unavailable" : `${valid} Caution`;
  $("caution-chip").textContent = valid === "UNAVAILABLE" ? "NO ASSESSMENT" : `${valid} LEVEL`;
  $("risk-score").textContent = valid === "LOW" ? "01" : valid === "MODERATE" ? "02" : valid === "HIGH" ? "03" : "—";
  $("risk-track-fill").style.width = valid === "LOW" ? "28%" : valid === "MODERATE" ? "62%" : valid === "HIGH" ? "100%" : "0%";
  $("caution-reason").textContent = reason || "No rule-based explanation was supplied by the service.";
}
function renderTips(tips) {
  const icons = ["↗", "〰", "✧", "◉"];
  const list = $("tips-list");
  list.replaceChildren();
  tips.slice(0, 4).forEach((tip, index) => {
    const item = document.createElement("article");
    item.className = "tip-card";
    const icon = document.createElement("span");
    icon.className = "tip-icon";
    icon.textContent = icons[index % icons.length];
    const content = document.createElement("div");
    const title = document.createElement("b");
    title.textContent = typeof tip === "object" && tip.title ? tip.title : ["Plan ahead", "Travel carefully", "Stay informed", "Be prepared"][index];
    const text = document.createElement("p");
    text.textContent = typeof tip === "string" ? tip : (tip.text || tip.message || "Follow local safety guidance.");
    const number = document.createElement("span");
    number.className = "tip-index";
    number.textContent = String(index + 1).padStart(2, "0");
    content.append(title, text);
    item.append(icon, content, number);
    list.append(item);
  });
}
async function loadConditions(location) {
  if (API_URL === "PASTE_API_GATEWAY_URL_HERE") {
    throw new Error("The AWS API Gateway URL is not configured yet. Ask Member 3 for the endpoint and add it in app.js.");
  }
  setBusy(true);
  setStatus("Loading weather and air-quality indicators…", "loading");
  try {
    const url = `${API_URL}?latitude=${encodeURIComponent(location.lat)}&longitude=${encodeURIComponent(location.lon)}`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`The service returned status ${response.status}. Please try again.`);
    const data = await response.json();
    renderDashboard(data, location);
    lastLocation = location;
    $("refresh-button").disabled = false;
    setStatus("Conditions updated. Check local advisories before travelling.");
  } catch (error) {
    setStatus(error.message || "Unable to load environmental conditions.", "error");
    throw error;
  } finally {
    setBusy(false);
  }
}
async function chooseLocation(location) {
  if (busy) return;
  setBusy(true);
  try { await loadConditions(location); }
  catch (_) { /* Error text is already displayed in the status bar. */ }
  finally { setBusy(false); }
}
$("search-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  closeSuggestions();
  const city = $("city-input").value.trim();
  if (!city) return;
  setBusy(true);
  setStatus("Finding your city…", "loading");
  try {
    const matches = await geocodeCity(city, 1);
    if (!matches.length) throw new Error("City not found. Try another name.");
    await loadConditions(matches[0]);
  } catch (error) { setStatus(error.message || "Unable to search for this city.", "error"); }
  finally { setBusy(false); }
});
$("location-button").addEventListener("click", async () => {
  if (busy) return;
  setBusy(true);
  setStatus("Requesting browser location permission…", "loading");
  try { await loadConditions(await getBrowserLocation()); }
  catch (error) { setStatus(error.message || "Unable to access your location.", "error"); }
  finally { setBusy(false); }
});
$("refresh-button").addEventListener("click", async () => {
  if (!lastLocation || busy) return;
  await chooseLocation(lastLocation);
});
$("theme-toggle").addEventListener("click", () => {
  document.body.classList.toggle("light");
  $("theme-toggle").textContent = document.body.classList.contains("light") ? "☾" : "☼";
});
document.querySelectorAll(".metric-card").forEach(card => {
  card.addEventListener("click", () => {
    const [title, copy] = detailCopy[card.dataset.detail];
    $("dialog-title").textContent = title;
    $("dialog-copy").textContent = copy;
    $("detail-dialog").showModal();
  });
});
$("dialog-close").addEventListener("click", () => $("detail-dialog").close());
$("detail-dialog").addEventListener("click", event => {
  if (event.target === $("detail-dialog")) $("detail-dialog").close();
});
