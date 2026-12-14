(function () {
  const form = document.querySelector("[data-register-form]");
  if (!form) return;

  const rolePicker = document.querySelector("[data-role-picker]");
  const roleInput = document.querySelector("[data-selected-role]");
  const organizationFields = document.querySelector("[data-organization-fields]");
  const organizationInputs = organizationFields.querySelectorAll("[data-organization-input]");
  const errorMessage = document.querySelector("[data-register-error]");
  const successMessage = document.querySelector("[data-register-success]");
  const submitButton = document.querySelector("[data-register-submit]");
  const submitLabel = submitButton.querySelector("[data-submit-label]");
  const passwordInput = form.elements.password;
  const allowedRoles = ["restaurant", "ngo", "volunteer", "public"];

  function showMessage(element, message) {
    element.textContent = message;
    element.hidden = false;
  }

  function setRole(role) {
    if (!allowedRoles.includes(role)) return;
    roleInput.value = role;
    rolePicker.querySelectorAll("[data-role]").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.dataset.role === role));
    });

    const organizationRole = role === "restaurant" || role === "ngo";
    organizationFields.hidden = !organizationRole;
    organizationFields.disabled = !organizationRole;
    organizationInputs.forEach(function (input) {
      input.required = organizationRole;
    });

    document.querySelector("[data-organization-title]").textContent =
      role === "restaurant" ? "Restaurant details" : "NGO details";
    document.querySelector("[data-organization-name-label]").textContent =
      role === "restaurant" ? "Restaurant name" : "Organization name";

    errorMessage.hidden = true;
    successMessage.hidden = true;
    form.classList.remove("was-validated");
  }

  function updatePasswordValidity() {
    const byteLength = new TextEncoder().encode(passwordInput.value).length;
    passwordInput.setCustomValidity(
      byteLength > 72 ? "Password must be no more than 72 UTF-8 bytes." : ""
    );
  }

  function setLoading(isLoading) {
    submitButton.disabled = isLoading;
    submitButton.setAttribute("aria-busy", String(isLoading));
    submitLabel.textContent = isLoading ? "Creating your account..." : "Create account";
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

  rolePicker.querySelectorAll("[data-role]").forEach(function (button) {
    button.addEventListener("click", function () {
      setRole(button.dataset.role);
    });
  });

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

  passwordInput.addEventListener("input", updatePasswordValidity);

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    errorMessage.hidden = true;
    successMessage.hidden = true;
    updatePasswordValidity();
    form.classList.add("was-validated");

    if (!form.checkValidity()) {
      form.querySelector(":invalid").focus();
      return;
    }

    const role = roleInput.value;
    const payload = {
      full_name: form.elements.full_name.value.trim(),
      email: form.elements.email.value.trim(),
      password: passwordInput.value,
      phone: form.elements.phone.value.trim(),
      role: role
    };

    if (role === "restaurant" || role === "ngo") {
      payload.organization = {
        name: form.elements.organization_name.value.trim(),
        organization_type: role,
        description: form.elements.organization_description.value.trim(),
        address: form.elements.organization_address.value.trim(),
        city: form.elements.organization_city.value.trim(),
        state: form.elements.organization_state.value.trim(),
        pincode: form.elements.organization_pincode.value.trim(),
        contact_number: form.elements.organization_contact_number.value.trim()
      };
    }

    setLoading(true);
    try {
      const user = await window.FoodRescueAuth.register(payload);
      showMessage(
        successMessage,
        "Your " + user.role + " account has been created. You can now sign in."
      );
      rolePicker.hidden = true;
      form.hidden = true;
    } catch (error) {
      showMessage(errorMessage, error.message);
    } finally {
      setLoading(false);
    }
  });

  const requestedRole = new URLSearchParams(window.location.search).get("role");
  setRole(allowedRoles.includes(requestedRole) ? requestedRole : "public");
})();
