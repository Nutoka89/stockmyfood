"use strict";
// The shopping list. Everyone in the household sees the same one, so it keeps asking for news.
const NEWS_EVERY = 5000; // milliseconds
let entries = [], drawn = "", busy = false, changes = 0;
let editing = ""; // id of the entry in the dialog
const PENCIL = ["M5 19l1-4L16.5 4.5l3 3L9 18l-4 1M14 7l3 3"];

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

// What the server has answered counts, not what was asked for before.
function take(answer) {
  ({ entries } = answer);
  changes += 1;
}

async function remove(ids) {
  take(await api("shopping/remove", { ids }));
  for (const id of ids) delete ticks[id];
  keepTicks();
  draw();
}

// Ticked entries are deleted right away, others are edited. What is always in stock has its number below.
function rowButton({ id, name, done }) {
  if (done) {
    const title = fill(gettext("Delete %(name)s"), { name });
    return el("button", { type: "button", title, ariaLabel: title, onclick: () => remove([id]).catch((error) => toast(error.message)) }, symbol(BIN));
  }
  const title = fill(gettext("Edit %(name)s"), { name });
  if (id.startsWith("p")) return el("a", { className: "button", href: `#minimum-${id.slice(1)}`, title, ariaLabel: title }, symbol(PENCIL));
  return el("button", { type: "button", title, ariaLabel: title, onclick: () => edit(id, name) }, symbol(PENCIL));
}

function edit(id, name) {
  editing = id;
  $("buy-edit-name").value = name;
  $("buy-edit-error").textContent = "";
  openDialog($("buy-edit"));
  $("buy-edit-name").focus();
}

function buyRow(entry) {
  const { id, name, details, done } = entry;
  const box = el("input", { type: "checkbox", checked: done, onchange: () => setTick(id, box.checked) });
  return el("li", {}, el("div", { className: "entry-row" }, el("label", { className: "tick" }, box,
    el("span", { className: "text" }, el("strong", { textContent: name }), details ? el("small", { textContent: details }) : null)),
  rowButton(entry)));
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
      const before = changes, news = await api("shopping/tick", { id, done });
      if (before === changes) ({ entries } = news);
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
    const before = changes, news = await api("shopping");
    if (before === changes && (reached || !entries.length)) ({ entries } = news);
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
    take(await api("shopping/add", { name }));
    if (field.value.trim() === name) field.value = "";
    draw();
  } catch (error) {
    $("buy-error").textContent = error.message;
  }
};

$("buy-edit-form").onsubmit = async (event) => {
  event.preventDefault();
  try {
    take(await api("shopping/change", { id: editing, name: $("buy-edit-name").value.trim() }));
    draw();
    closeDialog($("buy-edit"));
  } catch (error) {
    $("buy-edit-error").textContent = error.message;
  }
};
$("buy-edit-delete").onclick = async () => {
  try {
    await remove([editing]);
    closeDialog($("buy-edit"));
  } catch (error) {
    $("buy-edit-error").textContent = error.message;
  }
};
$("buy-edit-close").onclick = () => closeDialog($("buy-edit"));
$("buy-clear").onclick = () => remove(entries.filter((entry) => ticks[entry.id] ?? entry.done).map((entry) => entry.id))
  .catch((error) => toast(error.message));

setInterval(() => { if (!document.hidden) sync(); }, NEWS_EVERY);
document.addEventListener("visibilitychange", () => { if (!document.hidden) sync(); });
sync();
