const map = L.map("map", { worldCopyJump: true }).setView([20, 0], 2);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

const statusEl = document.getElementById("status");
const eventsEl = document.getElementById("events");
const daysBackEl = document.getElementById("daysBack");
const daysBackValueEl = document.getElementById("daysBackValue");
const startDateValueEl = document.getElementById("startDateValue");
const reloadBtn = document.getElementById("reloadBtn");
const syncBtn = document.getElementById("syncBtn");

const markers = new Map();
const allEarthquakes = new Map();
const MAX_RENDERED = 1200;

function markerStyle(mag) {
  if (mag == null) return { color: "#607d8b", radius: 5 };
  if (mag < 3) return { color: "#1e88e5", radius: 5 + mag };
  if (mag < 5) return { color: "#fb8c00", radius: 6 + mag };
  return { color: "#d81b60", radius: 7 + mag };
}

function formatItem(q) {
  const when = new Date(q.time).toLocaleString();
  return `M ${q.magnitude ?? "?"} | ${q.place ?? "Unknown"} | ${when}`;
}

function addEventItem(q) {
  const li = document.createElement("li");
  li.id = `event-${q.event_id}`;
  li.textContent = formatItem(q);
  eventsEl.append(li);
}

function upsertMarker(q) {
  const style = markerStyle(q.magnitude);
  let marker = markers.get(q.event_id);
  const popup = `<b>M ${q.magnitude ?? "?"}</b><br/>${q.place ?? "Unknown"}<br/><a href="${q.source_url}" target="_blank">USGS</a>`;

  if (!marker) {
    marker = L.circleMarker([q.latitude, q.longitude], {
      radius: style.radius,
      color: style.color,
      fillColor: style.color,
      fillOpacity: 0.55,
      weight: 1,
    }).addTo(map);
    markers.set(q.event_id, marker);
  } else {
    marker.setLatLng([q.latitude, q.longitude]);
    marker.setStyle({ color: style.color, fillColor: style.color });
    marker.setRadius(style.radius);
  }
  marker.bindPopup(popup);
}

function getDaysBack() {
  return Number(daysBackEl.value || 0);
}

function getStartDate(daysBack) {
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  return new Date(now.getTime() - daysBack * 24 * 60 * 60 * 1000);
}

function clearMapAndList() {
  eventsEl.innerHTML = "";
  markers.forEach((m) => map.removeLayer(m));
  markers.clear();
}

function formatShortDate(date) {
  return date.toLocaleDateString("ru-RU", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
}

function renderBySlider() {
  const daysBack = getDaysBack();
  const startDate = getStartDate(daysBack);

  daysBackValueEl.textContent = `${daysBack} ${daysBack === 1 ? "день" : daysBack < 5 ? "дня" : "дней"} назад`;
  startDateValueEl.textContent = `${formatShortDate(startDate)} (до текущего времени)`;

  clearMapAndList();

  const filtered = Array.from(allEarthquakes.values())
    .filter((q) => new Date(q.time) >= startDate)
    .sort((a, b) => new Date(b.time) - new Date(a.time));

  filtered.slice(0, MAX_RENDERED).forEach((q) => {
    upsertMarker(q);
    addEventItem(q);
  });

  statusEl.textContent = `Статус: показано ${Math.min(filtered.length, MAX_RENDERED)} из ${filtered.length} событий за период с ${formatShortDate(startDate)}`;
}

async function loadInitial() {
  const now = new Date();
  const monthAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
  const startTime = monthAgo.toISOString();

  const res = await fetch(`/api/earthquakes?limit=20000&start_time=${encodeURIComponent(startTime)}`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }

  const data = await res.json();
  allEarthquakes.clear();
  data.forEach((q) => allEarthquakes.set(q.event_id, q));
  renderBySlider();
}

async function triggerSync() {
  const res = await fetch("/api/sync", { method: "POST" });
  const data = await res.json();
  statusEl.textContent = `Синхронизация: +${data.inserted}, обновлено ${data.updated}`;
  await loadInitial();
}

function connectWs() {
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${protocol}://${location.host}/ws`);

  ws.onopen = () => {
    statusEl.textContent = "Статус: realtime подключен";
    setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 20000);
  };

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type !== "earthquake.new") return;

    const q = msg.data;
    allEarthquakes.set(q.event_id, q);

    const daysBack = getDaysBack();
    const startDate = getStartDate(daysBack);
    if (new Date(q.time) >= startDate) {
      renderBySlider();
      statusEl.textContent = `Новое событие: ${formatItem(q)}`;
    }
  };

  ws.onclose = () => {
    statusEl.textContent = "Статус: reconnect через 5с";
    setTimeout(connectWs, 5000);
  };
}

reloadBtn.addEventListener("click", async () => {
  await loadInitial();
});

syncBtn.addEventListener("click", triggerSync);
daysBackEl.addEventListener("input", renderBySlider);

loadInitial().then(connectWs).catch((e) => {
  statusEl.textContent = `Ошибка: ${e.message}`;
});
