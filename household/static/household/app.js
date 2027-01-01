// Share sheet on phones, clipboard elsewhere, and a plain selection on http addresses.
document.querySelectorAll("[data-share]").forEach((button) => {
  const field = document.getElementById(button.dataset.share);
  button.addEventListener("click", async () => {
    try {
      if (navigator.share) {
        await navigator.share({ url: field.value });
        return;
      }
      await navigator.clipboard.writeText(field.value);
      button.textContent = button.dataset.done;
    } catch (error) {
      if (error.name !== "AbortError") field.select();
    }
  });
});

// Without https the camera is blocked. The list hides this after a tap, all other pages keep it.
if (!window.isSecureContext) {
  const box = document.getElementById("insecure"), button = box.querySelector("button");
  const onList = Boolean(document.getElementById("stock"));
  button.hidden = !onList;
  box.hidden = onList && localStorage.getItem("stockmyfood-insecure") === "seen";
  button.addEventListener("click", () => {
    localStorage.setItem("stockmyfood-insecure", "seen");
    box.hidden = true;
  });
}

// Filters apply as soon as something is chosen.
document.querySelectorAll("form[data-auto] select").forEach((select) => {
  select.addEventListener("change", () => select.form.requestSubmit());
});

// Choices for this device only, read by the page with the stock.
document.querySelectorAll("select[data-memory]").forEach((select) => {
  const key = `stockmyfood-${select.dataset.memory}`;
  select.value = localStorage.getItem(key) || "";
  if (select.selectedIndex < 0) select.value = "";
  select.addEventListener("change", () => localStorage.setItem(key, select.value));
});

// Passwords can be looked at while typing. They are hidden again before the form is sent.
document.querySelectorAll("[data-reveal]").forEach((button) => {
  const field = document.getElementById(button.dataset.reveal);
  const label = button.textContent;
  const show = (visible) => {
    field.type = visible ? "text" : "password";
    button.textContent = visible ? button.dataset.hide : label;
  };
  button.hidden = false;
  button.addEventListener("click", () => show(field.type === "password"));
  field.form.addEventListener("submit", () => show(false));
});
