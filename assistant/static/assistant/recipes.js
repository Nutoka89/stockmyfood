"use strict";
let shown = []; // titles, so that "More ideas" brings others

const boxes = $("recipes") ? [...$("recipes").querySelectorAll("[type=checkbox]")] : [];
const nameOf = (box) => box.nextElementSibling.textContent;

function showChosen() {
  const names = [...new Set(boxes.filter((box) => box.checked).map(nameOf))];
  $("chosen").textContent = names.join(", ") || gettext("Nothing chosen");
}

function card(recipe, persons) {
  const list = (tag, texts) => el(tag, {}, ...texts.map((textContent) => el("li", { textContent })));
  const facts = [fill(gettext("about %(n)s minutes"), { n: recipe.minutes })];
  if (persons) facts.push(fill(ngettext("for %(n)s person", "for %(n)s people", persons), { n: persons }));
  return el("section", { className: "card" },
    el("h2", { textContent: recipe.title }), el("p", { className: "muted", textContent: facts.join(", ") }),
    el("h3", { textContent: gettext("From your stock") }), list("ul", recipe.uses),
    el("h3", { textContent: gettext("You also need") }), list("ul", recipe.extra),
    el("h3", { textContent: gettext("Thawing") }), el("p", { textContent: recipe.thaw }),
    el("h3", { textContent: gettext("How to") }), list("ol", recipe.steps));
}

async function getIdeas() {
  $("get").disabled = $("more").disabled = true;
  $("message").replaceChildren(...waiting(fill(gettext("%(ai)s is looking for what goes together …"), { ai: page.ai })));
  try {
    const persons = Number($("persons").value);
    const { recipes, unused } = await askClaude("recipes", {
      items: boxes.filter((box) => box.checked).flatMap((box) => box.value.split(",").map(Number)),
      persons, minutes: Number($("minutes").value), wish: $("wish").value, seen: shown.slice(-100),
    });
    const cards = recipes.map((recipe) => card(recipe, persons));
    shown.push(...recipes.map((recipe) => recipe.title));
    $("list").append(...cards);
    $("message").textContent = unused.length ? fill(gettext("Not used: %(names)s"), { names: unused.join(", ") }) : fill(gettext("Suggested by %(ai)s. Please use your own judgement."), { ai: page.ai });
    $("more").hidden = false;
    cards[0].scrollIntoView({ block: "start" });
  } catch (error) {
    $("message").textContent = error.message;
  } finally {
    $("get").disabled = $("more").disabled = false;
  }
}

if ($("recipes")) {
  for (const box of boxes) box.onchange = showChosen;
  showChosen();
  $("find").oninput = () => {
    const words = fold($("find").value).split(/\s+/);
    for (const box of boxes) box.parentElement.hidden = !words.every((word) => fold(nameOf(box)).includes(word));
  };
  $("find").onkeydown = (event) => { if (event.key === "Enter") event.preventDefault(); }; // only searches
  $("persons").value = memory.get("persons") || "0";
  $("persons").onchange = () => memory.set("persons", $("persons").value);
  $("recipes").onsubmit = (event) => {
    event.preventDefault();
    shown = [];
    $("list").replaceChildren();
    $("more").hidden = true;
    $("recipes").querySelector("details").open = false;
    getIdeas();
  };
  $("more").onclick = getIdeas;
}
