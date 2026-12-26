"use strict";

const REFRESH_MS = 3000;
const TIMEOUT_MS = 8000;
const CARS_IN_ROAD = 10;
const LEVELS = {
  LOW: { text: "נמוך", cars: 2 },
  MED: { text: "בינוני", cars: 5 },
  HIGH: { text: "גבוה", cars: 10 },
};

const byId = (id) => document.getElementById(id);
const time = new Intl.DateTimeFormat("he-IL", { timeStyle: "medium" });
const dateTime = new Intl.DateTimeFormat("he-IL", { dateStyle: "short", timeStyle: "medium" });

let connected = true;
let lastUpdate = null;
let latestRefresh = 0;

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

async function refresh() {
  // A slow, older response must not overwrite a newer one.
  const current = ++latestRefresh;
  try {
    const [junctions, alerts] = await Promise.all([api("/intersections"), api("/alerts/active")]);
    if (current !== latestRefresh) return;
    connected = true;
    lastUpdate = new Date();
    render(junctions, alerts);
  } catch (error) {
    if (current !== latestRefresh) return;
    console.error(error);
    connected = false;
  }
  renderConnection();
}

async function poll() {
  await refresh();
  setTimeout(poll, REFRESH_MS);
}

async function act(path, method, body) {
  const message = byId("action-error");
  message.hidden = true;
  try {
    await api(path, method, body);
  } catch (error) {
    console.error(error);
    message.textContent =
      error.status === 409
        ? "הצומת מנותק ולא מקבל עדכוני עומס. חברו אותו ונסו שוב."
        : "הפעולה לא בוצעה. נסו שוב.";
    message.hidden = false;
  }
  await refresh();
}

// Each tab shows an alert once, also after a reload. The creation time is part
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
    update(element, item);
    if (list.children[index] !== element) list.insertBefore(element, list.children[index] ?? null);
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
      act(`${url}/traffic`, "PATCH", { traffic_level: button.dataset.level }));
  });
  element.querySelector(".toggle").addEventListener("click", () =>
    act(`${url}/status`, "PATCH", {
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

function createAlert(alert, isToast) {
  const element = fromTemplate("alert-template");
  const acknowledge = element.querySelector(".acknowledge");
  acknowledge.addEventListener("click", async () => {
    await act(`/alerts/${alert.id}/acknowledge`, "POST");
    if (!acknowledge.checkVisibility()) byId("alerts-title").focus();
  });
  const close = element.querySelector(".close");
  if (isToast) close.addEventListener("click", () => element.remove());
  else close.remove();
  return element;
}

function updateAlert(element, alert, names) {
  const name = names.get(alert.intersection_id) ?? `צומת ${alert.intersection_id}`;
  setText(element.querySelector(".alert-title"), `עומס גבוה: ${name}`);
  const acknowledged = alert.status === "ACKNOWLEDGED";
  const when = dateTime.format(new Date(acknowledged ? alert.acknowledged_at : alert.created_at));
  element.classList.toggle("acknowledged", acknowledged);
  setText(element.querySelector(".alert-time"),
    acknowledged ? `אושרה: ${when}. העומס עדיין גבוה.` : when);
  element.querySelector(".alert-actions").hidden = acknowledged;
}

function renderToasts(alerts, names) {
  const toasts = byId("toasts");
  const open = new Set([...toasts.children].map((element) => element.dataset.key));
  const visible = alerts.filter(
    (alert) => alert.status === "ACTIVE" &&
      (open.has(alertKey(alert)) || !shownAlerts.keys.has(alertKey(alert))));
  syncList(toasts, visible, alertKey, (alert) => createAlert(alert, true),
    (element, alert) => updateAlert(element, alert, names));
  shownAlerts.keys = new Set(alerts.map(alertKey));
  shownAlerts.save();
}

function render(junctions, alerts) {
  const names = new Map(junctions.map((junction) => [junction.id, junction.name]));
  syncList(byId("junctions"), junctions, (junction) => junction.id, createJunction, updateJunction);
  syncList(byId("alerts"), alerts, alertKey, (alert) => createAlert(alert, false),
    (element, alert) => updateAlert(element, alert, names));
  byId("no-junctions").hidden = junctions.length > 0;
  byId("no-alerts").hidden = alerts.length > 0;
  setText(byId("alerts-title"),
    alerts.length ? `התראות פעילות (${alerts.length})` : "התראות פעילות");
  const waiting = alerts.filter((alert) => alert.status === "ACTIVE").length;
  document.title = waiting ? `(${waiting}) צמתים חכמים` : "צמתים חכמים";
  renderToasts(alerts, names);
}

function renderConnection() {
  const notice = byId("connection");
  notice.hidden = connected;
  byId("content").classList.toggle("stale", !connected);
  setText(byId("updated"), lastUpdate ? `עודכן בשעה ${time.format(lastUpdate)}` : "אין נתונים");
  if (!connected) {
    const age = lastUpdate ? ` הנתונים נכונים לשעה ${time.format(lastUpdate)}.` : "";
    setText(notice, `אין חיבור לשרת.${age} מנסים להתחבר שוב.`);
  }
}

shownAlerts.load();
poll();
