(function () {
  const form = document.querySelector("[data-contact-form]");
  if (!form) return;

  const message = document.querySelector("[data-contact-message]");

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    form.classList.add("was-validated");

    if (!form.checkValidity()) {
      form.querySelector(":invalid").focus();
      return;
    }

    message.textContent =
      "Thanks for sharing your message. This is a frontend demo, so nothing was sent or saved.";
    message.hidden = false;
  });
})();
