"use strict";
// The tutorial runs the real page. Only the server, the memory and the camera are played here.
const practice = JSON.parse($("practice").textContent);
const done = { stored: false, looked: false, taken: false, read: false, viewed: false, changed: false };

// ---------- In place of the server ----------

const answers = {
  state: () => practice.state,
  scan: ({ code, lookup }) => {
    const known = code === practice.code;
    let items = practice.state.items.filter((item) => item.code === code);
    // Something typed in has no code. The pack then stands for it when taking out.
    if (known && !lookup && !items.length) items = practice.state.items.slice(-1);
    return { code, own: false, items, product: known ? practice.product : null, lookup: known ? "found" : "missing" };
  },
  add: (data) => {
    const id = Math.max(0, ...practice.state.items.map((item) => item.id)) + 1;
    const code = data.code || (data.label ? "GT-0001" : "");
    const image = data.code === practice.code && !data.no_photo ? practice.product.image : "";
    practice.state.items.push({ id, image, age: "", age_open: false, ...entered(data), ...estimate(data.age), code });
    done.stored = true;
    return { id, code };
  },
  edit: (data) => {
    const item = find(data.id);
    Object.assign(item, entered(data), data.stored_on ? { age: "", age_open: false } : { stored_on: item.stored_on }, estimate(data.age));
    return { id: item.id, code: item.code };
  },
  take: ({ id, quantity }) => {
    const item = find(id);
    item.quantity = Math.round((item.quantity - quantity) * 1000) / 1000;
    if (item.quantity <= 0) remove(item);
    done.taken = true;
    return { withdrawal: { item, quantity }, left: item.quantity, short: false };
  },
  undo: ({ withdrawal: { item, quantity } }) => {
    item.quantity += quantity;
    if (!practice.state.items.includes(item)) practice.state.items.push(item);
    return {};
  },
  move: ({ id, quantity, area, shelf }) => {
    const item = find(id);
    if (quantity < item.quantity) {
      item.quantity -= quantity;
      practice.state.items.push({ ...item, id: Math.max(...practice.state.items.map((i) => i.id)) + 1, quantity, area, shelf });
    } else {
      Object.assign(item, { area, shelf });
    }
    return {};
  },
  favorite: ({ id }) => {
    const item = find(id);
    practice.state.favorites.push({ ...item, code: item.code.startsWith("GT-") ? "" : item.code });
    return { id };
  },
  "favorite/remove": ({ id }) => { practice.state.favorites = practice.state.favorites.filter((favorite) => favorite.id !== id); return {}; },
  delete: ({ id }) => { remove(find(id)); return {}; },
};
const find = (id) => practice.state.items.find((item) => item.id === id);
const remove = (item) => { practice.state.items = practice.state.items.filter((other) => other !== item); };

function estimate(age) {
  if (!age) return {};
  const days = { "0-1": 15, "1-3": 61, "3-6": 137, "6+": 274 }[age] || 0;
  return { stored_on: new Date(Date.now() - days * 864e5).toISOString().slice(0, 10), age: days ? "estimated" : "unknown", age_open: age === "6+" };
}

function entered({ name, brand, category, tags, note, use_by, stored_on, unit, quantity, area, shelf }) {
  const { shelves } = practice.state, wanted = shelf.trim();
  const known = shelves.find((s) => s.area === area && s.name.toLowerCase() === wanted.toLowerCase());
  if (wanted && !known) shelves.push({ name: wanted, area });
  return { name: name.trim(), brand, category, tags, note, use_by, stored_on, unit, area, shelf: known ? known.name : wanted, quantity: parseAmount(quantity) };
}

// Replaces the one in basics.js.
async function api(name, data) {
  const answer = structuredClone(answers[name](data));
  setTimeout(guide);
  return answer;
}

// What is chosen here must not change the own page.
const chosen = new Map([["ask-date", "never"]]); // the guide does not know that question
memory.get = (key) => chosen.get(key) ?? null;
memory.set = (key, value) => chosen.set(key, String(value));
Object.assign(visit, memory);
page.images = "";

// ---------- In place of the camera ----------

const pack = $("practice-pack");
$("camera").append(pack);
pack.hidden = false;
$("frame").hidden = $("video").hidden = true;
pack.onclick = () => handleCode(practice.code);
Scanner.prototype.start = async () => ({});
Scanner.prototype.loop = async () => {};

// ---------- The guide ----------

const menu = (name) => document.querySelector(`nav a[href$="#${name}"]`);

// The scanner may lie on top of the form that wants a label.
const topDialog = () => ($("scan").open ? $("scan") : [...document.querySelectorAll("dialog[open]")].pop());

// What to do next follows from what is open, so it also fits after a detour.
function nextStep() {
  const open = topDialog()?.id;
  const quit = { scan: "#scan-close", picker: "#picker [data-close]", editor: "#editor [data-close]", amount: "#amount [data-close]", viewer: "#viewer [data-close]", view: "#view [data-close]" }[open];
  const back = () => ({ text: fill(gettext("Tap “%(button)s” to go on."), { button: document.querySelector(quit).textContent }), target: quit });
  if (!done.stored) {
    if (open === "scan" && mode === "in") return { part: 1, text: gettext("This is where the camera picture appears. Hold the barcode of a product in front of it. For practice, tap the pack."), target: pack };
    if (open === "editor" && editing.code) return { part: 1, text: gettext("Name and picture come by themselves for most products. Choose a compartment if you like, then tap “Save and scan on”."), target: "#editor-save" };
    if (open === "editor" && !editing.item) return { part: 1, text: gettext("You can also type everything in. Enter a name and tap “Save and scan on”."), target: "#f-name" };
    if (open) return { part: 1, ...back() };
    return { part: 1, text: gettext("Here you practise with made-up stock. Your own stays as it is. You have bought peas: tap “Store” at the bottom."), target: menu("in") };
  }
  if (!done.taken) {
    if (open === "editor" && editing.item) {
      done.looked = true;
      return { part: 2, text: gettext("Here you change, move or delete an entry. Tap “Cancel” to go on."), target: quit };
    }
    if (open === "scan" && mode === "in") return { part: 1, text: gettext("Stored. You could scan the next thing right away. Tap “Done”."), target: quit };
    if (!open && !done.looked) return { part: 2, text: gettext("This is your list. Tap an entry to see everything about it."), target: "#list .open" };
    if (open === "scan" && mode === "out") return { part: 3, text: gettext("Scan what you take out. Tap the pack again."), target: pack };
    if (open === "picker" && document.querySelector("#picker .take")) return { part: 3, text: gettext("The app knows where it is. Tap the button beside it to take one out."), target: "#picker .take" };
    if (open === "amount") return { part: 3, text: gettext("Choose how much you take and confirm at the top."), target: "#amount-save" };
    if (open) return { part: 3, ...back() };
    return { part: 3, text: gettext("Now cook something with it. Tap “Take out” at the bottom."), target: menu("out") };
  }
  if (open === "view") {
    done.read = done.viewed = true;
    if (!done.changed && $("only-shelf").hidden) return { part: 4, text: gettext("Here you filter by compartment or tag, sort, group and choose which details the list shows. Try it: choose something else under “Group”."), target: "#v-group" };
    if (!done.changed) return { part: 4, text: gettext("Here you filter by compartment or tag, sort, group and choose which details the list shows. Try it: choose a compartment under “Show only”."), target: "#only-shelf" };
    return { part: 4, text: gettext("The list has changed already. “Reset” brings the usual view back. Tap “Done”."), target: quit };
  }
  if (open) return { part: done.read ? 4 : 3, ...back() };
  if (!done.read) return { part: 3, text: gettext("Taken out. If you tapped the wrong thing, “Undo” at the bottom puts it back for a few seconds. Without the product at hand, swipe an entry to the left or tap its amount."), next: true };
  if (!done.viewed) return { part: 4, text: gettext("When the list gets long, filters help. Tap the button next to the search."), target: "#view-open" };
  if ($("only-shelf").value || $("only-tag").value) return { part: 4, text: gettext("Only what matches the filter is shown now. Tap the filter above the list to remove it."), target: "#quick button:last-child" };
  return { text: gettext("That is all you need. Have fun with your stock!"), end: true };
}

function guide() {
  const box = $("guide"), { part, text, target, next, end } = nextStep();
  const dialog = topDialog();
  if (dialog) dialog.querySelector(".top").after(box);
  else document.querySelector("main").prepend(box);
  box.querySelector("small").textContent = part ? fill(gettext("Part %(n)s of 4"), { n: part }) : "";
  if (box.querySelector("p").textContent !== text) box.querySelector("p").textContent = text;
  box.querySelector("button").hidden = !next;
  $("guide-end").hidden = !end;
  $("stock").hidden = Boolean(end);
  if (end) {
    localStorage.setItem("stockmyfood-tutorial", "seen");
    $("toast").hidden = true;
    menu("in").onclick = menu("out").onclick = null; // from here on it is the own stock again
  }
  for (const old of document.querySelectorAll(".try")) old.classList.remove("try");
  const node = typeof target === "string" ? document.querySelector(target) : target;
  if (node) node.classList.add("try");
}

$("guide").querySelector("button").onclick = () => { done.read = true; guide(); scrollTo(0, 0); };
$("view-form").addEventListener("change", () => { done.changed = true; guide(); });
$("view-reset").addEventListener("click", () => { done.changed = true; guide(); });
$("quick").addEventListener("click", () => setTimeout(guide));
const watcher = new MutationObserver(guide);
for (const dialog of document.querySelectorAll("dialog")) watcher.observe(dialog, { attributes: true, attributeFilter: ["open"] });

// "Store" and "Take out" would lead to the own stock.
for (const name of ["in", "out"]) {
  menu(name).onclick = (event) => { event.preventDefault(); location.hash = name; };
}
