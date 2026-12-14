(function () {
  const form = document.querySelector("[data-login-form]");
  if (!form) return;

  const emailInput = form.elements.email;
  const passwordInput = form.elements.password;
  const errorMessage = document.querySelector("[data-login-error]");
  const noticeMessage = document.querySelector("[data-login-notice]");
  const successPanel = document.querySelector("[data-login-success]");
  const submitButton = document.querySelector("[data-login-submit]");
  const submitLabel = submitButton.querySelector("[data-submit-label]");
  const roleMessages = {
    admin: "Your administrator account is signed in.",
    restaurant: "Your restaurant account is signed in.",
    ngo: "Your NGO account is signed in.",
    volunteer: "Your volunteer account is signed in.",
    public: "Your community account is signed in."
  };

  function showMessage(element, message) {
    element.textContent = message;
    element.hidden = false;
  }

  function setLoading(isLoading) {
    submitButton.disabled = isLoading;
    submitButton.setAttribute("aria-busy", String(isLoading));
    submitLabel.textContent = isLoading ? "Signing you in..." : "Log in";
    let spinner = submitButton.querySelector(".loading-spinner");
    if (isLoading && !spinner) {
      spinner = document.createElement("span");
      spinner.className = "loading-spinner";
      spinner.setAttribute("aria-hidden", "true");
      submitButton.prepend(spinner);
    } else if (!isLoading && spinner) {
      spinner.remove();
    }
  }

  function showSignedIn(user) {
    const firstName = (user.full_name || "there").trim().split(/\s+/)[0];
    document.querySelector("[data-success-title]").textContent = "You’re signed in, " + firstName + ".";
    document.querySelector("[data-success-message]").textContent =
      (roleMessages[user.role] || "Your account is signed in.") +
      " This foundation doesn’t include role dashboards yet.";
    form.hidden = true;
    successPanel.hidden = false;
    errorMessage.hidden = true;
    noticeMessage.hidden = true;
  }

  function updatePasswordValidity() {
    const byteLength = new TextEncoder().encode(passwordInput.value).length;
    passwordInput.setCustomValidity(
      byteLength > 72 ? "Password must be no more than 72 UTF-8 bytes." : ""
    );
  }

  passwordInput.addEventListener("input", updatePasswordValidity);

  document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      const input = document.getElementById(button.dataset.passwordToggle);
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      button.setAttribute("aria-pressed", String(!showing));
      button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      button.querySelector("i").className = showing ? "bi bi-eye" : "bi bi-eye-slash";
    });
  });

  document.querySelector("[data-password-recovery]").addEventListener("click", function () {
    showMessage(noticeMessage, "Password recovery is not available yet. Please contact the platform team for help.");
  });

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    errorMessage.hidden = true;
    noticeMessage.hidden = true;
    updatePasswordValidity();
    form.classList.add("was-validated");

    if (!form.checkValidity()) {
      form.querySelector(":invalid").focus();
      return;
    }

    setLoading(true);
    try {
      await window.FoodRescueAuth.login({
        email: emailInput.value.trim(),
        password: passwordInput.value
      });
      const user = await window.FoodRescueAuth.me();
      if (user.role === "restaurant") {
        window.location.replace("dashboards/restaurant.html");
        return;
      }
      if (user.role === "ngo") {
        window.location.replace("dashboards/ngo.html");
        return;
      }
      if (user.role === "volunteer") {
        window.location.replace("dashboards/volunteer.html");
        return;
      }
      if (user.role === "admin") {
        window.location.replace("dashboards/admin.html");
        return;
      }
      showSignedIn(user);
    } catch (error) {
      showMessage(errorMessage, error.message);
    } finally {
      setLoading(false);
    }
  });

  window.addEventListener("foodrescue:auth-expired", function () {
    showMessage(noticeMessage, "Your saved session has expired. Please sign in again.");
  });

  window.addEventListener("foodrescue:logged-out", function () {
    form.hidden = false;
    successPanel.hidden = true;
    form.reset();
    form.classList.remove("was-validated");
    passwordInput.setCustomValidity("");
    showMessage(noticeMessage, "You have signed out.");
  });

  if (new URLSearchParams(window.location.search).get("reason") === "restaurant-required") {
    showMessage(noticeMessage, "The restaurant dashboard is available to restaurant accounts only.");
  }
})();
