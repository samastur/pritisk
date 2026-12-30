// Asks a yes-or-no question in the page's confirmation dialog
// (_confirm.html). Resolves to true only for a clear yes.
export function ask(question) {
  const dialog = document.getElementById("confirm-dialog");
  dialog.querySelector("[data-question]").textContent = question;
  dialog.returnValue = "";
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "yes"), {
      once: true,
    });
    dialog.showModal();
  });
}
