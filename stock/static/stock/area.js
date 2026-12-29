"use strict";
// Choose a symbol or let Claude draw one. Saving the form saves the choice.
const form = $("form").elements;
const usual = JSON.parse($("by-kind").textContent);
const DRAWN = "eigen";
let drawings = form.icon.value === DRAWN ? [JSON.parse(form.drawing.value)] : [];

function choose(icon, drawing = []) {
  form.icon.value = icon;
  form.drawing.value = JSON.stringify(drawing);
  show();
}

function show() {
  const color = form.color.value, icon = form.icon.value || usual[form.kind.value];
  for (const button of $("symbols").children) {
    button.setAttribute("aria-pressed", button.dataset.icon === icon);
    button.onclick = () => choose(button.dataset.icon);
  }
  $("drawn").replaceChildren(...drawings.map((lines, n) => {
    const button = chip("", icon === DRAWN && form.drawing.value === JSON.stringify(lines), () => choose(DRAWN, lines));
    button.append(symbol(lines));
    button.setAttribute("aria-label", fill(gettext("Drawn symbol %(n)s"), { n: n + 1 }));
    return button;
  }));
  for (const drawn of document.querySelectorAll(".symbols .symbol")) drawn.setAttribute("class", `symbol ${color}`);
}

$("form").addEventListener("change", show);
if (drawings.length) form.drawing.value = JSON.stringify(drawings[0]); // same spelling as below
show();

if ($("draw")) {
  $("draw").onclick = async () => {
    if (!form.name.reportValidity()) return;
    $("draw").disabled = true;
    $("draw-message").replaceChildren(...waiting(fill(gettext("%(ai)s is drawing …"), { ai: page.ai })));
    try {
      const data = { name: form.name.value, kind: form.kind.value, wish: $("wish").value };
      ({ drawings } = await askClaude("draw", data));
      show();
      $("draw-message").textContent = gettext("Tap one if you like it. “Save” keeps it.");
      $("draw").textContent = gettext("Draw three others");
    } catch (error) {
      $("draw-message").textContent = error.message;
    } finally {
      $("draw").disabled = false;
    }
  };
}
