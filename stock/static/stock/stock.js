"use strict";
async function refresh() {
  try {
    Object.assign(state, await api("state"));
    render();
    showAge();
  } catch (error) {
    toast(error.message);
  }
}

// Without reception the last list is still there to read. Then ask again until it is current.
let again;
function showAge() {
  $("offline").hidden = !savedAt;
  $("used-up").hidden = Boolean(savedAt) || !state.claude.used_up || memory.get("used-up") === today();
  clearTimeout(again);
  if (!savedAt) return;
  const time = new Date(savedAt).toLocaleString(locale, { dateStyle: "short", timeStyle: "short" });
  $("offline").textContent = fill(gettext("No connection. This is the stock as of %(time)s, to read only."), { time });
  again = setTimeout(() => { if (!document.querySelector("dialog[open]")) refresh(); else showAge(); }, 10000);
}

$("used-up-close").onclick = () => {
  memory.set("used-up", today());
  $("used-up").hidden = true;
};

// ---------- Taking out and moving ----------

let amountMode = null; // { item, move, area, shelf, resolve }

async function takeOut(item, { part = false, wasted = false } = {}) {
  let quantity = Math.min(1, item.quantity);
  if (part || state.units[item.unit].measured) {
    ({ quantity, wasted } = await askAmount(item, wasted));
    if (!quantity) return false;
  }
  try {
    const result = await api("take", { id: item.id, quantity, wasted });
    const text = wasted
      ? (result.left ? gettext("%(amount)s %(name)s thrown away, %(left)s left") : gettext("%(amount)s %(name)s thrown away"))
      : (result.left ? gettext("%(amount)s %(name)s taken, %(left)s left") : gettext("%(amount)s %(name)s taken"));
    const putBack = async () => {
      try {
        await api("undo", { withdrawal: result.withdrawal });
        toast(gettext("Put back"));
      } catch (error) {
        toast(error.message);
      }
      await refresh();
    };
    const short = result.short ? ` ${gettext("It is on the shopping list now.")}` : "";
    toast(fill(text, { amount: amountText(quantity, item.unit), name: item.name, left: amountText(result.left, item.unit) }) + (short && `.${short}`),
      [gettext("Undo"), putBack]);
    return true;
  } catch (error) {
    toast(error.message);
    return false;
  } finally {
    await refresh();
  }
}

function openAmount(item, { move = false, wasted = false } = {}) {
  const unit = state.units[item.unit], whole = unit.whole && Number.isInteger(item.quantity);
  const action = move ? gettext("Move") : wasted ? gettext("Throw away") : gettext("Take out");
  $("amount-title").textContent = $("amount-save").textContent = action;
  $("amount-waste").hidden = move || wasted;
  $("amount-error").textContent = "";
  $("amount-text").textContent = fill(gettext("%(name)s, %(amount)s in stock"), { name: item.name, amount: amountText(item.quantity, item.unit) });
  $("amount-label").textContent = gettext("Amount");
  const field = $("a-quantity");
  field.value = showAmount(move || unit.measured ? item.quantity : Math.min(1, item.quantity));
  const parts = unit.measured || whole ? [] : [[0.25, "¼"], [0.5, "½"], [0.75, "¾"]].filter(([n]) => n < item.quantity);
  $("fractions").replaceChildren(...[...parts, [item.quantity, gettext("Everything")]].map(([n, text]) =>
    el("button", { type: "button", textContent: text, onclick: () => { field.value = showAmount(n); } })));
  $("amount-target").hidden = !move;
  openDialog($("amount"));
}

function askAmount(item, wasted) {
  return new Promise((resolve) => {
    amountMode = { item, resolve, wasted };
    openAmount(item, { wasted });
  });
}

function openMove(item) {
  amountMode = { item, move: true, area: item.area, shelf: item.shelf };
  openAmount(item, { move: true });
  showTarget();
}

function showTarget() {
  areaTabs($("target-areas"), amountMode.area, (id) => { amountMode.area = id; amountMode.shelf = ""; showTarget(); });
  $("target-shelf-box").hidden = !shelvesOf(amountMode.area).length;
  shelfChips($("target-shelves"), amountMode.area, amountMode.shelf, (name) => { amountMode.shelf = name; showTarget(); });
}

$("target-scan").onclick = () => openScan("shelf", ({ shelf, area }) => {
  Object.assign(amountMode, { shelf, area });
  showTarget();
});

$("amount-form").onsubmit = async (event) => {
  event.preventDefault();
  const { item, move, area, shelf, resolve, wasted } = amountMode, quantity = parseAmount($("a-quantity").value);
  if (!(quantity > 0) || quantity > item.quantity) {
    $("amount-error").textContent = fill(gettext("Please enter an amount up to %(amount)s."), { amount: amountText(item.quantity, item.unit) });
    return;
  }
  if (!move) {
    amountMode = null;
    closeDialog($("amount"));
    resolve({ quantity, wasted: wasted || event.submitter === $("amount-waste") });
    return;
  }
  try {
    await api("move", { id: item.id, quantity, area, shelf });
    closeDialog($("amount"));
    await refresh();
    toast(fill(gettext("%(name)s is now in %(place)s"), { name: item.name, place: [areaOf(area).name, shelfText(shelf)].filter(Boolean).join(", ") }));
  } catch (error) {
    $("amount-error").textContent = error.message;
  }
};
$("amount").addEventListener("close", () => {
  if (amountMode?.resolve) amountMode.resolve({ quantity: 0 });
  amountMode = null;
});

// ---------- Storing and editing ----------

let editing = {}; // { item, code, area, label }
let roundShelf = ""; // stays for the next piece
let inRound = false;
let roundShares = new Map(); // what Open Food Facts does not know, code and name
let askAge = false; // stays open for the next piece, for putting away a whole freezer

function shelfChips(box, area, chosen, choose) {
  box.replaceChildren(...shelvesOf(area).map((name) => {
    const pressed = name.toLowerCase() === chosen.trim().toLowerCase();
    return chip(shelfText(name), pressed, () => choose(pressed ? "" : name)); // a second tap clears it
  }));
}

function setLabel(value) {
  editing.label = value;
  drawDate();
  for (const button of $("label-box").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", button.dataset.label === value);
  }
}

// The value is what the server knows, see ESTIMATES in services.py.
const ages = () => [["0-1", gettext("Under 1 month")], ["1-3", gettext("1 to 3 months")], ["3-6", gettext("3 to 6 months")],
  ["6+", gettext("Over 6 months")], ["unknown", gettext("Don’t know")]];

// During the first stocktaking the age of frozen food is always asked for.
const needsAge = () => state.survey && !editing.item && isFreezer(editing.area);
const usualDay = () => (needsAge() || editing.item?.age ? "" : editing.item?.stored_on || today());

function showAges() {
  const form = $("editor-form").elements, freezer = isFreezer(editing.area), shown = askAge || needsAge();
  $(shown ? "stored-front" : "stored-back").append($("stored-box"));
  $("age-ask").hidden = shown;
  $("age-box").hidden = !shown;
  $("age-title").textContent = freezer ? gettext("How long has it been frozen?") : gettext("How long has it been there?");
  const before = editing.item?.age ? ` (${stateText(editing.item)})` : "";
  $("stored-label").textContent = (shown ? gettext("Or the exact date") : freezer ? gettext("Frozen on") : gettext("Stored on")) + (before.length > 3 ? before : "");
  storedOn.show();
  $("ages").replaceChildren(...ages().map(([value, text]) => chip(text, form.age.value === value, () => {
    form.age.value = form.age.value === value ? "" : value; // a second tap clears it
    storedOn.clear();
    form.stored_on.value = form.age.value ? "" : usualDay();
    showAges();
  })));
}

const favoriteOf = (item) => state.favorites.find((favorite) => favorite.area === item.area && favorite.name === item.name
  && favorite.code === (item.code.startsWith("GT-") ? "" : item.code));

function offerFavorite() {
  const { item, favorite } = editing;
  $("editor-favorite").hidden = !item && !favorite;
  $("editor-favorite").textContent = favorite || (item && favoriteOf(item)) ? gettext("Remove from favorites") : gettext("Remember as favorite");
}

// One line says where things go, "Change" opens the choice.
function showPlace(button, area) {
  button.querySelector("span").replaceChildren(el("strong", { textContent: areaOf(area)?.name || "" }));
}

function unfold(button, box, open) {
  $(button).setAttribute("aria-expanded", open);
  $(box).hidden = !open;
}
for (const [button, box] of [["scan-place", "scan-where"], ["editor-place", "editor-where"]]) {
  $(button).onclick = () => unfold(button, box, $(box).hidden);
}

// The name as a heading. A tap on it makes it a field.
function drawName() {
  const form = $("editor-form").elements, shown = !editing.naming && form.name.value.trim();
  $("product-name").hidden = !shown;
  $("name-box").hidden = Boolean(shown);
  $("product-name").querySelector("strong").textContent = form.name.value;
  $("product-name").querySelector("small").textContent = [form.brand.value, form.category.value].filter(Boolean).join(" · ");
}

function editName() {
  editing.naming = true;
  drawName();
  $("f-name").focus();
}

// The compartments are always in sight, so that nobody forgets them. Choosing one stays optional.
function offerShelves(box, button, input, area, chosen, isTyping, choose) {
  const typed = chosen.trim().toLowerCase();
  const isNew = isTyping || Boolean(typed && !shelvesOf(area).some((name) => name.toLowerCase() === typed));
  shelfChips(box, area, chosen, choose);
  box.append(button);
  button.hidden = isNew;
  input.hidden = !isNew;
}

const shelfNew = $("shelf-new");
function showShelves() {
  const { shelf } = $("editor-form").elements;
  offerShelves($("editor-shelves"), shelfNew, shelf, editing.area, shelf.value, editing.newShelf,
    (name) => { shelf.value = name; editing.newShelf = false; showShelves(); });
}
shelfNew.onclick = () => {
  const { shelf } = $("editor-form").elements;
  shelf.value = "";
  editing.newShelf = true;
  showShelves();
  shelf.focus();
};

function fitEditor() {
  const { area, item } = editing, form = $("editor-form").elements;
  areaTabs($("editor-areas"), area, (id) => {
    const untouched = !form.age.value && form.stored_on.value === usualDay();
    editing.area = id;
    form.shelf.value = "";
    editing.newShelf = false;
    if (untouched) form.stored_on.value = usualDay();
    fitEditor();
  });
  showShelves();
  showPlace($("editor-place"), area);
  showAges();
  drawDate();
}

function openEditor({ item = null, product = null, favorite = null, code = "", hint = "", shoot = false }) {
  const form = $("editor-form"), source = item || favorite || product || {};
  editing = { item, code: item ? item.code : code, area: item ? item.area : storeArea, favorite, naming: !source.name };
  // What the household or this device has settled is not for the AI to change.
  editing.unitChosen = Boolean(item || source.unit || memory.get("usual-unit"));
  form.reset();
  // A photo may replace what came from the last answer, but nothing typed in.
  editing.prefill = item ? {} : { name: source.name, brand: source.brand, category: source.category, tags: source.tags };
  for (const key of ["name", "brand", "category", "tags", "note", "use_by"]) form.elements[key].value = source[key] || "";
  form.elements.unit.value = source.unit || memory.get("usual-unit") || memory.get("unit") || "piece";
  if (state.units[form.elements.unit.value].measured && !item && !favorite) form.elements.quantity.value = "";
  else form.elements.quantity.value = showAmount((item || favorite)?.quantity || 1);
  form.elements.shelf.value = item ? item.shelf : roundShelf;
  // An estimated date stays empty, so that it does not look exact.
  form.elements.stored_on.value = usualDay();
  form.elements.age.value = "";
  if (item) askAge = Boolean(item.age);
  offerFavorite();
  $("categories").replaceChildren(...state.categories.map((value) => el("option", { value })));
  $("editor-title").textContent = item ? gettext("Edit") : code.startsWith("GT-") ? fill(gettext("Label %(code)s"), { code }) : gettext("Store");
  $("editor-save").textContent = item ? gettext("Save") : gettext("Save and scan on");
  showHint(hint);
  $("editor-hint").hidden = !hint;
  $("editor-actions").hidden = $("editor-delete").hidden = !item;
  $("editor-part").hidden = Boolean(item) && state.units[item.unit].whole && item.quantity <= 1;
  $("editor-delete").textContent = gettext("Delete entry");
  showImage(source.image ? page.images + source.image : "");
  $("claude-note").hidden = $("date-note").hidden = true;
  if ($("photo-setup")) $("photo-setup").hidden = Boolean(item || source.name || !editing.code || state.claude.enabled);
  drawName();
  offerClaude();
  unfold("editor-place", "editor-where", false);
  editing.newShelf = false;
  const isFixed = Boolean(item) || state.areas.length < 2; // "Move" is there for an entry
  $("editor-place").disabled = isFixed;
  $("editor-place").querySelector("b").hidden = isFixed;
  $("label-box").hidden = Boolean(editing.code);
  // Only a barcode says that the next one is the same product.
  const rule = state.shopping.find((product) => product.code === editing.code);
  const isPackaged = Boolean(editing.code) && !editing.code.startsWith("GT-");
  $("minimum-box").hidden = form.elements.minimum.disabled = !isPackaged;
  form.elements.minimum.value = rule ? showAmount(rule.minimum) : "";
  setLabel(!item && !editing.code && memory.get("label") === "scan" ? "scan" : "");
  $("editor-error").textContent = "";
  form.querySelector("details").open = Boolean(item && item.note);
  fitEditor();
  openDialog($("editor"));
  if (shoot) openShoot(photoSlots(), hint);
  else if (!source.name && $("top-photo").hidden) form.elements.name.focus(); // the keyboard would cover the button
}

// Dates are typed, the calendar is one more button. The date field behind it holds the value.
const monthFirst = dateText("2027-12-31").startsWith("12"), mark = dateText("2027-12-31")[2];

// The digits in groups: 24.12.2027, or 12.2027 where the second number can only be a year.
function dateGroups(text) {
  const digits = text.split(/\D+/).map((part, i, all) => (i < all.length - 1 && part.length === 1 ? `0${part}` : part)).join("");
  const first = digits.slice(0, 2), second = digits.slice(2, 4), rest = digits.slice(4, 8);
  return second.length === 2 && Number(second) > (monthFirst ? 31 : 12) ? [first, digits.slice(2, 6)] : [first, second, rest];
}

// Packages often show only the month. Then its last day counts for the best-before date and its first for storing.
function readTyped(text, isEnd) {
  const [first, second, rest] = dateGroups(text), isShort = !rest;
  if (isShort && !monthFirst && Number(second) <= 12) return "";
  const [day, month, year] = isShort ? ["", first, second] : monthFirst ? [second, first, rest] : [first, second, rest];
  if (month.length !== 2 || ![2, 4].includes(year.length)) return "";
  const full = year.length === 2 ? 2000 + Number(year) : Number(year);
  const date = new Date(Date.UTC(full, isShort && isEnd ? month : month - 1, isShort ? Number(!isEnd) : day));
  const isReal = month >= 1 && month <= 12 && full >= 2000 && full < 2100 && (isShort || date.getUTCDate() === Number(day));
  return isReal ? date.toISOString().slice(0, 10) : "";
}

function typedDate(id, redraw) {
  const field = $(id), text = $(`${id}-text`), error = text.parentElement.nextElementSibling;
  const read = () => readTyped(text.value, id === "f-use-by");
  // Anything that cannot be read stays as it is.
  const show = () => {
    if (field.value) text.value = dateText(field.value);
    else if (read()) text.value = "";
    if (field.value || !text.value) error.hidden = true;
  };
  text.addEventListener("input", (event) => {
    const isAtEnd = text.selectionStart === text.value.length;
    if (isAtEnd && !event.inputType?.startsWith("delete")) {
      const groups = dateGroups(text.value), next = groups.findIndex((group) => group.length < 2);
      text.value = groups.slice(0, next < 0 ? 3 : next + 1).join(mark);
    }
    field.value = read();
    error.hidden = true;
    if (id === "f-use-by") editing.typing = true;
  });
  // Redrawing moves what is below, so the tap that left the field has to arrive first.
  text.addEventListener("change", () => setTimeout(() => {
    if (document.activeElement === text) return;
    show();
    check();
    redraw();
  }, 250));
  field.addEventListener("click", () => { try { field.showPicker(); } catch { /* opens by itself */ } });
  field.addEventListener("change", () => { text.value = ""; show(); redraw(); });
  const check = () => {
    error.hidden = !text.value || Boolean(field.value);
    error.textContent = error.hidden ? "" : monthFirst ? gettext("This date cannot be read. Type 12/24/27, or 12/27 for the month.") : gettext("This date cannot be read. Type 24.12.27, or 12.27 for the month.");
    return error.hidden;
  };
  return { text, check, show: () => { if (document.activeElement !== text) show(); }, clear: () => { field.value = text.value = ""; error.hidden = true; } };
}
const useBy = typedDate("f-use-by", () => drawDate());
const storedOn = typedDate("f-stored", () => { $("editor-form").elements.age.value = ""; showAges(); });

// For homemade and frozen food the day of storing counts, unless somebody wants to be asked there too.
function asksDate() {
  const { item, code, label, area } = editing, wish = memory.get("ask-date");
  const isHomemade = Boolean(label) || code.startsWith("GT-");
  return !item && !isHomemade && wish !== "never" && (wish === "all" || !isFreezer(area));
}
const wantsDate = () => asksDate() && !editing.undated && !$("f-use-by").value;

// The date has three answers. Saving without one turns the box orange.
function drawDate() {
  const { undated, dateless, typing } = editing, field = $("f-use-by"), isUrgent = Boolean(editing.urgent) && wantsDate();
  const left = state.claude.enabled && state.claude.left, open = !field.value && !undated;
  $("date-box").classList.toggle("signal", isUrgent);
  $("date-state").textContent = field.value ? "" : undated ? gettext("without a date") : asksDate() ? gettext("still missing") : gettext("optional");
  useBy.show();
  $("date-field").hidden = !field.value && !typing;
  $("date-type").hidden = !$("date-field").hidden;
  $("date-read").hidden = !left || Boolean(field.value) || Boolean(editing.looking);
  $("date-none").hidden = !asksDate() || Boolean(field.value);
  $("date-none").textContent = isUrgent ? gettext("Store without a date") : gettext("Without");
  $("date-none").setAttribute("aria-pressed", Boolean(undated));
  const parts = [];
  if (open && dateless) parts.push(dateless === 2 ? gettext("The AI could not read a best-before date in either photo.") : gettext("The AI found no best-before date in the photo."));
  else if (isUrgent) parts.push(gettext("There is no best-before date yet."));
  if (parts.length && page.remote && (left || state.claude.used_up)) {
    parts.push(!left ? gettext("Reading it from a photo works again tomorrow. The AI requests for today are used up.")
      : fill(ngettext("A photo is one more AI request, %(n)s is left today.", "A photo is one more AI request, %(n)s are left today.", left), { n: left }));
  }
  $("date-ask").hidden = !parts.length;
  $("date-ask").textContent = parts.join(" ");
}

async function save() {
  const { item, code, area, label } = editing, form = $("editor-form");
  const { photo, noPhoto, seen } = editing;
  const data = { ...Object.fromEntries(new FormData(form)), area, code, photo, no_photo: noPhoto, ai_seen: seen };
  $("editor-error").textContent = "";
  if (!data.name.trim()) {
    $("editor-error").textContent = gettext("Please enter a name.");
    editName();
    return;
  }
  if (!(parseAmount(data.quantity) > 0)) {
    $("editor-error").textContent = gettext("Please enter an amount.");
    form.elements.quantity.focus();
    return;
  }
  const unclear = [useBy, storedOn].find((entry) => !entry.check());
  if (unclear) {
    if (unclear === storedOn) $("stored-box").closest("details")?.setAttribute("open", "");
    unclear.text.focus();
    return;
  }
  if (needsAge() && !data.age && !data.stored_on) {
    $("editor-error").textContent = gettext("Please tap the age or enter a date.");
    $("age-box").scrollIntoView({ block: "center" });
    return;
  }
  if (wantsDate()) {
    editing.urgent = true;
    drawDate();
    $("date-box").scrollIntoView({ block: "center" });
    ($("date-type").hidden ? useBy.text : $("date-type")).focus({ preventScroll: true });
    return;
  }
  if (label === "scan") { // the label comes last and saves without another tap
    openScan("label", (scanned) => { editing.label = scanned; save(); });
    return;
  }
  $("editor-save").disabled = true;
  try {
    const result = await api(item ? "edit" : "add", { ...data, label, id: item?.id, favorite: editing.favorite?.id });
    if (!item) {
      if (!code) memory.set("label", label.startsWith("GT-") ? "scan" : label);
      if (!state.units[data.unit].measured && !editing.unitFromAi) memory.set("unit", data.unit);
      setStoreArea(area);
    }
    await refresh();
    closeDialog($("editor"));
    const saved = label ? fill(gettext("Saved with label %(code)s"), { code: result.code }) : gettext("Saved");
    if (item) {
      toast(saved);
      return;
    }
    const typed = data.shelf.trim().toLowerCase();
    roundShelf = shelvesOf(area).find((name) => name.toLowerCase() === typed) || "";
    const text = fill(gettext("%(amount)s %(name)s stored"), { amount: amountText(parseAmount(data.quantity), data.unit), name: data.name });
    if (result.share) roundShares.set(result.share, data.name.trim());
    nextRound(label ? `${text}, ${result.code}` : text);
  } catch (error) {
    if (label.startsWith("GT-")) setLabel("scan");
    $("editor-error").textContent = error.message;
  } finally {
    $("editor-save").disabled = false;
  }
}

$("editor-form").onsubmit = (event) => { event.preventDefault(); save(); };
$("date-type").onclick = () => {
  Object.assign(editing, { typing: true, undated: false });
  drawDate();
  useBy.text.focus();
};
$("date-read").onclick = () => openShoot(["date"]);
$("date-none").onclick = () => {
  const isUrgent = $("date-box").classList.contains("signal");
  Object.assign(editing, { undated: !editing.undated, typing: false });
  useBy.clear();
  drawDate();
  if (isUrgent) save();
};
$("product-name").onclick = editName;
$("f-name").addEventListener("input", () => { editing.naming = true; offerClaude(); });
for (const key of ["brand", "category"]) $("editor-form").elements[key].addEventListener("input", drawName);
$("editor-form").elements.shelf.oninput = showShelves;
$("age-ask").onclick = () => { askAge = true; showAges(); $("stored-box").scrollIntoView({ block: "center" }); };
$("editor-favorite").onclick = async () => {
  const { item, favorite } = editing, old = favorite || favoriteOf(item);
  try {
    if (old) await api("favorite/remove", { id: old.id });
    else await api("favorite", { id: item.id });
    editing.favorite = null;
    await refresh();
    offerFavorite();
    toast(old ? gettext("No longer a favorite") : gettext("Remembered. You find it under “Store”."));
  } catch (error) {
    $("editor-error").textContent = error.message;
  }
};
$("editor-form").elements.unit.onchange = (event) => {
  const field = $("editor-form").elements.quantity;
  Object.assign(editing, { unitChosen: true, unitFromAi: false });
  if (!editing.item && state.units[event.target.value].measured && field.value === "1") field.value = ""; // 1 g makes no sense
};
for (const button of $("label-box").querySelectorAll("button")) button.onclick = () => setLabel(button.dataset.label);
$("editor-part").onclick = () => { const { item } = editing; closeDialog($("editor")); takeOut(item, { part: true }); };
$("editor-move").onclick = () => { const { item } = editing; closeDialog($("editor")); openMove(item); };
$("editor-delete").onclick = async () => {
  const button = $("editor-delete"), sure = gettext("Really delete?");
  if (button.textContent !== sure) {
    button.textContent = sure;
    return;
  }
  try {
    await api("delete", { id: editing.item.id });
    closeDialog($("editor"));
    toast(gettext("Entry deleted"));
    await refresh();
  } catch (error) {
    $("editor-error").textContent = error.message;
  }
};

for (const button of document.querySelectorAll("[data-step]")) {
  button.onclick = () => {
    const form = button.closest("form"), field = form.elements.quantity;
    const unit = state.units[form.elements.unit ? form.elements.unit.value : amountMode.item.unit];
    const value = (parseAmount(field.value) || 0) + Number(button.dataset.step) * unit.step;
    field.value = showAmount(Math.max(unit.step, Math.round(value * 1000) / 1000));
  };
}

// ---------- Pictures and Claude ----------

const limitText = () => fill(gettext("“Photo with AI” works again tomorrow. All %(n)s requests for today are used up."), { n: state.claude.limit });
const sentence = (text) => (/[.?!]$/.test(text) ? text : `${text}.`);
// In a box while there is nothing else to see, later as small text.
function showHint(...content) {
  $("editor-hint").hidden = false;
  $("editor-hint").className = $("f-name").value ? "muted" : "message";
  $("editor-hint").replaceChildren(...content);
}

function showImage(source) {
  $("editor-image").hidden = $("photo-other").hidden = $("photo-remove").hidden = !source;
  $("picture-add").hidden = Boolean(source);
  if (source) $("editor-image").querySelector("img").src = source;
}

function hasGaps(item) {
  return !item.category || !item.tags || (!item.brand && item.code && !item.code.startsWith("GT-"));
}

function offerClaude() {
  const { item } = editing, wanted = state.claude.enabled && !editing.looking && (!item || hasGaps(item));
  const isEmpty = !item && !$("f-name").value.trim();
  $("top-photo").hidden = !wanted || !state.claude.left || !isEmpty;
  $("claude-photo").hidden = !wanted || !state.claude.left || isEmpty;
  $("claude-limit").hidden = !wanted || state.claude.left > 0 || !isEmpty;
  $("claude-limit").textContent = limitText();
  drawDate();
}

// Large for Claude, small as the picture in the list.
async function shrinkPhoto(file) {
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const resize = (edge, quality) => {
      const scale = Math.min(1, edge / Math.max(image.naturalWidth, image.naturalHeight));
      const canvas = el("canvas", { width: Math.round(image.naturalWidth * scale), height: Math.round(image.naturalHeight * scale) });
      const context = canvas.getContext("2d");
      context.imageSmoothingQuality = "high";
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL("image/jpeg", quality).split(",")[1];
    };
    return { large: resize(1568, 0.85), small: resize(800, 0.75) };
  } catch {
    throw new Error(gettext("The photo could not be read."));
  } finally {
    URL.revokeObjectURL(url);
  }
}

function usePhoto(context, small) {
  Object.assign(context, { photo: small, noPhoto: false });
  showImage(`data:image/jpeg;base64,${small}`);
}

const isOpen = (context) => $("editor").open && context === editing;

function useUnit(unit) {
  const field = $("editor-form").elements.unit;
  if (!unit || editing.unitChosen || state.units[field.value].measured || field.value === unit) return;
  field.value = unit;
  editing.unitFromAi = true;
}

// ---------- Photos for the AI ----------

// The date is often on another side. Both photos go along in one request.
let shooting = null; // { slots, slot, front, reason, context }
const shootCamera = new Camera($("shoot-video"));
const photoSlots = () => (wantsDate() ? ["front", "date"] : ["front"]);

function offerLight(track, button) {
  button.hidden = !track.getCapabilities?.().torch;
  let on = false;
  button.onclick = () => track.applyConstraints({ advanced: [{ torch: (on = !on) }] }).catch(() => {});
}

function drawShoot() {
  const { slots, slot, front, reason } = shooting, isPair = slots.length > 1;
  for (const name of ["front", "date"]) {
    $(`slot-${name}`).hidden = !isPair;
    $(`slot-${name}`).setAttribute("aria-current", name === slot);
  }
  $("slot-front").querySelector("i").style.backgroundImage = front ? `url(data:image/jpeg;base64,${front.small})` : "";
  $("slot-date").disabled = !front;
  $("shoot-message").textContent = slot === "date"
    ? (isPair ? gettext("Now the best-before date. It is often on the back or on the lid.") : gettext("Go close to the best-before date."))
    : [reason, isPair ? gettext("Take a photo of the front, then of the date. The AI fills in the rest.") : gettext("Take a photo of the product. The AI fills in the rest.")].filter(Boolean).join(" ");
  $("shoot-type").hidden = !shooting.isFirst;
  $("shoot-enough").hidden = !isPair || !front;
  $("shoot-note").textContent = !page.remote ? gettext("The photos stay at home.")
    : isPair ? gettext("The photos are sent to an AI service, both in one request.") : gettext("The photo is sent to an AI service.");
}

async function openShoot(slots, reason = null) {
  // With a reason, even an empty one, it comes before the form.
  const now = shooting = { slots, slot: slots[0], front: null, reason, isFirst: reason !== null, context: editing };
  $("shutter").hidden = $("shoot-camera").hidden = false;
  $("shutter").disabled = true;
  $("shoot-file-label").hidden = $("shoot-torch").hidden = true;
  drawShoot();
  openDialog($("shoot"));
  try {
    const track = await shootCamera.start(2560, 1440); // small print needs more than a barcode
    if (!track) return;
    offerLight(track, $("shoot-torch"));
    $("shutter").disabled = false;
  } catch {
    if (shooting !== now) return;
    $("shutter").hidden = $("shoot-camera").hidden = true; // the camera app takes over
    $("shoot-file-label").hidden = false;
  }
}

function closeShoot() {
  shooting = null;
  shootCamera.stop();
  if ($("shoot").open) closeDialog($("shoot"));
}

async function shot(file) {
  const now = shooting, { context, slots } = now;
  let photo;
  try {
    photo = await shrinkPhoto(file);
  } catch (error) {
    if (shooting === now) $("shoot-message").textContent = error.message;
    return;
  }
  if (shooting !== now || !isOpen(context)) return;
  if (now.slot === "date") {
    closeShoot();
    if (now.front) recognize(now.front, photo);
    else readDate(photo);
    return;
  }
  now.front = photo;
  usePhoto(context, photo.small);
  if (slots.includes("date")) {
    now.slot = "date";
    drawShoot();
  } else {
    closeShoot();
    recognize(photo);
  }
}

$("shutter").onclick = async () => {
  $("shutter").disabled = true; // a double tap would take both photos
  if (navigator.vibrate) navigator.vibrate(40);
  const now = shooting, file = await shootCamera.photo();
  if (file && shooting === now) await shot(file);
  setTimeout(() => { $("shutter").disabled = false; }, 400);
};
onPhoto("shoot-file", shot);
$("slot-front").onclick = () => { shooting.slot = "front"; drawShoot(); };
$("slot-date").onclick = () => { shooting.slot = "date"; drawShoot(); };
$("shoot-enough").onclick = () => { const { front } = shooting; closeShoot(); recognize(front); };
$("shoot-type").onclick = () => { closeShoot(); editName(); };
$("shoot-close").onclick = () => {
  const { isFirst } = shooting;
  closeShoot();
  if (isFirst) $("editor").querySelector("[data-close]").click();
};
$("shoot").addEventListener("close", closeShoot);
$("top-photo").onclick = $("claude-photo").onclick = () => openShoot(photoSlots());

// The form is open right away. Everything else can be filled in while Claude looks at the photos.
async function recognize(photo, second = null) {
  const context = editing, form = $("editor-form").elements, before = form.use_by.value;
  $("editor-error").textContent = "";
  $("claude-note").hidden = $("date-note").hidden = true;
  Object.assign(context, { looking: true, dateless: 0 });
  offerClaude();
  showHint(...waiting(second ? gettext("The AI is looking at both photos …") : gettext("The AI is looking at the photo …")));
  try {
    const { product, date } = await askClaude("recognize", { photo: photo.large, date_photo: second?.large, area: context.area, code: context.code });
    if (!isOpen(context)) return;
    if (date) foundDate(date, before);
    context.dateless = date ? 0 : second ? 2 : 1; // how many photos show none
    if (!product) {
      showHint(gettext("The AI could not recognise the product in the photo. Enter the name yourself or try another photo."));
      return;
    }
    for (const key of ["name", "brand", "category", "tags"]) {
      if (!form[key].value || form[key].value === context.prefill[key]) form[key].value = product[key];
    }
    Object.assign(context, { prefill: product, seen: true, naming: document.activeElement === form.name });
    drawName();
    useUnit(product.unit);
    showHint(gettext("Recognised by the AI. Please check briefly, then save."));
  } catch (error) {
    if (isOpen(context)) showHint(`${sentence(error.message)} ${gettext("Enter the name yourself.")}`);
  } finally {
    context.looking = false;
    await refresh();
    if (isOpen(context)) offerClaude();
  }
}

// After a scan Claude adds what is missing. Saving works at any time, then the server adds it.
async function suggest() {
  const context = editing, form = $("editor-form").elements, note = $("claude-note");
  const labels = { brand: gettext("Brand"), category: gettext("Category"), tags: gettext("Tags") }, keys = Object.keys(labels);
  if (keys.every((key) => form[key].value)) return;
  const open = () => isOpen(context) && !context.seen;
  note.hidden = false;
  note.replaceChildren(...waiting(gettext("The AI is adding brand, category and tags …")));
  try {
    const known = Object.fromEntries(["name", ...keys].map((key) => [key, form[key].value]));
    const { product } = await askClaude("suggest", { ...known, code: context.code });
    if (!open()) return;
    if (!product) {
      note.textContent = gettext("The AI adds nothing more by itself today. The rest of the daily limit is kept for your photos.");
      return;
    }
    const added = keys.filter((key) => !form[key].value && product[key]);
    for (const key of added) form[key].value = context.prefill[key] = product[key];
    context.seen = true;
    drawName();
    useUnit(product.unit);
    note.hidden = !added.length;
    note.textContent = fill(gettext("Added by the AI: %(list)s"), { list: added.map((key) => labels[key]).join(", ") });
  } catch (error) {
    if (open()) note.textContent = `${sentence(error.message)} ${gettext("You can store it anyway.")}`;
  }
}

function onPhoto(input, use) {
  $(input).onchange = (event) => {
    const [file] = event.target.files;
    event.target.value = "";
    if (file) use(file);
  };
}

const sayDate = (...parts) => { $("date-note").hidden = false; $("date-note").replaceChildren(...parts); };

// The date is filled in, but only saved with the rest of the form. Nothing typed in is replaced.
function foundDate(date, before) {
  const field = $("f-use-by");
  if (field.value !== before || (!before && useBy.text.value) || (before && before !== date)) sayDate(fill(gettext("In the photo it says %(date)s."), { date: dateText(date) }));
  else {
    field.value = date;
    drawDate();
    sayDate(fill(gettext("Read from the photo: %(date)s. Please compare it with the package, then save."), { date: dateText(date) }));
  }
}

async function readDate({ large }) {
  const context = editing, before = $("f-use-by").value, say = sayDate;
  say(...waiting(gettext("The AI is reading the date …")));
  $("date-note").scrollIntoView({ block: "center" });
  context.looking = true;
  offerClaude();
  try {
    const { date } = await askClaude("date", { photo: large });
    if (!isOpen(context)) return;
    if (!date) say(gettext("No date could be read. Go closer and try again, or enter it yourself."));
    else foundDate(date, before);
  } catch (error) {
    if (isOpen(context)) say(error.message);
  } finally {
    context.looking = false;
    await refresh();
    if (isOpen(context)) offerClaude();
  }
}

onPhoto("own-photo", async (file) => {
  const context = editing;
  $("editor-error").textContent = "";
  try {
    const { small } = await shrinkPhoto(file);
    if (isOpen(context)) usePhoto(context, small);
  } catch (error) {
    $("editor-error").textContent = error.message;
  }
});
$("editor-image").onclick = () => {
  const picture = $("viewer").querySelector("img");
  picture.src = $("editor-image").querySelector("img").src;
  $("viewer-title").textContent = $("editor-form").elements.name.value.trim() || gettext("Picture");
  openDialog($("viewer"));
};
$("viewer").querySelector("img").onclick = () => closeDialog($("viewer"));
$("photo-other").onclick = () => $("own-photo").click();
$("photo-remove").onclick = () => { Object.assign(editing, { photo: "", noPhoto: true }); showImage(""); };

// ---------- Scanning ----------

let scanHint = 0;
let mode = "in"; // in, out, move, shelf (looking for a compartment) or label (looking for a free label)
let onFound = null;
let busy = false;

const scanner = new Scanner({
  video: $("video"),
  wasm: $("scan").dataset.wasm,
  onCode: handleCode,
  onRepeat: () => say(gettext("Just stored. For one more, take it away briefly and hold it up again.")),
});

// The scanner reads in every direction. The frame shows how to hold the phone, such as for a bottle.
function turnFrame(isUpright) {
  $("frame").classList.toggle("upright", isUpright);
  $("turn").setAttribute("aria-pressed", isUpright);
}
turnFrame(memory.get("frame") === "upright");
$("turn").onclick = () => {
  const isUpright = !$("frame").classList.contains("upright");
  memory.set("frame", isUpright ? "upright" : "flat");
  turnFrame(isUpright);
};

const say = (text) => { $("scan-message").textContent = text; };

function showScanTarget() {
  areaTabs($("scan-areas"), storeArea, (id) => { setStoreArea(id); showScanTarget(); });
  const favorites = state.favorites.filter((favorite) => !favorite.area || favorite.area === storeArea);
  $("scan-favorites").hidden = mode !== "in" || !favorites.length;
  $("favorites").replaceChildren(...favorites.map((favorite) => el("button", { type: "button", textContent: favorite.name, onclick: () => {
    closeScan();
    openEditor({ favorite, code: favorite.code });
  } })));
  const isFixed = state.areas.length < 2;
  $("scan-place").disabled = isFixed;
  $("scan-place").querySelector("b").hidden = isFixed;
  showPlace($("scan-place"), storeArea);
  $("scan-shelf").value = roundShelf;
  showRoundShelves();
}

// The compartment for everything that is scanned now, until "Done" or another choice.
const scanShelfNew = $("scan-shelf-new");
function showRoundShelves(isTyping = false) {
  const box = $("scan-shelves");
  offerShelves(box, scanShelfNew, $("scan-shelf"), storeArea, roundShelf, isTyping, (name) => { roundShelf = name; showScanTarget(); });
  const pressed = box.querySelector("[aria-pressed=true]");
  if (pressed) box.scrollLeft = pressed.offsetLeft - box.offsetLeft - (box.clientWidth - pressed.offsetWidth) / 2;
}
scanShelfNew.onclick = () => {
  roundShelf = $("scan-shelf").value = "";
  showRoundShelves(true);
  $("scan-shelf").focus();
};
$("scan-shelf").oninput = () => { roundShelf = $("scan-shelf").value; };
$("scan-shelf").onchange = showScanTarget;
$("scan-shelf").onkeydown = (event) => { if (event.key === "Enter") event.target.blur(); };

// Favorites, the number and typing it in. Without a camera they are needed right away.
const showOther = (open) => unfold("scan-no-code", "scan-other", open);

async function openScan(which, then = null) {
  mode = which;
  onFound = then;
  if (mode === "in" && !state.areas.length) {
    toast(noArea());
    return;
  }
  $("scan-title").textContent = { in: gettext("Store"), out: gettext("Take out"), move: gettext("Move"), shelf: gettext("Scan compartment"), label: gettext("Scan label") }[mode];
  $("scan-close").textContent = mode === "in" && inRound ? gettext("Done") : gettext("Close");
  $("scan-done").hidden = !(mode === "in" && inRound);
  $("scan-target").hidden = $("scan-ways").hidden = $("scan-type").hidden = mode !== "in";
  $("scan-no-label").hidden = mode !== "label";
  $("scan-claude").hidden = !state.claude.left;
  $("scan-limit").hidden = mode !== "in" || !state.claude.enabled || state.claude.left > 0;
  $("scan-limit").textContent = limitText();
  $("scan-photo-label").hidden = $("torch").hidden = true;
  unfold("scan-place", "scan-where", false);
  showOther(mode !== "in");
  $("camera").hidden = false;
  $("scan-input").value = "";
  showScanTarget();
  say(gettext("Starting the camera …"));
  openDialog($("scan"));
  try {
    const track = await scanner.start();
    if (!track) return;
    offerLight(track, $("torch"));
    const start = {
      in: gettext("Hold a barcode or compartment code in the frame"),
      move: gettext("What should move? Hold its barcode, label or compartment code in the frame"),
      shelf: gettext("Hold a compartment code in the frame"),
      label: gettext("Hold a label in the frame"),
    }[mode] || gettext("Hold a barcode in the frame");
    say(start);
    clearTimeout(scanHint);
    if (mode === "in") scanHint = setTimeout(() => { if ($("scan").open && $("scan-message").textContent === start) say(unreadable()); }, 10000);
  } catch (error) {
    $("camera").hidden = true;
    $("scan-photo-label").hidden = false;
    showOther(true);
    say(!navigator.mediaDevices ? gettext("The live camera needs an address with https://. You can photograph the barcode instead.")
      : error.name === "NotAllowedError" ? gettext("The camera is blocked for this page. Allow it in the browser settings or photograph the barcode.")
      : gettext("No camera available. Photograph the barcode or type in the number."));
    return;
  }
  try {
    await scanner.loop();
  } catch {
    say(gettext("The barcode reader could not be loaded. Please reload the page."));
  }
}

function closeScan() {
  scanner.stop();
  if ($("scan").open) closeDialog($("scan"));
}

function nextRound(text) {
  inRound = true;
  scanner.rest();
  $("scan-done").textContent = text;
  openScan("in");
}

async function handleCode(code) {
  if (busy || !code.trim()) return;
  busy = true;
  const asked = mode;
  say(asked === "in" ? gettext("Looking up the product …") : gettext("Searching …"));
  let result;
  try {
    result = await api("scan", { code, lookup: asked === "in" });
  } catch (error) {
    say(error.message);
    return;
  } finally {
    busy = false;
  }
  if (!$("scan").open || mode !== asked) return; // closed in the meantime
  if (result.shelf) return foundShelf(result);
  if (mode === "shelf") return say(gettext("This is not a compartment code."));
  if (mode === "label") {
    if (!result.own) return say(gettext("This is not one of your own labels. Their numbers start with GT."));
    if (result.items.length) return say(fill(gettext("Label %(code)s is already in use: %(name)s."), { code: result.code, name: result.items[0].name }));
    const then = onFound;
    closeScan();
    return then(result.code);
  }
  closeScan();
  if (mode === "out") return pickPlace(result);
  if (mode === "move") return result.items.length === 1 ? openMove(result.items[0]) : pick(result);
  if (result.own && result.items.length) return pick(result, gettext("This label is still in use."));
  openEditor({ product: result.product, code: result.code, hint: storeHint(result),
    shoot: !result.product && !result.own && state.claude.left > 0 });
  if (state.claude.left && state.claude.on_store && result.product && !result.own && !result.product.asked) suggest();
}

function foundShelf(result) {
  const { shelf, area } = result;
  if (mode === "in") { // the compartment says where things go
    setStoreArea(area);
    roundShelf = shelf;
    showScanTarget();
    say(fill(gettext("%(shelf)s chosen. Now scan the product."), { shelf: `${areaOf(area).name}, ${shelfText(shelf)}` }));
  } else if (mode === "shelf") {
    const then = onFound;
    closeScan();
    then({ shelf, area });
  } else if (mode === "label") {
    say(gettext("This is not one of your own labels. Their numbers start with GT."));
  } else {
    closeScan();
    pick(result, result.items.length ? "" : gettext("This compartment is empty."), shelfText(shelf));
  }
}

function storeHint({ own, product, lookup, items }) {
  if (!product && !own) {
    const reason = { missing: gettext("Open Food Facts does not know this barcode."), failed: gettext("Open Food Facts did not answer.") }[lookup] || gettext("This barcode is new.");
    return state.claude.left ? reason : `${reason} ${gettext("Enter the name once, the next scan will know it.")}`;
  }
  if (items.length) return fill(gettext("Already in stock: %(amount)s."), { amount: items.map((item) => amountText(item.quantity, item.unit)).join(", ") });
  if (lookup === "found") return product.image ? gettext("Name and picture: Open Food Facts. Please check briefly.") : gettext("Name: Open Food Facts. Please check briefly.");
  return "";
}

// The same product in several places: ask where it was taken from.
function pickPlace(result) {
  const places = new Map();
  for (const item of result.items) {
    const key = `${item.area}:${item.shelf}`;
    places.set(key, [...(places.get(key) || []), item]);
  }
  if (places.size < 2) return pick(result);
  $("picker-title").textContent = gettext("Taken from where?");
  $("picker-hint").textContent = fill(gettext("%(name)s is in several places."), { name: result.items[0].name });
  $("picker-list").replaceChildren(...[...places.values()].map((items) => {
    const [first] = items, place = [areaOf(first.area).name, shelfText(first.shelf) || gettext("no compartment")].join(", ");
    const amounts = items.map((item) => amountText(item.quantity, item.unit)).join(", ");
    return el("button", { type: "button", className: "wide", textContent: `${place}: ${amounts}`, onclick: () => pick({ ...result, items }) });
  }));
  $("picker-actions").replaceChildren();
  openDialog($("picker"));
}

function pick(result, hint = "", title = "") {
  const { items, product, code } = result;
  $("picker-title").textContent = title || (items[0] || product || {}).name || code;
  $("picker-hint").textContent = hint || (items.length ? (items.length > 1 ? gettext("What should go first is on top.") : "") : gettext("This is not in stock."));
  $("picker-list").replaceChildren(el("ul", { className: "rows" }, ...items.map((item) => (mode === "move"
    ? itemRow(item, (chosen) => { closeDialog($("picker")); openMove(chosen); }, gettext("Move"))
    : itemRow(item, async (chosen, wasted) => { if (await takeOut(chosen, { wasted })) closeDialog($("picker")); })))));
  const actions = [], add = (textContent, onclick) => actions.push(el("button", { type: "button", className: "wide", textContent, onclick }));
  if (mode === "out" && items.length === 1 && !state.units[items[0].unit].measured && items[0].quantity !== 1) {
    add(gettext("Take another amount"), async () => { if (await takeOut(items[0], { part: true })) closeDialog($("picker")); });
  } else if (mode === "out" && items.length === 1 && !state.units[items[0].unit].measured && !state.units[items[0].unit].whole) {
    add(gettext("Take a part"), async () => { if (await takeOut(items[0], { part: true })) closeDialog($("picker")); });
  }
  if (mode === "in" && items.length) add(gettext("Store with it anyway"), () => { closeDialog($("picker")); openEditor({ product, code }); });
  add(gettext("Keep scanning"), () => { closeDialog($("picker")); openScan(mode); });
  $("picker-actions").replaceChildren(...actions);
  openDialog($("picker"));
}

$("scan").addEventListener("close", () => scanner.stop());
$("scan-close").onclick = () => {
  const shares = [...roundShares];
  closeScan();
  if (mode !== "in") return;
  endRound();
  if (shares.length) offerSharing(shares);
};
$("scan-form").onsubmit = (event) => { event.preventDefault(); handleCode($("scan-input").value); };
$("scan-no-code").onclick = () => {
  showOther($("scan-other").hidden);
  if (!$("scan-other").hidden) $("scan-form").scrollIntoView({ block: "nearest" });
};
$("scan-type").onclick = () => { closeScan(); openEditor({}); };
$("scan-claude").onclick = () => { closeScan(); openEditor({ shoot: true }); };
$("scan-no-label").onclick = () => { closeScan(); setLabel(""); save(); };
$("scan-photo").onchange = async (event) => {
  const [file] = event.target.files;
  if (!file) return;
  say(gettext("Reading the photo …"));
  const code = await Scanner.readPhoto(file).catch(() => "");
  event.target.value = "";
  if (code) handleCode(code);
  else say(`${gettext("No barcode found in the photo. Go closer and try again.")}${mode === "in" && state.claude.left ? ` ${unreadable()}` : ""}`);
};

// The camera has been looking for a while without finding a barcode.
const unreadable = () => (state.claude.left
  ? gettext("No barcode recognised. Do you want to use the AI? Tap “Photo with AI”. Or type in the number under “Without barcode”.")
  : gettext("No barcode recognised. Go closer, look for more light or type in the number under “Without barcode”."));

// Asked once for everything that was stored in a row.
function offerSharing(shares) {
  const path = shares.length === 1 ? `${encodeURIComponent(shares[0][0])}/` : "";
  $("picker-title").textContent = gettext("Add to Open Food Facts?");
  $("picker-hint").textContent = fill(gettext("Not known there yet: %(names)s."), { names: shares.map(([, name]) => name).join(", ") });
  $("picker-list").replaceChildren();
  $("picker-actions").replaceChildren(el("a", { className: "button primary wide", href: page.offer + path, textContent: gettext("Look and send") }),
    el("button", { type: "button", className: "wide", textContent: gettext("Not now"), onclick: () => closeDialog($("picker")) }));
  openDialog($("picker"));
}

function endRound() {
  roundShares = new Map();
  inRound = false;
  askAge = false;
  roundShelf = "";
  scanner.forget();
}

// ---------- Start ----------

for (const button of document.querySelectorAll("[data-close]")) {
  button.onclick = () => {
    const dialog = button.closest("dialog");
    closeDialog(dialog);
    if (dialog === $("editor") && inRound && !editing.item) openScan("in"); // only "Done" ends the round
  };
}

const offer = $("tutorial-offer");
if (offer) {
  offer.hidden = Boolean(memory.get("tutorial"));
  offer.querySelector("button").onclick = () => { memory.set("tutorial", "seen"); offer.hidden = true; };
}

// The menu on every page links to #in and #out, the page "More" to #move.
function followHash() {
  const wanted = location.hash.slice(1);
  if (wanted.startsWith("item-")) { // from the page with missing details
    const item = state.items.find((entry) => `item-${entry.id}` === wanted);
    history.replaceState(null, "", location.pathname);
    if (item) openEditor({ item });
    $("editor-form").querySelector("details").open = true;
    return;
  }
  if (!["in", "out", "move"].includes(wanted)) return;
  history.replaceState(null, "", location.pathname);
  endRound();
  openScan(wanted);
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && !document.querySelector("dialog[open]")) refresh();
});
const loaded = refresh();
loaded.then(followHash);
window.addEventListener("hashchange", () => loaded.then(followHash));
