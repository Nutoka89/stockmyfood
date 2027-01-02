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
let askAge = false; // stays open for the next piece, for putting away a whole freezer

function shelfChips(box, area, chosen, choose) {
  box.replaceChildren(...shelvesOf(area).map((name) => {
    const pressed = name.toLowerCase() === chosen.trim().toLowerCase();
    return chip(shelfText(name), pressed, () => choose(pressed ? "" : name)); // a second tap clears it
  }));
}

function setLabel(value) {
  editing.label = value;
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
  $("age-ask").hidden = shown;
  $("age-box").hidden = !shown;
  $("age-title").textContent = freezer ? gettext("How long has it been frozen?") : gettext("How long has it been there?");
  const before = editing.item?.age ? ` (${stateText(editing.item)})` : "";
  $("stored-label").textContent = (shown ? gettext("Or the exact date") : freezer ? gettext("Frozen on") : gettext("Stored on")) + (before.length > 3 ? before : "");
  $("ages").replaceChildren(...ages().map(([value, text]) => chip(text, form.age.value === value, () => {
    form.age.value = form.age.value === value ? "" : value; // a second tap clears it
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

function fitEditor() {
  const { area, item } = editing, form = $("editor-form").elements;
  areaTabs($("editor-areas"), area, (id) => {
    const untouched = !form.age.value && form.stored_on.value === usualDay();
    editing.area = id;
    form.shelf.value = "";
    if (untouched) form.stored_on.value = usualDay();
    fitEditor();
  });
  if (item) $("editor-areas").hidden = true; // "Move" is there for this
  shelfChips($("editor-shelves"), area, form.shelf.value, (name) => { form.shelf.value = name; fitEditor(); });
  showAges();
}

function openEditor({ item = null, product = null, favorite = null, code = "", hint = "", ask = null }) {
  const form = $("editor-form"), source = item || favorite || product || {};
  editing = { item, code: item ? item.code : code, area: item ? item.area : storeArea, favorite };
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
  $("editor-hint").hidden = !hint;
  $("editor-hint").textContent = hint;
  $("editor-actions").hidden = $("editor-delete").hidden = !item;
  $("editor-part").hidden = Boolean(item) && state.units[item.unit].whole && item.quantity <= 1;
  $("editor-delete").textContent = gettext("Delete entry");
  askPhoto(ask);
  showImage(source.image ? page.images + source.image : "");
  $("claude-note").hidden = $("unit-ask").hidden = $("second-ask").hidden = $("date-ask").hidden = $("date-note").hidden = true;
  offerClaude();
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
  // The keyboard would cover "Photo with Claude".
  if (!source.name && !ask && $("claude-photo-label").hidden) form.elements.name.focus();
}

// For homemade and frozen food the day of storing counts, unless somebody wants to be asked there too.
function wantsDate() {
  const { item, code, label, undated, area } = editing, wish = memory.get("ask-date"), date = $("f-use-by").value;
  const isHomemade = Boolean(label) || code.startsWith("GT-");
  return !item && !date && !undated && !isHomemade && wish !== "never" && (wish === "all" || !isFreezer(area));
}

// As soon as a photo shows no date, and again when saving. Only tapping an answer settles it.
function askDate(isSaving = false) {
  const hasPhoto = Boolean(editing.dateless);
  dropSecond();
  const left = state.claude.enabled && state.claude.left;
  $("date-ask").hidden = false;
  $("date-ask").className = isSaving ? "message signal" : "message";
  $("date-ask").querySelector("p").textContent = !hasPhoto ? gettext("There is no best-before date yet.")
    : isSaving ? gettext("No best-before date has been entered, and the AI found none in the photo.")
      : editing.dateless === 2 ? gettext("The AI could not read a best-before date in either photo.")
      : gettext("The photo shows no best-before date. Maybe it is on the back or on the lid.");
  $("date-read").textContent = hasPhoto ? gettext("Another photo") : gettext("Read it from a photo");
  $("date-read").hidden = !left;
  $("date-none").textContent = isSaving ? gettext("Store without a date") : gettext("Leave it empty");
  $("date-cost").hidden = !page.remote || (!left && !state.claude.used_up);
  $("date-cost").textContent = !left ? gettext("Reading it from a photo works again tomorrow. The AI requests for today are used up.") : fill(ngettext("The photo is one more AI request, %(n)s is left today.", "The photo is one more AI request, %(n)s are left today.", left), { n: left });
  $("date-none").onclick = () => {
    $("date-ask").hidden = true;
    editing.undated = true;
    if (isSaving) save();
  };
  $("date-ask").scrollIntoView({ block: "center" });
}

async function save() {
  const { item, code, area, label } = editing, form = $("editor-form");
  const { photo, noPhoto, seen } = editing;
  const data = { ...Object.fromEntries(new FormData(form)), area, code, photo, no_photo: noPhoto, ai_seen: seen };
  $("editor-error").textContent = "";
  if (!data.name.trim()) {
    $("editor-error").textContent = gettext("Please enter a name.");
    form.elements.name.focus();
    return;
  }
  if (!(parseAmount(data.quantity) > 0)) {
    $("editor-error").textContent = gettext("Please enter an amount.");
    form.elements.quantity.focus();
    return;
  }
  if (needsAge() && !data.age && !data.stored_on) {
    $("editor-error").textContent = gettext("Please tap the age or enter a date.");
    $("age-box").scrollIntoView({ block: "center" });
    return;
  }
  if (wantsDate()) {
    askDate(true);
    $("date-type").focus({ preventScroll: true });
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
      if (!state.units[data.unit].measured) memory.set("unit", data.unit);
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
    nextRound(label ? `${text}, ${result.code}` : text, result.share);
  } catch (error) {
    if (label.startsWith("GT-")) setLabel("scan");
    $("editor-error").textContent = error.message;
  } finally {
    $("editor-save").disabled = false;
  }
}

$("editor-form").onsubmit = (event) => { event.preventDefault(); save(); };
$("date-type").onclick = () => {
  const field = $("f-use-by");
  $("date-ask").hidden = true;
  field.scrollIntoView({ block: "center" });
  field.focus();
  try { field.showPicker(); } catch { /* older browsers */ }
};
$("date-read").onclick = () => { $("date-ask").hidden = true; $("date-photo").click(); };
$("f-use-by").addEventListener("change", () => {
  $("date-ask").hidden = true;
  if (editing.first && $("f-use-by").value) recognize(editing.first); // typed in, so no photo is needed
});
$("editor-form").elements.shelf.oninput = fitEditor;
$("age-ask").onclick = () => { askAge = true; showAges(); };
$("f-stored").onchange = () => { $("editor-form").elements.age.value = ""; showAges(); };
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
  editing.unitChosen = true;
  $("unit-ask").hidden = true;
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
const showHint = (...content) => { $("editor-hint").hidden = false; $("editor-hint").replaceChildren(...content); };

function showImage(source) {
  $("editor-image").hidden = $("photo-remove").hidden = !source;
  if (source) $("editor-image").querySelector("img").src = source;
  $("own-photo-text").textContent = source ? gettext("Other photo") : gettext("Take a photo");
}

function askPhoto(question) {
  $("photo-ask").hidden = !question;
  $("photos").hidden = Boolean(question); // the same buttons once more would only confuse
  if (!question) return;
  $("photo-ask").querySelector("p").textContent = question.text;
  $("photo-yes").textContent = question.yes || gettext("Take a photo");
  $("photo-no").textContent = question.no;
  if ($("photo-setup")) $("photo-setup").hidden = !question.setup;
  $("photo-yes").onclick = () => $(question.input).click();
}
$("photo-no").onclick = () => {
  askPhoto(null);
  offerClaude();
  if (!$("f-name").value) $("f-name").focus();
};

function hasGaps(item) {
  return !item.category || !item.tags || (!item.brand && item.code && !item.code.startsWith("GT-"));
}

function offerClaude() {
  const { item } = editing, wanted = state.claude.enabled && (!item || hasGaps(item));
  $("claude-photo-label").hidden = !wanted || !state.claude.left;
  $("date-photo-label").hidden = !state.claude.enabled || !state.claude.left;
  $("claude-photo-label").classList.toggle("primary", !$("editor-form").elements.name.value);
  $("claude-limit").hidden = !wanted || state.claude.left > 0 || !$("photo-ask").hidden;
  $("claude-limit").textContent = limitText();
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
  askPhoto(null);
  Object.assign(context, { photo: small, noPhoto: false });
  showImage(`data:image/jpeg;base64,${small}`);
}

const isOpen = (context) => $("editor").open && context === editing;

// Claude only suggests the packaging.
function askUnit(unit) {
  const field = $("editor-form").elements.unit;
  if (!unit || editing.item || editing.unitChosen || state.units[field.value].measured || field.value === unit) return;
  const word = (value) => [...field.options].find((option) => option.value === value).text;
  $("unit-ask").querySelector("span").textContent = fill(gettext("%(unit)s, according to the AI. Is that right?"), { unit: word(unit) });
  const answer = (button, text, value) => {
    $(button).textContent = fill(text, { unit: word(value) });
    $(button).onclick = () => {
      field.value = value;
      editing.unitChosen = true;
      $("unit-ask").hidden = true;
    };
  };
  answer("unit-yes", gettext("Yes, %(unit)s"), unit);
  answer("unit-no", gettext("No, %(unit)s"), field.value);
  $("unit-ask").hidden = false;
}

// The date is often on another side. Two photos in one request are cheaper than asking twice.
async function photographed(file) {
  const context = editing;
  $("editor-error").textContent = "";
  $("date-ask").hidden = $("date-note").hidden = true;
  try {
    const photo = await shrinkPhoto(file);
    if (!isOpen(context)) return;
    usePhoto(context, photo.small);
    if (!wantsDate()) {
      recognize(photo);
      return;
    }
    context.first = photo;
    $("photos").hidden = true; // one question at a time
    $("editor-hint").hidden = $("claude-note").hidden = true;
    $("second-ask").hidden = false;
    $("second-cost").hidden = !page.remote;
    $("second-ask").scrollIntoView({ block: "center" });
  } catch (error) {
    if (isOpen(context)) $("editor-error").textContent = error.message;
  }
}

function dropSecond() {
  if (!editing.first) return;
  editing.first = null;
  $("second-ask").hidden = true;
  $("photos").hidden = false;
}

async function secondPhoto(file) {
  const context = editing, { first } = context;
  try {
    const second = await shrinkPhoto(file);
    if (isOpen(context) && context.first === first) recognize(first, second);
  } catch (error) {
    if (isOpen(context)) $("editor-error").textContent = error.message;
  }
}

// The form is open right away. Everything else can be filled in while Claude looks at the photos.
async function recognize(photo, second = null) {
  const context = editing, form = $("editor-form").elements, before = form.use_by.value;
  dropSecond();
  $("editor-error").textContent = "";
  $("claude-photo-label").hidden = $("date-photo-label").hidden = $("claude-note").hidden = $("date-note").hidden = true;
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
    Object.assign(context, { prefill: product, seen: true });
    askUnit(product.unit);
    const isNew = date && form.use_by.value === date;
    showHint(isNew ? fill(gettext("Recognised by the AI, best before %(date)s. Please check both briefly, then save."), { date: dateText(date) })
      : gettext("Recognised by the AI. Please check briefly, then save."));
  } catch (error) {
    if (isOpen(context)) showHint(`${sentence(error.message)} ${gettext("Enter the name yourself.")}`);
  } finally {
    await refresh();
    if (isOpen(context)) {
      offerClaude();
      if (context.dateless && $("date-ask").hidden && wantsDate()) askDate();
    }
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
    askUnit(product.unit);
    note.hidden = !added.length;
    note.textContent = fill(gettext("Added by the AI: %(list)s"), { list: added.map((key) => `${labels[key]} ${product[key]}`).join(" · ") });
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
  if (field.value !== before || (before && before !== date)) sayDate(fill(gettext("In the photo it says %(date)s."), { date: dateText(date) }));
  else {
    field.value = date;
    $("date-ask").hidden = true;
    sayDate(fill(gettext("Read from the photo: %(date)s. Please compare it with the package, then save."), { date: dateText(date) }));
  }
}

async function readDate(file) {
  const context = editing, before = $("f-use-by").value, say = sayDate;
  say(...waiting(gettext("The AI is reading the date …")));
  $("date-note").scrollIntoView({ block: "center" });
  $("date-photo-label").hidden = true;
  try {
    const { large } = await shrinkPhoto(file);
    const { date } = await askClaude("date", { photo: large });
    if (!isOpen(context)) return;
    context.dateless = date ? 0 : 1;
    if (!date) say(gettext("No date could be read. Go closer and try again, or enter it yourself."));
    else foundDate(date, before);
  } catch (error) {
    if (isOpen(context)) say(error.message);
  } finally {
    await refresh();
    if (isOpen(context)) offerClaude();
  }
}

onPhoto("claude-photo", photographed);
onPhoto("date-photo", (file) => (editing.first ? secondPhoto(file) : readDate(file)));
onPhoto("scan-claude", (file) => { closeScan(); openEditor({}); photographed(file); });
$("second-yes").onclick = () => $("date-photo").click();
$("second-no").onclick = () => recognize(editing.first);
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

const say = (text) => { $("scan-message").textContent = text; };

function showScanTarget() {
  areaTabs($("scan-areas"), storeArea, (id) => { setStoreArea(id); showScanTarget(); });
  $("scan-shelf-box").hidden = !shelvesOf(storeArea).length;
  const favorites = state.favorites.filter((favorite) => !favorite.area || favorite.area === storeArea);
  $("scan-favorites").hidden = mode !== "in" || !favorites.length;
  $("favorites").replaceChildren(...favorites.map((favorite) => el("button", { type: "button", textContent: favorite.name, onclick: () => {
    closeScan();
    openEditor({ favorite, code: favorite.code });
  } })));
  shelfChips($("scan-shelves"), storeArea, roundShelf, (name) => { roundShelf = name; showScanTarget(); });
}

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
  $("scan-target").hidden = $("scan-no-code").hidden = mode !== "in";
  $("scan-no-label").hidden = mode !== "label";
  $("scan-claude-label").hidden = mode !== "in" || !state.claude.left;
  $("scan-claude-note").hidden = mode !== "in" || !state.claude.enabled;
  $("scan-claude-note").className = state.claude.left ? "muted" : "message signal";
  $("scan-claude-note").textContent = state.claude.left
    ? `${gettext("“Photo with AI” also works for unpacked things.")} ${page.remote ? gettext("The photo is sent to an AI service.") : gettext("The photo stays at home.")}` : limitText();
  $("scan-photo-label").hidden = $("torch").hidden = true;
  $("camera").hidden = false;
  $("scan-input").value = "";
  showScanTarget();
  say(gettext("Starting the camera …"));
  openDialog($("scan"));
  try {
    const track = await scanner.start();
    if (!track) return;
    if (track.getCapabilities?.().torch) {
      let on = false;
      $("torch").hidden = false;
      $("torch").onclick = () => track.applyConstraints({ advanced: [{ torch: (on = !on) }] }).catch(() => {});
    }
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

function nextRound(text, share = "") {
  inRound = true;
  scanner.rest();
  $("scan-done").firstElementChild.textContent = text;
  $("scan-share").hidden = !share;
  $("scan-share-link").href = `${page.offer}${encodeURIComponent(share)}/`;
  openScan("in");
}
$("scan-share-no").onclick = () => { $("scan-share").hidden = true; };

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
  openEditor({ product: result.product, code: result.code, hint: storeHint(result), ask: photoQuestion(result) });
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
  if (!product && !own) return ""; // the question about a photo says it
  if (items.length) return fill(gettext("Already in stock: %(amount)s."), { amount: items.map((item) => amountText(item.quantity, item.unit)).join(", ") });
  if (lookup === "found") return product.image ? gettext("Name and picture: Open Food Facts. Please check briefly.") : gettext("Name: Open Food Facts. Please check briefly.");
  return "";
}

// What to ask after a scan when something is missing. Saving works without an answer.
function photoQuestion({ own, product, lookup }) {
  if (!product && !own) {
    const reason = { missing: gettext("Open Food Facts does not know this barcode."), failed: gettext("Open Food Facts did not answer.") }[lookup] || gettext("This barcode is new.");
    if (state.claude.left) {
      return { input: "claude-photo", yes: gettext("Photo with AI"), no: gettext("Type it in"),
        text: `${reason} ${gettext("Do you want to use the AI? Take a photo of the product, and the rest is filled in.")}` };
    }
    return { input: "own-photo", no: gettext("No photo"), setup: !state.claude.enabled,
      text: [reason, state.claude.enabled ? limitText() : gettext("No AI is set up that could recognise it."),
        gettext("Enter the name once, the next scan will know it. Do you want to take a picture for the list?")].join(" ") };
  }
  if (lookup === "found" && !product.image) {
    return { input: "own-photo", no: gettext("No photo"), text: gettext("Open Food Facts has no picture of it. Do you want to take one?") };
  }
  return null;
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
  if (mode === "in") endRound();
  closeScan();
};
$("scan-form").onsubmit = (event) => { event.preventDefault(); handleCode($("scan-input").value); };
$("scan-no-code").onclick = () => { closeScan(); openEditor({}); };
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
  ? gettext("No barcode recognised. Do you want to use the AI? Tap “Photo with AI”. Or type in the number.")
  : gettext("No barcode recognised. Go closer, look for more light or type in the number."));

function endRound() {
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
