"use strict";
// Shared by the pages that show stock.
const $ = (id) => document.getElementById(id);
const page = document.querySelector("[data-api]").dataset;
const locale = document.documentElement.lang;
const state = { items: [], areas: [], shelves: [], favorites: [], categories: [], units: {}, to_buy: [], claude: {} };

// ---------- Basics ----------

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child != null));
  return node;
}

const fill = (text, values) => interpolate(text, values, true);

let savedAt = ""; // when the list on the screen was current, if it comes from the worker

async function api(name, data, base = page.api) {
  let response;
  try {
    response = await fetch(`${base}${name}/`, {
      method: data ? "POST" : "GET",
      headers: { "Content-Type": "application/json", "X-CSRFToken": page.token },
      body: data && JSON.stringify(data),
      redirect: "manual",
    });
  } catch {
    throw Object.assign(new Error(gettext("No connection to the app.")), { offline: true });
  }
  if (response.type === "opaqueredirect") {
    location.reload(); // signed out, the login page follows
    return new Promise(() => {});
  }
  const body = await response.json().catch(() => ({}));
  if (!data) savedAt = response.headers.get("X-Saved-At") || "";
  if (!response.ok) throw new Error(body.error || gettext("That did not work. Please reload the page."));
  return body;
}

// A model at home may take minutes. Then the server gives a number to ask with.
async function askClaude(name, data) {
  let answer = await api(name, data, page.claude);
  while (answer.job) answer = await api("job", { job: answer.job }, page.claude);
  return answer;
}

const memory = {
  get: (key) => localStorage.getItem(`stockmyfood-${key}`),
  set: (key, value) => localStorage.setItem(`stockmyfood-${key}`, value),
};
// Only until the app is closed.
const visit = {
  get: (key) => sessionStorage.getItem(`stockmyfood-${key}`),
  set: (key, value) => sessionStorage.setItem(`stockmyfood-${key}`, value),
};

let toastTimer;
// With any number of actions: [text, what to do]
function toast(message, ...actions) {
  const box = $("toast");
  box.replaceChildren(el("span", { textContent: message }), ...actions.map(([textContent, run]) =>
    el("button", { type: "button", textContent, onclick: () => { box.hidden = true; run(); } })));
  // An open dialog covers everything else, so the message moves into it.
  ([...document.querySelectorAll("dialog[open]")].pop() || document.body).append(box);
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, actions.length ? 8000 : 4000);
}

function closeDialog(dialog) {
  if (dialog.contains($("toast"))) document.body.append($("toast"));
  dialog.close();
}

function openDialog(dialog) {
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  document.activeElement.blur(); // no keyboard before it is needed
}

function chip(text, pressed, onclick, className = "") {
  const button = el("button", { type: "button", textContent: text, onclick, className });
  button.setAttribute("aria-pressed", pressed);
  return button;
}

// Symbols are lines only, see icons.py.
function symbol(lines, color = "") {
  const make = (tag, attributes) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  };
  const svg = make("svg", { class: `symbol ${color}`, viewBox: "0 0 24 24", "aria-hidden": "true" });
  svg.append(...lines.map((d) => make("path", { d })));
  return svg;
}

const BIN = ["M4.5 6.5h15M9 6.5V4h6v2.5M6.5 6.5 7.5 20.5h9l1-14M10 10.5v6M14 10.5v6"];

const waiting = (text) => [el("span", { className: "spinner" }), ` ${text}`];

// ---------- Words for areas, amounts and dates ----------

const areaOf = (id) => state.areas.find((area) => area.id === id);
const isFreezer = (id) => areaOf(id)?.kind === "freezer";
const natural = (a, b) => a.localeCompare(b, locale, { numeric: true });
const shelvesOf = (id) => state.shelves.filter((s) => s.area === id).map((s) => s.name).sort(natural);
// "6" alone says little in a list.
const shelfText = (name) => (/^\d+[a-z]?$/i.test(name) ? fill(gettext("Compartment %(name)s"), { name }) : name);

function amountText(quantity, unit) {
  const n = quantity <= 1 ? 1 : 2;
  const words = {
    piece: ngettext("piece", "pieces", n),
    bag: ngettext("bag", "bags", n),
    pack: ngettext("pack", "packs", n),
    portion: ngettext("portion", "portions", n),
    can: ngettext("can", "cans", n),
    jar: ngettext("jar", "jars", n),
    cup: ngettext("cup", "cups", n),
  };
  return `${quantity.toLocaleString(locale, { useGrouping: false, maximumFractionDigits: 3 })} ${words[unit] || unit}`;
}

function parseAmount(text) {
  const value = Number(String(text).trim().replace(",", "."));
  return Number.isFinite(value) ? value : NaN;
}
const showAmount = (value) => String(value).replace(".", locale === "en" ? "." : ",");

function today() {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
}
const daysBetween = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 864e5);
const dateText = (iso) => new Date(`${iso}T12:00`).toLocaleDateString(locale, { day: "2-digit", month: "2-digit", year: "numeric" });

function duration(days) {
  const count = (text, n) => fill(text, { n });
  if (days < 14) return count(ngettext("%(n)s day", "%(n)s days", days), days);
  const weeks = Math.floor(days / 7), months = Math.floor(days / 30.44), years = Math.floor(days / 365.25);
  if (days < 61) return count(ngettext("%(n)s week", "%(n)s weeks", weeks), weeks);
  if (days < 730) return count(ngettext("%(n)s month", "%(n)s months", months), months);
  return count(ngettext("%(n)s year", "%(n)s years", years), years);
}

// Certain is only this much. "More than 6 months" was stored as a guess 91 days further back.
const storedDays = (item) => daysBetween(item.stored_on, today()) - (item.age_open ? 91 : 0);

// An estimate is always shown as one, never as an exact date.
function ageText(item) {
  if (item.age === "unknown") return gettext("age unknown");
  const days = storedDays(item);
  if (days <= 0) return gettext("since today");
  const text = item.age_open ? gettext("for over %(time)s") : item.age === "estimated" ? gettext("for about %(time)s") : gettext("for %(time)s");
  return fill(text, { time: duration(days) });
}

function leftText(item) {
  if (!item.use_by) return "";
  const left = daysBetween(today(), item.use_by);
  if (left < 0) return fill(ngettext("%(n)s day past its date", "%(n)s days past its date", -left), { n: -left });
  if (left === 0) return gettext("best before today");
  if (left <= 60) return fill(ngettext("%(n)s day left", "%(n)s days left", left), { n: left });
  return fill(gettext("best before %(date)s"), { date: dateText(item.use_by) });
}

const stateText = (item) => (isFreezer(item.area) ? ageText(item) : leftText(item));

// "warn" and "bad" follow the setting of the storage place.
function stateClass(item) {
  const { soon } = areaOf(item.area), freezer = isFreezer(item.area);
  if (item.use_by) {
    const left = daysBetween(today(), item.use_by);
    return left < 0 ? "bad" : left <= (freezer ? 30 : soon) ? "warn" : "";
  }
  if (!freezer) return "";
  if (item.age === "unknown") return "warn";
  const months = storedDays(item) / 30.44;
  return months > soon + 3 ? "bad" : months > soon ? "warn" : "";
}

// ---------- Searching ----------

// Umlauts, ß and c or k do not matter, double letters only in longer words: "tee" must not become "te".
const fold = (text) => text.toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .replace(/([aou])e/g, "$1").replace(/k/g, "c");
const single = (word) => word.replace(/(\p{L})\1+/gu, "$1");
const searchWords = (text) => fold(text).match(/#?[\p{L}\p{N}]+/gu) || [];
const SAME = [["soße", "sauce"], ["hähnchen", "hühnchen", "huhn", "poulet", "chicken"], ["möhre", "karotte", "rübli", "carrot"], ["brötchen", "semmel"],
  ["pommes", "fritten", "frites", "fries"], ["frikadelle", "bulette", "fleischpflanzerl", "hackbällchen"], ["hackfleisch", "gehacktes", "faschiertes"],
  ["kloß", "klöße", "knödel"], ["quark", "topfen"], ["sahne", "rahm"], ["pilze", "champignon"], ["reibekuchen", "kartoffelpuffer", "rösti"],
  ["zucchini", "courgette"], ["aubergine", "eggplant"], ["prawn", "shrimp"]].map((words) => words.map(fold));

// Inside a word only what can be a part of it counts: "tee" is in "Früchtetee", but "eis" is not in "Reis" or "Fleisch".
function within(word, part) {
  if (word.startsWith(part)) return true;
  return part.length > 3 ? word.indexOf(part, 2) > 0 : part.length > 1 && word.length >= part.length + 3 && word.endsWith(part);
}
function sameWord(word, part) {
  if (/^\d{8,}$/.test(word) && part.length < 4) return false; // a barcode
  if (within(word, part)) return true;
  const short = single(part);
  return short.length > 4 ? within(single(word), short) : short.length === 4 && single(word).startsWith(short);
}

function itemWords(...parts) {
  const words = searchWords(parts.filter(Boolean).join(" ")).flatMap((word) => (word.startsWith("#") ? [word, word.slice(1)] : [word]));
  return [...words, ...SAME.filter((same) => same.some((part) => words.some((word) => sameWord(word, part)))).flat().flatMap((word) => [word, `${word}n`])];
}
