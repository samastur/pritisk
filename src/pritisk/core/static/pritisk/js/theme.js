// Sets the theme before the first paint, so it runs as a plain blocking
// script. The choice belongs to the browser, not to the account.
(() => {
  const KEY = "pritisk.theme";
  const CHOICES = ["system", "light", "dark"];
  const system = matchMedia("(prefers-color-scheme: dark)");

  function choice() {
    const stored = localStorage.getItem(KEY);
    return CHOICES.includes(stored) ? stored : "system";
  }

  function apply() {
    const dark = choice() === "dark" || (choice() === "system" && system.matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    // The charts are painted, not styled, so they have to be told.
    document.dispatchEvent(new CustomEvent("themechange"));
  }

  apply();
  system.addEventListener("change", apply);

  document.addEventListener("DOMContentLoaded", () => {
    const select = document.querySelector("[data-theme-select]");
    if (!select) {
      return;
    }
    select.value = choice();
    select.addEventListener("change", () => {
      localStorage.setItem(KEY, select.value);
      apply();
    });
  });
})();
