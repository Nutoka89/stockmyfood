"use strict";
// The shopping list. Everyone in the household sees the same one, so it keeps asking for news.
const NEWS_EVERY = 5000; // milliseconds
let entries = [], drawn = "", busy = false, added = 0;

// Ticks wait on this device until the server knows them, for shops without reception.
let ticks = {};
try { ticks = JSON.parse(memory.get("ticks")) || {}; } catch { /* none */ }
const keepTicks = () => memory.set("ticks", JSON.stringify(ticks));

function setTick(id, done) {
  ticks[id] = done;
  keepTicks();
  draw();
  sync();
}

function buyRow({ id, name, details, done }) {
  const box = el("input", { type: "checkbox", checked: done, onchange: () => setTick(id, box.checked) });
  return el("li", {}, el("label", { className: "tick" }, box,
    el("span", { className: "text" }, el("strong", { textContent: name }), details ? el("small", { textContent: details }) : null)));
}

function draw() {
  const now = entries.map((entry) => ({ ...entry, done: ticks[entry.id] ?? entry.done }));
  const open = now.filter((entry) => !entry.done), done = now.filter((entry) => entry.done);
  const text = JSON.stringify(now);
  if (text === drawn) return; // keeps the focus where it is
  drawn = text;
  $("buy-open").replaceChildren(...open.map(buyRow));
  $("buy-done").replaceChildren(...done.map(buyRow));
  $("buy-empty").hidden = open.length > 0;
  $("buy-done-box").hidden = !done.length;
}

async function passOn() {
  for (const [id, done] of Object.entries(ticks)) {
    try {
      ({ entries } = await api("shopping/tick", { id, done }));
    } catch (error) {
      if (error.offline) throw error;
      toast(error.message); // refused, so asking again would not help
    }
    if (ticks[id] === done) delete ticks[id];
    keepTicks();
  }
}

async function sync() {
  if (busy) return;
  busy = true;
  try {
    let reached = true;
    try {
      while (Object.keys(ticks).length) await passOn();
    } catch {
      reached = false; // the list may still be on this device
    }
    const before = added, news = await api("shopping");
    if (before === added && (reached || !entries.length)) ({ entries } = news);
    $("buy-offline").hidden = reached && !savedAt;
  } catch (error) {
    if (error.offline) $("buy-offline").hidden = false;
    else toast(error.message);
  }
  busy = false;
  draw();
}

$("buy-form").onsubmit = async (event) => {
  event.preventDefault();
  const field = $("buy-name"), name = field.value.trim();
  $("buy-error").textContent = "";
  field.focus();
  if (!name) return;
  try {
    ({ entries } = await api("shopping/add", { name }));
    added += 1;
    if (field.value.trim() === name) field.value = "";
    draw();
  } catch (error) {
    $("buy-error").textContent = error.message;
  }
};

setInterval(() => { if (!document.hidden) sync(); }, NEWS_EVERY);
document.addEventListener("visibilitychange", () => { if (!document.hidden) sync(); });
sync();
