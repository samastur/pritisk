// Small conveniences that any page can ask for with a data attribute.

import { ask } from "./confirm.js";

// data-copy="id": copy that element's text.
for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      button.textContent = button.dataset.copied;
    } catch {
      // No permission, or no HTTPS: select it, so that Ctrl+C works.
      getSelection().selectAllChildren(source);
    }
  });
}

// data-confirm="question": ask before a form does something final.
for (const form of document.querySelectorAll("form[data-confirm]")) {
  form.addEventListener("submit", async (event) => {
    if (form.dataset.confirmed) {
      return;
    }
    event.preventDefault();
    if (await ask(form.dataset.confirm)) {
      form.dataset.confirmed = "yes";
      form.requestSubmit();
    }
  });
}
