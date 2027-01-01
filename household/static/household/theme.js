// Light or dark if somebody has chosen it on this device, otherwise like the device.
// Loaded without "defer", so that no page appears in the wrong color first.
function applyTheme() {
  const theme = localStorage.getItem("stockmyfood-theme") || "";
  document.documentElement.dataset.theme = theme;
  // The bar of the browser
  document.querySelectorAll("meta[name=theme-color]").forEach((meta) => {
    meta.media = theme ? (meta.dataset.theme === theme ? "all" : "not all") : `(prefers-color-scheme: ${meta.dataset.theme})`;
  });
}
applyTheme();
document.addEventListener("change", ({ target }) => { if (target.id === "theme") applyTheme(); });
window.addEventListener("storage", applyTheme); // chosen in another window
