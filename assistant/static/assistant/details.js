"use strict";
const labels = { brand: gettext("Brand"), category: gettext("Category"), tags: gettext("Tags") };
const entries = (n) => fill(ngettext("%(n)s entry", "%(n)s entries", n), { n });
const count = (n) => fill(ngettext("%(n)s product", "%(n)s products", n), { n });
let view = {};

const say = (...content) => { $("message").hidden = false; $("message").replaceChildren(...content); };
const picture = (item) => (item.image ? el("img", { src: page.images + item.image, alt: "", loading: "lazy" }) : null);
const button = (textContent, name, onclick, className = "") => {
  const node = el("button", { type: "button", textContent, onclick, className });
  node.setAttribute("aria-label", `${name}: ${textContent}`);
  return node;
};

async function send(name, data) {
  try {
    await askClaude(name, data);
  } catch (error) {
    say(error.message);
  }
  await load();
}

function proposal(item) {
  const boxes = [], lines = Object.entries(item.fields).map(([field, [now, then]]) => {
    const box = el("input", { type: "checkbox", checked: true, value: field });
    boxes.push(box);
    const more = then.split(", ").filter((tag) => !now.split(", ").includes(tag)).join(", ");
    const text = field === "tags" ? fill(gettext("also: %(tags)s"), { tags: more }) : then || gettext("leave empty");
    return el("label", { className: "choice" }, box, el("span", { className: "text" },
      el("small", { textContent: fill(gettext("%(field)s, now: %(value)s"), { field: labels[field], value: now }) }), el("strong", { textContent: text })));
  });
  const decide = (chosen) => send("decide", { id: item.id, fields: chosen.map((box) => box.value) });
  return el("section", { className: "card" },
    el("div", { className: "product" }, picture(item), el("strong", { textContent: item.name })), ...lines,
    el("div", { className: "pair" },
      button(gettext("Accept"), item.name, () => decide(boxes.filter((box) => box.checked)), "primary"),
      button(gettext("Keep"), item.name, () => decide([]))));
}

function show() {
  $("fill").hidden = !view.unasked;
  $("fill").textContent = fill(gettext("Add details now (%(entries)s)"), { entries: entries(view.unasked) });
  $("proposals").hidden = !view.proposals.length;
  $("proposal-list").replaceChildren(...view.proposals.map(proposal));
  $("keep-all").hidden = view.proposals.length < 2;
  $("missing").hidden = !view.missing.length;
  $("missing-list").replaceChildren(...view.missing.map((item) => el("li", {}, el("div", { className: "product" }, picture(item),
    el("span", { className: "text" }, el("strong", { textContent: item.name }),
      el("small", { textContent: fill(gettext("Missing: %(fields)s"), { fields: item.gaps.map((field) => labels[field]).join(", ") }) })),
    el("a", { className: "button", href: `${page.stock}#item-${item.id}`, textContent: gettext("Edit") }),
    button(gettext("Tick off"), item.name, () => send("fill-done", { id: item.id }))))));
  const requests = Math.ceil(view.products / view.batch);
  $("recheck").hidden = !view.products;
  $("recheck-go").textContent = view.rechecking ? gettext("Continue checking") : gettext("Check everything again");
  $("recheck-go").disabled = !view.left;
  $("recheck-cost").textContent = !page.company ? count(view.products) : [
    fill(ngettext("%(products)s cost about %(n)s request.", "%(products)s cost about %(n)s requests.", requests), { products: count(view.products), n: requests }),
    fill(gettext("%(left)s of %(limit)s are left today."), view),
    view.left && requests > view.left ? gettext("The rest continues tomorrow.") : "",
  ].filter(Boolean).join(" ");
}

async function load() {
  try {
    view = await askClaude("details");
    show();
  } catch (error) {
    say(error.message);
  }
}

// Small steps, so that everything found so far is saved.
async function work(name, first) {
  let checked = 0, added = 0, silent = 0, data = first;
  for (const id of ["fill", "proposals", "missing", "recheck"]) $(id).hidden = true;
  $("filled").replaceChildren();
  say(...waiting(fill(gettext("%(ai)s is looking at the products …"), { ai: page.ai })));
  try {
    for (let open = 1; open; data = {}) {
      const result = await askClaude(name, data);
      open = result.open;
      checked += result.checked;
      added += result.filled.length;
      silent += result.silent || 0;
      $("filled").append(...result.filled.map((item) => el("li", {}, el("div", {}, el("span", { className: "text" }, el("strong", { textContent: item.name }),
        el("small", { textContent: Object.keys(labels).filter((key) => item[key]).map((key) => `${labels[key]} ${item[key]}`).join(", ") }))))));
      if (open) say(...waiting(fill(gettext("%(n)s of %(all)s products checked …"), { n: checked, all: checked + open })));
    }
    say(fill(gettext("Done. %(products)s checked, %(added)s completed."), { products: count(checked), added }),
      silent ? ` ${fill(gettext("No answer for %(n)s."), { n: silent })}` : "");
  } catch (error) {
    say(`${error.message} ${fill(gettext("%(products)s completed and saved. You can continue later."), { products: count(added) })}`);
  }
  await load();
}

$("fill").onclick = () => work("fill", {});
$("again").onclick = () => work("fill", { again: true });
$("recheck-go").onclick = () => work("recheck", { start: !view.rechecking });
$("keep-all").onclick = () => send("decide", { all: true, fields: [] });
load();
