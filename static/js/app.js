// Shows a confirmation pop-up when a delete button is clicked.
//
// Any link with data-confirm-delete="name of the thing" works. Without
// JavaScript the link simply opens its own confirmation page.
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-confirm-delete]");
  const modal = document.getElementById("delete-modal");
  if (!link || !modal) return;

  event.preventDefault(); // Stay on this page
  modal.querySelector("form").action = link.href;
  // textContent treats the name as plain text, so it can never run as code.
  modal.querySelector("[data-delete-name]").textContent = link.dataset.confirmDelete;
  bootstrap.Modal.getOrCreateInstance(modal).show();
});
