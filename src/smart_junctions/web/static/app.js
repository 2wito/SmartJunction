"use strict";

const BACKUP_REFRESH_MS = 30000;
const LOG_PAGE = 50;
const LOG_MAX = 500;
const TIMEOUT_MS = 8000;
const CARS_IN_ROAD = 10;
const ACTION_ERRORS = {
  409: "הצומת מנותק ולא מקבל עדכוני עומס. חברו אותו ונסו שוב.",
  503: "השרת עמוס כרגע. נסו שוב בעוד רגע.",
};
const LEVELS = {
  LOW: { text: "נמוך", cars: 2 },
  MED: { text: "בינוני", cars: 5 },
  HIGH: { text: "גבוה", cars: 10 },
};

const ALERT_KINDS = {
  HIGH_TRAFFIC: { title: "עומס גבוה", ongoing: "העומס עדיין גבוה", ended: "העומס כבר ירד" },
  OFFLINE: { title: "מנותק", ongoing: "הצומת עדיין מנותק", ended: "הצומת חובר מחדש" },
};

const byId = (id) => document.getElementById(id);
const time = new Intl.DateTimeFormat("he-IL", { timeStyle: "medium" });
const dateTime = new Intl.DateTimeFormat("he-IL", { dateStyle: "short", timeStyle: "medium" });

const relative = new Intl.RelativeTimeFormat("he", { numeric: "always" });

let connected = true;
let lastUpdate = null;
let previousLevels = new Map();
let loading = null;
let loadAgain = false;
let logLimit = LOG_PAGE;
let today = localDate(new Date());

async function api(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!response.ok) {
    throw Object.assign(new Error(`HTTP ${response.status}`), { status: response.status });
  }
  return response.json();
}

async function load() {
  try {
    const logUrl = getLogUrl();
    const [junctions, alerts, log] = await Promise.all([
      api("/intersections"),
      api("/alerts/active"),
      logUrl && api(logUrl),
    ]);
    connected = true;
    lastUpdate = new Date();
    render(junctions, alerts);
    if (log) renderLog(log, junctions);
  } catch (error) {
    console.error(error);
    connected = false;
  }
  renderConnection();
}

// One load runs at a time. A request during a load causes one more load after
// it, so the last change is always shown.
function refresh() {
  loadAgain = true;
  loading ??= (async () => {
    while (loadAgain) {
      loadAgain = false;
      await load();
    }
    loading = null;
  })();
  return loading;
}

// The server announces changes; the data itself comes from the regular API.
let events;
function listen() {
  events = new EventSource("/events");
  events.addEventListener("message", refresh);
  events.addEventListener("error", refresh);
}

// A safety net in case the change stream stops working.
setInterval(() => {
  if (events.readyState === EventSource.CLOSED) listen();
  refresh();
}, BACKUP_REFRESH_MS);

async function act(button, path, method, body) {
  // Ignore a second click while the first one is being handled.
  if (button.ariaBusy === "true") return;
  button.ariaBusy = "true";
  const message = byId("action-error");
  message.hidden = true;
  try {
    await api(path, method, body);
  } catch (error) {
    console.error(error);
    message.textContent = ACTION_ERRORS[error.status] ?? "הפעולה לא בוצעה. נסו שוב.";
    message.hidden = false;
  }
  await refresh();
  button.ariaBusy = null;
}

// Each tab shows an alert once for every rise to HIGH, also after a reload. The creation time is part
// of the key because ids start over when the database is recreated.
const shownAlerts = {
  keys: new Set(),
  load() {
    try {
      this.keys = new Set(JSON.parse(sessionStorage.getItem("shownAlerts")) ?? []);
    } catch {
      // Storage is unavailable: alerts may pop up again after a reload.
    }
  },
  save() {
    try {
      sessionStorage.setItem("shownAlerts", JSON.stringify([...this.keys]));
    } catch {
      // See load().
    }
  },
};

const alertKey = (alert) => `${alert.id}|${alert.created_at}`;

// Reuse existing elements so that a refresh does not move keyboard focus.
function syncList(list, items, keyOf, create, update) {
  const existing = new Map([...list.children].map((element) => [element.dataset.key, element]));
  items.forEach((item, index) => {
    const key = String(keyOf(item));
    const element = existing.get(key) ?? create(item);
    existing.delete(key);
    element.dataset.key = key;
    if (list.children[index] !== element) list.insertBefore(element, list.children[index] ?? null);
    update(element, item);
  });
  existing.forEach((element) => element.remove());
}

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

const fromTemplate = (id) => byId(id).content.firstElementChild.cloneNode(true);

function createJunction(junction) {
  const element = fromTemplate("junction-template");
  const road = element.querySelector(".road");
  for (let i = 0; i < CARS_IN_ROAD; i++) {
    road.append(Object.assign(document.createElement("span"), { className: "car" }));
  }
  const url = `/intersections/${junction.id}`;
  element.querySelectorAll("button[data-level]").forEach((button) => {
    button.addEventListener("click", () =>
      act(button, `${url}/traffic`, "PATCH", { traffic_level: button.dataset.level }));
  });
  const toggle = element.querySelector(".toggle");
  toggle.addEventListener("click", () =>
    act(toggle, `${url}/status`, "PATCH", {
      status: element.classList.contains("offline") ? "ONLINE" : "OFFLINE",
    }));
  return element;
}

function updateJunction(element, junction) {
  const offline = junction.status === "OFFLINE";
  const level = LEVELS[junction.traffic_level];
  element.classList.toggle("offline", offline);
  element.dataset.level = junction.traffic_level;
  setText(element.querySelector(".name"), junction.name);
  setText(element.querySelector(".status"), offline ? "מנותק" : "מחובר");
  setText(
    element.querySelector(".load-text"),
    offline ? `עומס אחרון ידוע: ${level.text}` : `עומס ${level.text}`,
  );
  element.querySelectorAll(".car").forEach((car, i) => car.classList.toggle("on", i < level.cars));
  element.querySelector(".levels").setAttribute("aria-label", `עדכון עומס, ${junction.name}`);
  element.querySelectorAll("button[data-level]").forEach((button) => {
    button.disabled = offline;
    button.setAttribute("aria-pressed", String(button.dataset.level === junction.traffic_level));
  });
  const toggle = element.querySelector(".toggle");
  setText(toggle, offline ? "חיבור" : "ניתוק");
  toggle.setAttribute("aria-label", `${toggle.textContent}, ${junction.name}`);
}

function createAlert(alert, isBanner) {
  const element = fromTemplate("alert-template");
  const acknowledge = element.querySelector(".acknowledge");
  acknowledge.addEventListener("click", async () => {
    await act(acknowledge, `/alerts/${alert.id}/acknowledge`, "POST");
    if (!acknowledge.checkVisibility()) byId("alerts-title").focus();
  });
  const close = element.querySelector(".close");
  if (isBanner) close.addEventListener("click", () => element.remove());
  else close.remove();
  element.dataset.kind = alert.kind;
  return element;
}

function updateAlert(element, alert, names) {
  const kind = ALERT_KINDS[alert.kind];
  const name = names.get(alert.intersection_id) ?? `צומת ${alert.intersection_id}`;
  setText(element.querySelector(".alert-title"), `${kind.title}: ${name}`);
  const acknowledged = alert.status === "ACKNOWLEDGED";
  element.classList.toggle("acknowledged", acknowledged);
  element.querySelector(".alert-time").dataset.since = alert.created_at;
  updateAge(element.querySelector(".alert-time"));
  const state = element.querySelector(".alert-state");
  state.hidden = !acknowledged && alert.ongoing;
  setText(state, acknowledged
    ? `אושרה בשעה ${formatMoment(alert.acknowledged_at)}. ${kind.ongoing}.`
    : `${kind.ended}. ממתינה לאישור.`);
  element.querySelector(".alert-actions").hidden = acknowledged;
}

function formatMoment(iso) {
  const date = new Date(iso);
  const isToday = date.toDateString() === new Date().toDateString();
  return (isToday ? time : dateTime).format(date);
}

function formatAge(iso) {
  const minutes = Math.floor((Date.now() - new Date(iso)) / 60000);
  if (minutes < 1) return "עכשיו";
  if (minutes < 60) return relative.format(-minutes, "minute");
  if (minutes < 24 * 60) return relative.format(-Math.floor(minutes / 60), "hour");
  return relative.format(-Math.floor(minutes / (24 * 60)), "day");
}

function updateAge(element) {
  const { since } = element.dataset;
  // Banners show no age: a changing text would be read aloud again.
  const age = element.closest(".banners") ? "" : ` (${formatAge(since)})`;
  setText(element, formatMoment(since) + age);
}

function renderSummary(junctions) {
  const offline = junctions.filter(({ status }) => status === "OFFLINE").length;
  const high = junctions.filter(({ status, traffic_level }) =>
    status === "ONLINE" && traffic_level === "HIGH").length;
  const problems = [high && `בעומס גבוה: ${high}`, offline && `מנותקים: ${offline}`].filter(Boolean);
  setText(byId("summary"), problems.length
    ? `${problems.join(", ")} (מתוך ${junctions.length} צמתים)`
    : "כל הצמתים מחוברים ואין עומס גבוה");
  byId("summary").hidden = junctions.length === 0;
}

function renderBanners(junctions, alerts, names) {
  // An alert that still waits is reused when traffic drops and rises again.
  const roseAgain = new Set(junctions
    .filter(({ id, traffic_level }) =>
      traffic_level === "HIGH" && previousLevels.has(id) && previousLevels.get(id) !== "HIGH")
    .map(({ id }) => id));
  alerts.filter((alert) => roseAgain.has(alert.intersection_id))
    .forEach((alert) => shownAlerts.keys.delete(alertKey(alert)));
  previousLevels = new Map(junctions.map(({ id, traffic_level }) => [id, traffic_level]));

  const banners = byId("banners");
  const open = new Set([...banners.children].map((element) => element.dataset.key));
  const visible = alerts.filter(
    (alert) => alert.kind === "HIGH_TRAFFIC" && alert.status === "ACTIVE" &&
      (open.has(alertKey(alert)) || !shownAlerts.keys.has(alertKey(alert))));
  syncList(banners, visible, alertKey, (alert) => createAlert(alert, true),
    (element, alert) => updateAlert(element, alert, names));
  shownAlerts.keys = new Set(alerts.map(alertKey));
  shownAlerts.save();
}

function render(junctions, alerts) {
  const names = new Map(junctions.map((junction) => [junction.id, junction.name]));
  syncList(byId("junctions"), junctions, (junction) => junction.id, createJunction, updateJunction);
  syncList(byId("alerts"), alerts, alertKey, (alert) => createAlert(alert, false),
    (element, alert) => updateAlert(element, alert, names));
  renderSummary(junctions);
  byId("no-junctions").hidden = junctions.length > 0;
  byId("no-alerts").hidden = alerts.length > 0;
  setText(byId("alerts-title"),
    alerts.length ? `התראות פעילות (${alerts.length})` : "התראות פעילות");
  const waiting = alerts.filter((alert) => alert.status === "ACTIVE").length;
  document.title = waiting ? `(${waiting}) צמתים חכמים` : "צמתים חכמים";
  renderBanners(junctions, alerts, names);
}

function localDate(date) {
  const pad = (number) => String(number).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

// Return the address for the current filter, or null when the range is invalid.
function getLogUrl() {
  const [junction, date, from, to] =
    ["log-junction", "log-date", "log-from", "log-to"].map((id) => byId(id).value);
  const query = new URLSearchParams({ limit: logLimit });
  if (junction) query.set("intersection_id", junction);
  const invalid = Boolean(date && from && to && from > to);
  byId("log-error").hidden = !invalid;
  if (invalid) return null;
  if (date) {
    const start = new Date(`${date}T${from || "00:00"}`);
    const end = new Date(`${date}T${to || "23:59"}`);
    // The chosen end minute is included.
    end.setMinutes(end.getMinutes() + 1);
    query.set("start", start.toISOString());
    query.set("end", end.toISOString());
  }
  return `/log?${query}`;
}

function describeEntry(entry) {
  if (entry.type === "WENT_OFFLINE") return "הצומת התנתק";
  if (entry.type === "CAME_ONLINE") return "הצומת חובר";
  const order = Object.keys(LEVELS);
  const rose = order.indexOf(entry.current_level) > order.indexOf(entry.previous_level);
  const [previous, current] = [entry.previous_level, entry.current_level].map((level) => LEVELS[level].text);
  return `העומס ${rose ? "עלה" : "ירד"} מ${previous} ל${current}`;
}

function renderLog({ items, has_more: hasMore }, junctions) {
  const names = new Map(junctions.map((junction) => [junction.id, junction.name]));
  syncList(byId("log-junction"), [{ id: "", name: "כל הצמתים" }, ...junctions], ({ id }) => id,
    () => document.createElement("option"),
    (option, { id, name }) => {
      option.value = id;
      setText(option, name);
    });
  syncList(byId("log-entries"), items, ({ id, occurred_at }) => `${id}|${occurred_at}`,
    () => fromTemplate("log-template"),
    (row, entry) => {
      const becameHigh = entry.current_level === "HIGH";
      const event = row.querySelector(".log-event");
      setText(row.querySelector(".log-time"), formatMoment(entry.occurred_at));
      setText(row.querySelector(".log-name"),
        names.get(entry.intersection_id) ?? `צומת ${entry.intersection_id}`);
      setText(event, describeEntry(entry));
      event.classList.toggle("important", becameHigh || entry.type === "WENT_OFFLINE");
      event.classList.toggle("high", becameHigh);
    });
  byId("no-log").hidden = items.length > 0;
  byId("log-more").hidden = !hasMore || items.length >= LOG_MAX;
  byId("log-limit").hidden = !hasMore || items.length < LOG_MAX;
}

function setUpLogFilter() {
  const form = byId("log-filter");
  const date = byId("log-date");
  const apply = () => {
    logLimit = LOG_PAGE;
    // A time range needs a date. Without one, all days are shown.
    byId("log-from").disabled = byId("log-to").disabled = !date.value;
    refresh();
  };
  date.value = today;
  form.addEventListener("change", apply);
  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("reset", (event) => {
    event.preventDefault();
    for (const id of ["log-junction", "log-from", "log-to"]) byId(id).value = "";
    date.value = today;
    apply();
  });
  byId("log-more").addEventListener("click", () => {
    logLimit = Math.min(logLimit + LOG_PAGE, LOG_MAX);
    refresh();
  });
}

// After midnight, a filter that shows today moves on to the new day.
function followToday(now) {
  const current = localDate(now);
  if (current === today) return;
  const date = byId("log-date");
  if (date.value === today) date.value = current;
  today = current;
  refresh();
}

function renderConnection() {
  const notice = byId("connection");
  notice.hidden = connected;
  byId("content").classList.toggle("stale", !connected);
  if (!connected) {
    const age = lastUpdate ? ` הנתונים נכונים לשעה ${time.format(lastUpdate)}.` : "";
    setText(notice, `אין חיבור לשרת.${age} מנסים להתחבר שוב.`);
  }
}

function tick() {
  const now = new Date();
  byId("clock").textContent = time.format(now);
  document.querySelectorAll("#alerts [data-since]").forEach(updateAge);
  followToday(now);
  // Wait for the next whole second, so the clock does not drift.
  setTimeout(tick, 1000 - now.getMilliseconds());
}

setUpLogFilter();
tick();
shownAlerts.load();
listen();
refresh();
