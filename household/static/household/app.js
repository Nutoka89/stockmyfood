// Share sheet on phones, clipboard elsewhere, and a plain selection on http addresses.
document.querySelectorAll("[data-share]").forEach((button) => {
  const field = document.getElementById(button.dataset.share);
  button.addEventListener("click", async () => {
    try {
      if (navigator.share && !("copy" in button.dataset)) {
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

// The worker keeps the two lists on the phone, see worker.js. Browsers want https for it.
const workerAddress = document.documentElement.dataset.worker;
if ("serviceWorker" in navigator && workerAddress) {
  navigator.serviceWorker.register(workerAddress).catch(() => {});
} else if ("caches" in window && !workerAddress) {
  caches.delete("stockmyfood"); // signed out
  localStorage.removeItem("stockmyfood-ticks");
}

// The page that explains how to put the app on the home screen
const install = document.getElementById("install");
if (install) {
  const offline = "serviceWorker" in navigator;
  document.getElementById("offline-yes").hidden = !offline;
  document.getElementById("offline-no").hidden = offline;
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    install.hidden = false;
    install.onclick = () => { install.hidden = true; event.prompt(); };
  });
}
