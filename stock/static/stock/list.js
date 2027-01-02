"use strict";
// ---------- Categories ----------

// The first match wins. Categories are free text, so words of all languages are looked for.
const KINDS = [
  ["dry", /nudel|pasta|pâtes|\breis\b|\brice\b|\briz\b|getreide|mehl|flour|farine|backzutat|baking|pâtisserie|hülsen|linsen/, ["M12 21V8M12 12c-4 0-5-2-5-5 4 0 5 2 5 5zM12 12c4 0 5-2 5-5-4 0-5 2-5 5zM12 17c-4 0-5-2-5-5 4 0 5 2 5 5zM12 17c4 0 5-2 5-5-4 0-5 2-5 5zM12 7c-2-1-2-3 0-5 2 2 2 4 0 5z"]],
  ["can", /konserve|dosen|eingemacht|canned|preserve|conserve/, ["M6 5v14c0 3 12 3 12 0V5M6 5c0-3 12-3 12 0s-12 3-12 0M6 10c0 3 12 3 12 0M6 15c0 3 12 3 12 0"]],
  ["sauce", /soße|sauce|pesto|fond/, ["M4 9h12c0 6-2 9-6 9s-6-3-6-9zM16 10c3-1 4 0 5-3M7 21h6M8 6c0-2 1-2 1-4M12 6c0-2 1-2 1-4"]],
  ["spice", /gewürz|spice|épice|essig|vinegar|vinaigre|(^|\s)(öle?|oils?|huiles?)(\s|$)/, ["M8 9h8l1 12H7zM9 9V5a3 3 0 0 1 6 0v4M11 5h.01M13 5h.01"]],
  ["morning", /frühstück|breakfast|petit-déjeuner|müsli|cereal|céréale|aufstrich|spread|marmelade|\bjam\b|confiture|honig|honey|\bmiel\b/, ["M3 11h18c0 5-3 9-9 9s-9-4-9-9zM8 7c0-2 2-2 2-4M13 7c0-2 2-2 2-4"]],
  ["sweet", /süß|sweet|sucrerie|snack|schoko|choco|keks|biscuit|knabber/, ["M8 8h8v8H8zM8 10 3 7v10l5-3M16 10l5-3v10l-5-3"]],
  ["drink", /getränk|drink|boisson|saft|juice|\bjus\b|wasser|water|kaffee|coffee|\bcafé|\btee|\btea\b|\bthé|wein|\bwine|\bvin\b|\bbier|\bbeer|bière/, ["M10 2h4v5l2 4v10H8V11l2-4zM8 14h8"]],
  ["house", /haushalt|household|ménager|drogerie|putz|reinig|cleaning|hygien/, ["M9 9h7v12H8V11zM10 9V5h7l2 3M13 5v4"]],
  ["fish", /fisch|fish|poisson|lachs|salmon|saumon|meeres|garnele|shrimp|crevette/, ["M3 12c4-6 11-6 15 0-4 6-11 6-15 0zM18 12l3-4v8zM7.500 11h.01"]],
  ["meal", /fertig|gericht|ready meal|plats|pizza|suppe|soup/, ["M3 7c6-3 12-3 18 0L12 21zM10 10h.01M14 11h.01M12 15h.01"]],
  ["meat", /fleisch|meat|viande|wurst|sausage|saucisse|charcuterie|geflügel|poultry|volaille|hähnchen|chicken|poulet|hack/, ["M14 5c4 0 6 3 6 6 0 5-5 8-9 8-2 0-3 1-4 2l-3-3c1-1 2-2 2-4 0-4 3-9 8-9z", "M12 11a2 2 0 1 0 4 0a2 2 0 1 0-4 0"]],
  ["herb", /kräuter|herb/, ["M12 21V9M12 14c-5 0-6-3-6-6 4 0 6 2 6 6zM12 12c0-4 2-6 6-6 0 4-2 6-6 6zM12 9c-2-2-2-4 0-6 2 2 2 4 0 6z"]],
  ["veg", /gemüse|vegetable|légume|kartoffel|potato|pilz|mushroom|champignon/, ["M5 19c0-9 5-14 14-14 0 9-5 14-14 14zM5 19l8-8"]],
  ["fruit", /obst|fruit|beere|berries|frucht|früchte/, ["M12 8c-6-4-9 2-7 7 2 6 5 6 7 4 2 2 5 2 7-4 2-5-1-11-7-7zM12 8c0-3 1-4 3-5"]],
  ["bread", /back|bread|\bpain|viennoiserie|pastries|brot|bröt|kuchen|cake|gâteau|teig|dough/, ["M4 10c0-7 16-7 16 0 0 2-1 2.500-2 3v7H6v-7c-1-.5-2-1-2-3zM10 9v3M14 9v3"]],
  ["side", /beilage|side dish|accompagnement|kloß|klöße|knödel|spätzle|pommes|fries|frites/, ["M6 10h12l-2 11H8zM8 10V4M12 10V3M16 10V5"]],
  ["cheese", /käse|cheese|fromage|milch|dairy|laitier|joghurt|yog|yaourt/, ["M3 13 15 5c4 0 6 4 6 8v6H3zM3 13h18M8 16h.01M14 16h.01"]],
  ["dessert", /dessert|nachtisch|pudding/, ["M6 8h12l-2 7H8zM12 15v5M8 21h8M8 8c0-5 8-5 8 0"]],
  ["ice", /\beis|\bice\b|glace/, ["M7 11a5 5 0 0 1 10 0M6 11h12l-6 10z"]],
  ["egg", /(^|\s)(eier|eggs?|œufs?|oeufs?)(\s|$)/, ["M12 3c4 0 7 6 7 10.500a7 7 0 0 1-14 0C5 9 8 3 12 3z"]],
  ["other", /^/, ["M4 8l8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9"]],
];
const kindOf = (category) => KINDS.find(([, words]) => words.test(category.toLowerCase()));
const categorySymbol = (category) => symbol(kindOf(category)[2], "kind");

// Without a picture the symbol of the category stands in.
function picture(item) {
  return el("span", { className: "picture" }, item.image
    ? el("img", { src: page.images + item.image, alt: "", loading: "lazy", onerror: ({ target }) => target.replaceWith(categorySymbol(item.category)) }) : categorySymbol(item.category));
}

// ---------- Storage places ----------

// The list, the scanner and the form for new things all start at the place used last on this device.
let storeArea = Number(memory.get("store")) || 0;
let soonOnly = false;
// The app always opens with everything. Storing still starts at the place used last.
let everything = visit.get("list") !== "area";
const ALL = { id: 0, lines: ["M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"] };

function setStoreArea(id) {
  if (storeArea === id) return;
  storeArea = id;
  roundShelf = "";
  memory.set("store", id);
  if (!everything) resetFilters();
  render();
}

function resetFilters() {
  $("only-shelf").value = $("only-tag").value = "";
  soonOnly = false;
}

// 0 is everything.
function showList(id) {
  if (everything === !id && (!id || storeArea === id)) return;
  everything = !id;
  visit.set("list", id ? "area" : "all");
  resetFilters();
  if (id && storeArea !== id) setStoreArea(id);
  else render();
}

// On a phone the app often only sleeps. After a while, coming back counts as opening it again.
let leftAt = 0;
document.addEventListener("visibilitychange", () => {
  if (document.hidden) leftAt = Date.now();
  else if (leftAt && Date.now() - leftAt > 10 * 60000 && !document.querySelector("dialog[open]")) {
    $("search").value = "";
    showList(0);
  }
});

function areaTabs(box, chosen, choose, first = []) {
  const tabs = [...first, ...state.areas], n = tabs.length;
  box.className = `areas${n > 6 ? " many" : n === 3 || n > 4 ? " three" : ""}`;
  box.hidden = state.areas.length < 2;
  box.replaceChildren(...tabs.map((area) => {
    const button = el("button", { type: "button", onclick: () => choose(area.id) },
      symbol(area.lines, area.color), el("span", { textContent: area.id ? area.name : gettext("Everything") }));
    button.setAttribute("aria-pressed", area.id === chosen);
    return button;
  }));
  const pressed = box.querySelector("[aria-pressed=true]");
  if (pressed) box.scrollLeft = pressed.offsetLeft - (box.clientWidth - pressed.offsetWidth) / 2;
}

// ---------- View ----------

// Every storage place remembers its own view, on this device only.
const usualView = () => ({
  group: "category", layout: "images", sort: "old",
  age: everything || isFreezer(storeArea), use_by: true, shelf: true, brand: true, category: false, tags: false, note: true, code: true,
});
let view = {};
const viewKey = () => `view-${everything ? "all" : storeArea}`;
function loadView() {
  view = usualView();
  try {
    for (const [key, value] of Object.entries(JSON.parse(memory.get(viewKey())))) if (key in view) view[key] = value;
  } catch { /* nothing chosen yet */ }
}

function saveView(next) {
  memory.set(viewKey(), JSON.stringify(next));
  render();
}

function fillView() {
  const form = $("view-form"), freezer = !everything && isFreezer(storeArea);
  $("view-title").textContent = fill(gettext("View: %(name)s"), { name: everything ? gettext("Everything") : areaOf(storeArea).name });
  // "Compartment 3" can be in several places, so everything is grouped by place instead.
  for (const [value, offered] of [["shelf", !everything], ["area", everything]]) {
    const option = form.querySelector(`[name=group] [value=${value}]`);
    option.hidden = option.disabled = !offered;
  }
  form.querySelector("[name=sort] [value=old]").textContent = freezer ? gettext("Oldest first") : gettext("What runs out first");
  form.querySelector("[name=group] [value=age]").textContent = freezer ? gettext("By age") : gettext("By best-before date");
  for (const [key, value] of Object.entries(view)) {
    const field = form.elements[key];
    field[field.type === "checkbox" ? "checked" : "value"] = value;
  }
}

$("view-open").onclick = () => { fillView(); openDialog($("view")); };
$("view-form").onsubmit = (event) => event.preventDefault();
$("view-form").onchange = ({ target }) => {
  if (target.name) saveView({ ...view, [target.name]: target.type === "checkbox" ? target.checked : target.value });
  else render();
};
$("view-reset").onclick = () => {
  $("only-shelf").value = $("only-tag").value = "";
  saveView(usualView());
  fillView();
};

const tagsOf = (item) => item.tags.split(",").map((tag) => tag.trim()).filter(Boolean);

function fillFilters(here) {
  const shelves = everything ? [] : [...new Set(here.map((item) => item.shelf).filter(Boolean))].sort(natural);
  const tags = new Map();
  for (const tag of here.flatMap(tagsOf)) {
    const [name, n] = tags.get(tag.toLowerCase()) || [tag, 0];
    tags.set(tag.toLowerCase(), [name, n + 1]);
  }
  const choices = [
    ["only-shelf", gettext("All compartments"), shelves.map((name) => [shelfText(name), name])],
    ["only-tag", gettext("All tags"), [...tags].sort(([a], [b]) => natural(a, b)).map(([key, [name, n]]) => [`${name} (${n})`, key])],
  ];
  for (const [id, all, options] of choices) {
    const chosen = $(id).value;
    $(id).replaceChildren(new Option(all, ""), ...options.map(([text, value]) => new Option(text, value)));
    $(id).value = options.some(([, value]) => value === chosen) ? chosen : "";
    $(id).hidden = !options.length;
  }
  $("only").hidden = !shelves.length && !tags.size;
}

// ---------- What should be used first ----------

function urgentTitles() {
  // Every place has its own limits.
  if (everything) return [gettext("Past the date"), gettext("Runs out soon"), gettext("In the freezer for a long time"), gettext("Age unknown")];
  const { soon } = areaOf(storeArea), days = isFreezer(storeArea) ? 30 : soon;
  const months = (n) => (n === 12 ? gettext("In here for over a year")
    : fill(ngettext("In here for over %(n)s month", "In here for over %(n)s months", n), { n }));
  return [gettext("Past the date"), fill(ngettext("Runs out within %(n)s day", "Runs out within %(n)s days", days), { n: days }),
    months(soon + 3), months(soon), months(soon - 3), gettext("Age unknown")];
}

// The number of the title above, or -1.
function urgency(item) {
  const { soon } = areaOf(item.area), freezer = isFreezer(item.area);
  if (item.use_by) {
    const left = daysBetween(today(), item.use_by);
    return left < 0 ? 0 : left <= (freezer ? 30 : soon) ? 1 : -1;
  }
  if (!freezer) return -1;
  if (item.age === "unknown") return 5;
  const months = storedDays(item) / 30.44;
  return months > soon + 3 ? 2 : months > soon ? 3 : soon > 3 && months >= soon - 3 ? 4 : -1;
}

// ---------- Rows ----------

function takeText(item) {
  if (state.units[item.unit].measured) return gettext("Take");
  return item.quantity < 1 ? gettext("Take the rest") : gettext("Take 1");
}

const brandOf = (item) => (item.brand && !fold(item.name).includes(fold(item.brand)) ? item.brand : "");
const labelOf = (item) => (item.code.startsWith("GT-") ? item.code : "");

// With a button of its own, for the choice after scanning.
// Next to the button for taking out, for what ends up in the bin.
function wasteButton(item, onclick) {
  const button = el("button", { type: "button", className: "waste", onclick }, symbol(BIN));
  button.title = gettext("Throw away");
  button.setAttribute("aria-label", `${gettext("Throw away")}: ${item.name}`);
  return button;
}

// With an action of its own there is nothing to throw away.
function itemRow(item, onTake, action = "") {
  const text = stateText(item);
  const details = [brandOf(item), state.areas.length > 1 && areaOf(item.area).name, shelfText(item.shelf), labelOf(item), item.note];
  const open = el("button", { type: "button", className: "open", onclick: () => openEditor({ item }) }, picture(item),
    el("span", { className: "text" }, el("strong", { textContent: item.name }),
      text ? el("small", {}, el("span", { className: `state ${stateClass(item)}`, textContent: text })) : null,
      el("small", { textContent: details.filter(Boolean).join(" · ") })));
  return el("li", { className: `kind-${kindOf(item.category)[0]}` }, el("div", { className: "item" }, open,
    el("span", { className: "quantity", textContent: amountText(item.quantity, item.unit) }),
    el("span", { className: "takes" },
      el("button", { type: "button", className: "take", textContent: action || takeText(item), onclick: () => onTake(item, false) }),
      action ? null : wasteButton(item, () => onTake(item, true)))));
}

function detailsOf(item, by) {
  const freezer = isFreezer(item.area), urgent = stateClass(item);
  const badge = (text) => el("span", { className: urgent && `state ${urgent}`, textContent: text });
  const parts = [view.brand && brandOf(item), view.category && by !== "category" && item.category,
    everything && by !== "area" && areaOf(item.area).name, view.shelf && by !== "shelf" && shelfText(item.shelf), view.code && labelOf(item),
    view.tags && tagsOf(item).map((tag) => `#${tag}`).join(" "), view.note && item.note];
  if (freezer) {
    // What runs out in the freezer is coloured by its date, not by its age.
    if (view.use_by && item.use_by) parts.push(urgent ? badge(leftText(item)) : fill(gettext("best before %(date)s"), { date: dateText(item.use_by) }));
    if (view.age) parts.push(item.use_by ? ageText(item) : badge(ageText(item)));
  } else {
    if (view.age && !everything) parts.push(ageText(item));
    if (view.use_by && item.use_by) parts.push(badge(leftText(item)));
  }
  return parts.filter(Boolean).flatMap((part, n) => (n ? [" · ", part] : [part]));
}

// Swiping to the left or tapping the amount uncovers the two buttons behind the row.
function listRow(item, by) {
  const amount = amountText(item.quantity, item.unit);
  const open = el("button", { type: "button", className: "open", onclick: () => openEditor({ item }) },
    view.layout === "images" ? picture(item) : null,
    el("span", { className: "text" }, el("strong", { textContent: item.name }), el("small", {}, ...detailsOf(item, by))));
  const quantity = el("button", { type: "button", className: "quantity", textContent: amount });
  quantity.setAttribute("aria-label", fill(gettext("%(name)s, %(amount)s: offer to take it out"), { name: item.name, amount }));
  const front = el("div", { className: "front" }, open, quantity);
  const take = el("button", { type: "button", className: "take", textContent: takeText(item) });
  take.setAttribute("aria-label", `${takeText(item)}: ${item.name}`);
  const waste = wasteButton(item, () => run(true));
  const row = el("li", { className: `entry kind-${kindOf(item.category)[0]}` }, take, waste, front);
  const run = async (wasted = false) => {
    take.disabled = waste.disabled = true;
    await takeOut(item, { wasted });
    take.disabled = waste.disabled = false;
    uncover(null);
  };
  take.onclick = () => run();
  for (const button of [take, waste]) button.onfocus = () => { if (button.matches(":focus-visible")) uncover(row); };
  quantity.onclick = () => uncover(row.classList.contains("open-row") ? null : row);
  swipe(row, front, run);
  return row;
}

function uncover(row) {
  for (const other of $("list").querySelectorAll(".open-row")) if (other !== row) other.classList.remove("open-row");
  if (row) row.classList.add("open-row");
}

const UNCOVERED = 168; // as wide as in stock.css

// A short swipe uncovers the buttons, a long one takes out at once. Up and down still scrolls.
function swipe(row, front, run) {
  let start = null, dx = 0, moved = false;
  front.onpointerdown = (event) => {
    moved = false;
    dx = 0;
    start = event.isPrimary && event.button === 0 ? { x: event.clientX, y: event.clientY, base: row.classList.contains("open-row") ? -UNCOVERED : 0 } : null;
  };
  front.onpointermove = (event) => {
    if (!start) return;
    const x = event.clientX - start.x;
    if (!moved) {
      if (Math.abs(x) < 10 || Math.abs(x) < Math.abs(event.clientY - start.y)) return;
      moved = true;
      front.setPointerCapture(event.pointerId);
      row.classList.add("dragging");
    }
    dx = Math.min(0, Math.max(-row.clientWidth, start.base + x));
    front.style.transform = `translateX(${dx}px)`;
    row.classList.toggle("far", -dx > row.clientWidth * 0.55);
  };
  const end = (taking) => {
    if (!start) return;
    start = null;
    if (!moved) return;
    const far = taking && row.classList.contains("far");
    row.classList.remove("dragging", "far");
    front.style.transform = "";
    uncover(-dx > UNCOVERED / 2 ? row : null);
    if (far) run();
  };
  front.onpointerup = () => end(true);
  front.onpointercancel = () => end(false);
  // The end of a swipe is not a tap.
  front.addEventListener("click", (event) => { if (moved) { event.stopPropagation(); event.preventDefault(); moved = false; } }, true);
}

// ---------- The list ----------

const noArea = () => ($("first-area") ? gettext("Choose first where you keep your food.") : gettext("There is no storage place yet. An owner can create one."));

// Each group is a title with its entries. Entries without the detail come last.
function groupsOf(items, by) {
  const steps = (titles, rank) => titles.map((title, n) => [title, items.filter((item) => rank(item) === n)]).filter(([, list]) => list.length);
  if (!by) return items.length ? [["", items]] : [];
  if (by === "urgent") return steps(urgentTitles(), everything ? (item) => [0, 1, 2, 2, 2, 3][urgency(item)] : urgency);
  if (by === "area") return state.areas.map((area) => [area.name, items.filter((item) => item.area === area.id)]).filter(([, list]) => list.length);
  if (by === "age" && !everything && isFreezer(storeArea)) {
    return steps([gettext("Age unknown"), gettext("Over a year"), gettext("Over 6 months"), gettext("3 to 6 months"), gettext("Under 3 months")], (item) => {
      const days = storedDays(item);
      return item.age === "unknown" ? 0 : days > 365 ? 1 : days > 182 ? 2 : days > 91 ? 3 : 4;
    });
  }
  if (by === "age") {
    const [limits, titles] = !everything && areaOf(storeArea).kind === "fridge"
      ? [[-1, 3, 7, 14], [gettext("Up to 3 days left"), gettext("4 to 7 days left"), gettext("1 to 2 weeks left"), gettext("More than 2 weeks left")]]
      : [[-1, 30, 92, 365], [gettext("Up to 1 month left"), gettext("1 to 3 months left"), gettext("3 to 12 months left"), gettext("More than a year left")]];
    return steps([gettext("Past the date"), ...titles, gettext("Without a best-before date")], (item) => {
      if (!item.use_by) return 5;
      const n = limits.findIndex((limit) => daysBetween(today(), item.use_by) <= limit);
      return n < 0 ? 4 : n;
    });
  }
  const groups = Map.groupBy ? Map.groupBy(items, (item) => item[by]) : new Map();
  if (!Map.groupBy) for (const item of items) groups.set(item[by], [...(groups.get(item[by]) || []), item]);
  return [...groups].sort(([a], [b]) => !a - !b || natural(a, b));
}

function groupHead(title, items, by) {
  const products = new Set(items.map((item) => (item.code && !labelOf(item) ? item.code : item.name.toLowerCase()))).size;
  const text = by === "category" ? title || gettext("No category") : by === "shelf" ? shelfText(title) || gettext("No compartment") : title;
  return el("div", { className: `group${by === "category" ? ` kind-${kindOf(title)[0]}` : ""}` },
    el("h2", {}, by === "category" ? categorySymbol(title) : null, text),
    el("span", { textContent: fill(ngettext("%(n)s product", "%(n)s products", products), { n: products }) }));
}

// A filter stays visible although it is chosen in the view.
function showChosen() {
  const chosen = ["only-shelf", "only-tag"].filter((id) => $(id).value);
  return chosen.map((id) => {
    const text = id === "only-tag" ? `#${$(id).selectedOptions[0].textContent.replace(/ \(\d+\)$/, "")}` : shelfText($(id).value);
    const button = chip(`${text} ✕`, true, () => { $(id).value = ""; render(); });
    button.setAttribute("aria-label", fill(gettext("Remove the filter %(name)s"), { name: text }));
    return button;
  });
}

function summaryText(here) {
  const n = here.reduce((sum, item) => sum + (state.units[item.unit].measured ? 1 : Math.ceil(item.quantity)), 0);
  const soon = here.filter((item) => !isFreezer(item.area) && stateClass(item)).length;
  return [fill(ngettext("%(n)s piece in here", "%(n)s pieces in here", n), { n }),
    fill(ngettext("%(n)s entry", "%(n)s entries", here.length), { n: here.length }),
    soon && fill(ngettext("%(n)s runs out soon or has already", "%(n)s run out soon or have already", soon), { n: soon })].filter(Boolean).join(", ");
}

function showNotices() {
  const n = state.to_buy.length;
  $("shopping").hidden = !n;
  $("shopping").textContent = n === 1 ? fill(gettext("To buy: %(name)s"), { name: state.to_buy[0] })
    : fill(ngettext("To buy: %(n)s thing", "To buy: %(n)s things", n), { n });
  $("share").hidden = !state.share;
  $("share").textContent = fill(ngettext("Share %(n)s new product with Open Food Facts?", "Share %(n)s new products with Open Food Facts?", state.share), { n: state.share });
  $("survey").hidden = !state.survey || !(everything ? state.areas.some((area) => area.kind === "freezer") : isFreezer(storeArea));
  if ($("first-area")) $("first-area").hidden = Boolean(state.areas.length);
}

function render() {
  if (!areaOf(storeArea)) storeArea = state.areas[0]?.id || 0;
  if (state.areas.length < 2) everything = false;
  areaTabs($("areas"), everything ? 0 : storeArea, showList, [ALL]);
  showNotices();
  $("search-row").hidden = !state.areas.length;
  if (!state.areas.length) {
    $("summary").textContent = noArea();
    for (const id of ["quick", "list", "elsewhere", "empty"]) $(id).replaceChildren();
    return;
  }
  loadView();
  const here = state.items.filter((item) => (everything ? areaOf(item.area) : item.area === storeArea)), urgent = here.filter((item) => urgency(item) >= 0);
  fillFilters(here);
  if (!urgent.length) soonOnly = false;
  $("quick").replaceChildren(...(urgent.length
    ? [chip(fill(gettext("Use first (%(n)s)"), { n: urgent.length }), soonOnly, () => { soonOnly = !soonOnly; render(); })] : []), ...showChosen());

  const words = searchWords($("search").value), shelf = $("only-shelf").value, tag = $("only-tag").value;
  const matches = (item) => {
    const text = itemWords(item.name, item.brand, item.category, shelfText(item.shelf), item.note, item.code, ...tagsOf(item).map((t) => `#${t}`));
    return (!shelf || item.shelf === shelf) && (!tag || tagsOf(item).some((t) => t.toLowerCase() === tag)) && words.every((part) => text.some((word) => sameWord(word, part)));
  };
  const byName = (a, b) => natural(a.name, b.name);
  // Over all places the server puts the freezers first, here the date counts.
  const byDate = (a, b) => !a.use_by - !b.use_by || (a.use_by || "").localeCompare(b.use_by || "") || a.stored_on.localeCompare(b.stored_on);
  const order = {
    old: everything && byDate,
    new: (a, b) => (a.age === "unknown") - (b.age === "unknown") || b.stored_on.localeCompare(a.stored_on) || b.id - a.id,
    name: byName,
    category: (a, b) => !a.category - !b.category || natural(a.category, b.category) || byName(a, b),
  }[view.sort];
  const found = (soonOnly ? urgent : here).filter(matches);
  if (soonOnly) found.sort((a, b) => urgency(a) - urgency(b) || (a.use_by || "").localeCompare(b.use_by || ""));
  else if (order) found.sort(order); // the server already sends the oldest first

  $("summary").textContent = here.length ? summaryText(here) : "";
  $("empty").textContent = !here.length ? gettext("Nothing in here yet. Tap “Store” to begin.") : !found.length ? gettext("Nothing found.") : "";
  const by = soonOnly ? "urgent" : view.group;
  $("list").replaceChildren(...groupsOf(found, by).flatMap(([title, items]) => [
    by ? groupHead(title, items, by) : null, el("ul", { className: "entries" }, ...items.map((item) => listRow(item, by)))].filter(Boolean)));

  // The search does not keep quiet about what lies in another place.
  const others = words.length && !everything && !shelf && !tag ? state.areas.filter((area) => area.id !== storeArea) : [];
  $("elsewhere").replaceChildren(...others.map((area) => [area, state.items.filter((item) => item.area === area.id && matches(item)).length])
    .filter(([, n]) => n).map(([area, n]) => el("button", { type: "button", className: "wide", onclick: () => showList(area.id),
      textContent: `${area.name}: ${fill(ngettext("%(n)s match", "%(n)s matches", n), { n })}` })));
}

$("search").oninput = render;
