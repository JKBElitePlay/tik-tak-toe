// Verhindert, dass ein Spiel versehentlich zurückgesetzt wird.
document.querySelectorAll("[data-confirm-reset]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Möchtest du diese Runde wirklich zurücksetzen?")) {
      event.preventDefault();
    }
  });
});
