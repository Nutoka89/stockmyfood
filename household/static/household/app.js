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
