(function () {
  const dashboard = document.querySelector("[data-dashboard]");
  if (!dashboard) return;

  const loading = document.querySelector("[data-dashboard-loading]");
  const sidebar = document.querySelector("[data-sidebar]");
  const backdrop = document.querySelector("[data-sidebar-close]");
  const alertBox = document.querySelector("[data-dashboard-alert]");
  const form = document.querySelector("[data-donation-form]");
  const imageInput = document.querySelector("[data-food-image]");
  const imagePreview = document.querySelector("[data-image-preview]");
  const imagePreviewImage = document.querySelector("[data-image-preview-img]");
  const submitButton = document.querySelector("[data-donation-submit]");
  const submitLabel = document.querySelector("[data-submit-label]");
  const formHeading = document.querySelector("[data-form-heading]");
  const cancelEditButton = document.querySelector("[data-cancel-edit]");
  const donationList = document.querySelector("[data-donation-list]");
  const recentDonations = document.querySelector("[data-recent-donations]");
  const donationsEmpty = document.querySelector("[data-donations-empty]");
  const recentEmpty = document.querySelector("[data-recent-empty]");
  const searchInput = document.querySelector("[data-search]");
  const statusFilter = document.querySelector("[data-status-filter]");
  const analyzeButton = document.querySelector("[data-analyze-image]");
  const analyzeLabel = document.querySelector("[data-analyze-label]");
  const aiStatus = document.querySelector("[data-ai-status]");
  const aiPanel = document.querySelector("[data-ai-panel]");
  const applySuggestionsButton = document.querySelector("[data-apply-suggestions]");

  const statusLabels = {
    available: "Available",
    matched: "Matched",
    accepted: "Accepted",
    volunteer_assigned: "Volunteer assigned",
    picked_up: "Picked up",
    delivered: "Delivered",
    expired: "Expired",
    cancelled: "Cancelled",
    waiting_for_volunteer: "Waiting for volunteer",
    assigned: "Volunteer assigned",
    confirmed: "Delivery confirmed"
  };
  const cancellableStatuses = [
    "available",
    "matched",
    "accepted",
    "volunteer_assigned"
  ];
  const allowedImages = {
    jpg: "image/jpeg",
    jpeg: "image/jpeg",
    png: "image/png",
    webp: "image/webp"
  };

  let currentUser = null;
  let overview = null;
  let donations = [];
  let editingDonationId = null;
  let editingImagePath = null;
  let clearExistingImage = false;
  let previewUrl = null;
  let imageUrls = new Map();
  let latestAnalysis = null;

  function showAlert(message, isError) {
    alertBox.textContent = message;
    alertBox.classList.toggle("is-error", Boolean(isError));
    alertBox.hidden = false;
  }

  function hideAlert() {
    alertBox.hidden = true;
    alertBox.classList.remove("is-error");
    alertBox.textContent = "";
  }

  function setSidebarOpen(isOpen) {
    sidebar.classList.toggle("is-open", isOpen);
    backdrop.hidden = !isOpen;
    document.querySelector("[data-sidebar-toggle]").setAttribute(
      "aria-expanded",
      String(isOpen)
    );
  }

  function setActiveView(viewName) {
    document.querySelectorAll("[data-panel]").forEach(function (panel) {
      panel.hidden = panel.dataset.panel !== viewName;
    });
    document.querySelectorAll("[data-nav]").forEach(function (button) {
      const active = button.dataset.nav === viewName;
      button.classList.toggle("is-active", active);
      if (active) {
        button.setAttribute("aria-current", "page");
      } else {
        button.removeAttribute("aria-current");
      }
    });
    setSidebarOpen(false);
    hideAlert();
  }

  function setText(selector, value) {
    const element = document.querySelector(selector);
    element.textContent = value || "—";
  }

  function formatDate(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Date unavailable";
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeStyle: "short"
    }).format(date);
  }

  function toDateTimeLocal(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
    return localDate.toISOString().slice(0, 16);
  }

  function element(tagName, className, text) {
    const node = document.createElement(tagName);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function icon(className) {
    const node = document.createElement("i");
    node.className = className;
    node.setAttribute("aria-hidden", "true");
    return node;
  }

  function setImagePreview(source) {
    if (previewUrl && previewUrl.startsWith("blob:")) {
      URL.revokeObjectURL(previewUrl);
    }
    previewUrl = source || null;
    if (previewUrl) {
      imagePreviewImage.src = previewUrl;
      imagePreview.hidden = false;
    } else {
      imagePreviewImage.removeAttribute("src");
      imagePreview.hidden = true;
    }
  }

  function setAiStatus(message, type) {
    aiStatus.textContent = message || "";
    aiStatus.classList.toggle("is-error", type === "error");
    aiStatus.classList.toggle("is-loading", type === "loading");
    aiStatus.hidden = !message;
  }

  function clearAiAnalysis() {
    latestAnalysis = null;
    aiPanel.hidden = true;
    setAiStatus("", "");
  }

  function setAnalyzeLoading(isLoading) {
    analyzeButton.disabled = isLoading;
    analyzeButton.setAttribute("aria-busy", String(isLoading));
    analyzeLabel.textContent = isLoading
      ? "Analyzing image..."
      : "Analyze Food Image";
  }

  function categoryLabel(value) {
    const labels = {
      prepared_meals: "Prepared meals",
      bakery: "Bakery",
      produce: "Produce",
      dairy: "Dairy",
      packaged: "Packaged food",
      other: "Other"
    };
    return labels[value] || "Not estimated";
  }

  function unitLabel(value) {
    const labels = {
      servings: "servings",
      portions: "portions",
      kg: "kg",
      g: "g",
      boxes: "boxes",
      trays: "trays",
      packages: "packages",
      liters: "liters"
    };
    return labels[value] || "";
  }

  function renderAiAnalysis(analysis) {
    latestAnalysis = analysis;
    document.querySelector("[data-ai-food-name]").textContent =
      analysis.food_name || "Not estimated";
    document.querySelector("[data-ai-category]").textContent =
      categoryLabel(analysis.food_category);
    document.querySelector("[data-ai-description]").textContent =
      analysis.description || "Not estimated";
    document.querySelector("[data-ai-quantity]").textContent =
      analysis.estimated_quantity !== null && analysis.estimated_quantity !== undefined
        ? "Approximately " + analysis.estimated_quantity + " " +
          (unitLabel(analysis.estimated_unit) || "units") + " (estimate)"
        : "Not estimated";
    document.querySelector("[data-ai-handling]").textContent =
      analysis.handling_suggestions || "Not estimated";
    document.querySelector("[data-ai-confidence]").textContent =
      analysis.confidence || "Not available";
    document.querySelector("[data-ai-uncertainty]").textContent =
      analysis.uncertainty_notes || "None provided";
    aiPanel.hidden = false;
  }

  async function analyzeSelectedImage() {
    const file = imageInput.files[0];
    if (!file) {
      clearAiAnalysis();
      setAiStatus("Select a food image before running analysis.", "error");
      imageInput.focus();
      return;
    }

    const extension = file.name.split(".").pop().toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(allowedImages, extension)) {
      setAiStatus("Choose a JPG, JPEG, PNG, or WEBP food image.", "error");
      return;
    }
    if (file.size > window.FoodRescueConfig.maxImageSizeBytes) {
      setAiStatus("The food image exceeds the 10 MB upload limit.", "error");
      return;
    }

    const uploadData = new FormData();
    uploadData.append("file", file);
    clearAiAnalysis();
    setAnalyzeLoading(true);
    setAiStatus("Analyzing the image. This may take a moment...", "loading");
    try {
      const analysis = await window.FoodRescueApi.postForm(
        "/api/food-analyzer/analyze",
        uploadData,
        { authenticated: true }
      );
      setAiStatus("Analysis complete. Review every suggestion before applying.", "");
      renderAiAnalysis(analysis);
    } catch (error) {
      setAiStatus(error.message, "error");
    } finally {
      setAnalyzeLoading(false);
    }
  }

  function applyAnalysisSuggestions() {
    if (!latestAnalysis) return;
    if (latestAnalysis.food_name) {
      form.elements.food_name.value = latestAnalysis.food_name;
    }
    if (latestAnalysis.food_category) {
      form.elements.category.value = latestAnalysis.food_category;
    }
    if (latestAnalysis.description) {
      form.elements.description.value = latestAnalysis.description;
    }
    if (latestAnalysis.estimated_quantity !== null &&
        latestAnalysis.estimated_quantity !== undefined) {
      form.elements.quantity.value = latestAnalysis.estimated_quantity;
    }
    if (latestAnalysis.estimated_unit) {
      form.elements.unit.value = latestAnalysis.estimated_unit;
    }
    if (latestAnalysis.handling_suggestions) {
      form.elements.handling_instructions.value =
        latestAnalysis.handling_suggestions;
    }
    setAiStatus(
      "Suggestions applied. You can edit every field before submitting.",
      ""
    );
  }

  function releaseDonationImages() {
    imageUrls.forEach(function (url) {
      URL.revokeObjectURL(url);
    });
    imageUrls = new Map();
  }

  function donationMatchesFilters(donation) {
    const query = searchInput.value.trim().toLowerCase();
    const selectedStatus = statusFilter.value;
    if (selectedStatus !== "all" && donation.status !== selectedStatus) {
      return false;
    }
    if (!query) return true;
    return [
      donation.food_name,
      donation.description,
      donation.category,
      donation.reference,
      statusLabels[donation.status]
    ].some(function (value) {
      return String(value || "").toLowerCase().includes(query);
    });
  }

  function appendMetadata(container, className, iconName, text) {
    const item = element("span", className);
    item.append(icon(iconName), document.createTextNode(text));
    container.append(item);
  }

  function createDonationCard(donation) {
    const card = element("article", "donation-card");
    const imageBox = element("div", "donation-image");
    const imageUrl = imageUrls.get(donation.id);
    if (imageUrl) {
      const image = element("img");
      image.src = imageUrl;
      image.alt = donation.food_name + " donation";
      image.loading = "lazy";
      imageBox.append(image);
    } else {
      imageBox.append(icon("bi bi-basket2"));
    }

    const main = element("div", "donation-main");
    const titleRow = element("div", "donation-title-row");
    titleRow.append(element("h3", "", donation.food_name));
    const status = element(
      "span",
      "status-pill status-" + donation.status,
      statusLabels[donation.status] || "Unknown"
    );
    titleRow.append(status);
    main.append(titleRow);
    main.append(element("p", "donation-description", donation.description));

    const metadata = element("div", "donation-meta");
    appendMetadata(
      metadata,
      "",
      "bi bi-box-seam",
      Number(donation.quantity).toLocaleString() + " " + donation.unit
    );
    appendMetadata(
      metadata,
      "",
      "bi bi-calendar-event",
      "Prepared " + formatDate(donation.preparation_time)
    );
    appendMetadata(
      metadata,
      "",
      "bi bi-clock",
      "Pickup by " + formatDate(donation.pickup_deadline)
    );
    main.append(metadata);
    if (donation.accepted_ngo_name || donation.volunteer_name) {
      const tracking = element("div", "donation-meta");
      if (donation.accepted_ngo_name) {
        appendMetadata(tracking, "NGO", "bi bi-building", donation.accepted_ngo_name);
      }
      if (donation.volunteer_name) {
        appendMetadata(tracking, "Volunteer", "bi bi-person-badge", donation.volunteer_name);
      }
      if (donation.delivery_task_status) {
        appendMetadata(
          tracking,
          "Delivery",
          "bi bi-truck",
          statusLabels[donation.delivery_task_status] || donation.delivery_task_status.replace("_", " ")
        );
      }
      main.append(tracking);
    }

    const side = element("div", "donation-side");
    if (donation.status === "available") {
      const editButton = element("button", "donation-action", "Edit");
      editButton.type = "button";
      editButton.addEventListener("click", function () {
        beginEdit(donation);
      });
      side.append(editButton);
    }
    if (cancellableStatuses.includes(donation.status)) {
      const actions = element("div", "donation-actions");
      const cancelButton = element(
        "button",
        "donation-action donation-action-cancel",
        "Cancel"
      );
      cancelButton.type = "button";
      cancelButton.addEventListener("click", function () {
        cancelDonation(donation);
      });
      actions.append(cancelButton);
      side.append(actions);
    }

    card.append(imageBox, main, side);
    return card;
  }

  function renderDonationCards(container, entries) {
    container.replaceChildren();
    entries.forEach(function (donation) {
      container.append(createDonationCard(donation));
    });
  }

  function renderDonations() {
    const filtered = donations.filter(donationMatchesFilters);
    renderDonationCards(donationList, filtered);
    donationsEmpty.hidden = filtered.length !== 0;
    if (donations.length > 0 && filtered.length === 0) {
      document.querySelector("[data-empty-heading]").textContent = "No matching donations";
      document.querySelector("[data-empty-description]").textContent =
        "Try a different search or status filter.";
      donationsEmpty.querySelector("[data-nav]").hidden = true;
    } else {
      document.querySelector("[data-empty-heading]").textContent = "No donations yet";
      document.querySelector("[data-empty-description]").textContent =
        "Your food donations will appear here once you create one.";
      donationsEmpty.querySelector("[data-nav]").hidden = false;
    }

    renderDonationCards(recentDonations, donations.slice(0, 3));
    recentEmpty.hidden = donations.length !== 0;

    setText("[data-stat-total]", String(overview ? overview.total_donations : 0));
    setText("[data-stat-available]", String(overview ? overview.available_donations : 0));
    setText("[data-stat-picked-up]", String(overview ? overview.picked_up_donations : 0));
    setText("[data-stat-delivered]", String(overview ? overview.delivered_donations : 0));
  }

  async function cacheDonationImages() {
    releaseDonationImages();
    const imageEntries = donations.filter(function (donation) {
      return Boolean(donation.image_url);
    });
    await Promise.all(imageEntries.map(async function (donation) {
      try {
        const blob = await window.FoodRescueApi.getBlob(
          donation.image_url,
          { authenticated: true }
        );
        imageUrls.set(donation.id, URL.createObjectURL(blob));
      } catch (_) {
        imageUrls.delete(donation.id);
      }
    }));
  }

  function renderOverview(restaurantOverview) {
    overview = restaurantOverview;
    setText("[data-restaurant-name]", overview.restaurant_name);
    setText("[data-profile-name]", overview.restaurant_name);
    setText("[data-profile-address]", overview.address);
    setText("[data-profile-city]", overview.city + ", " + overview.state);
    setText("[data-profile-pincode]", overview.pincode);
    setText("[data-profile-contact]", overview.contact_number);
    setText("[data-profile-owner]", currentUser.full_name);
    setText("[data-profile-email]", currentUser.email);

    const firstName = (currentUser.full_name || "").trim().split(/\s+/)[0];
    setText("[data-welcome-heading]", firstName ? "Welcome back, " + firstName + "." : "Welcome back.");
  }

  async function refreshData(options) {
    const refreshOptions = options || {};
    if (!refreshOptions.silent) {
      hideAlert();
      donationList.replaceChildren(element("p", "dashboard-load-state", "Loading your donations..."));
      recentDonations.replaceChildren();
      recentEmpty.hidden = true;
    }

    try {
      const results = await Promise.all([
        window.FoodRescueApi.get("/api/donations/overview", { authenticated: true }),
        window.FoodRescueApi.get("/api/donations/mine", { authenticated: true })
      ]);
      renderOverview(results[0]);
      donations = results[1];
      await cacheDonationImages();
      renderDonations();
      return true;
    } catch (error) {
      showAlert(error.message, true);
      if (!refreshOptions.silent) {
        donationList.replaceChildren();
      }
      return false;
    }
  }

  function setFormLoading(isLoading) {
    submitButton.disabled = isLoading;
    submitButton.setAttribute("aria-busy", String(isLoading));
    submitLabel.textContent = isLoading
      ? "Saving donation..."
      : editingDonationId === null
        ? "Publish donation"
        : "Save changes";
  }

  function resetDonationForm() {
    form.reset();
    form.classList.remove("was-validated");
    form.elements.pickup_deadline.setCustomValidity("");
    editingDonationId = null;
    editingImagePath = null;
    clearExistingImage = false;
    imageInput.value = "";
    setImagePreview(null);
    clearAiAnalysis();
    setAnalyzeLoading(false);
    formHeading.textContent = "Create a donation";
    submitLabel.textContent = "Publish donation";
    cancelEditButton.hidden = true;
  }

  function beginEdit(donation) {
    hideAlert();
    clearAiAnalysis();
    editingDonationId = donation.id;
    editingImagePath = donation.image_path;
    clearExistingImage = false;
    form.elements.food_name.value = donation.food_name;
    form.elements.category.value = donation.category;
    form.elements.description.value = donation.description;
    form.elements.quantity.value = donation.quantity;
    form.elements.unit.value = donation.unit;
    form.elements.preparation_time.value = toDateTimeLocal(donation.preparation_time);
    form.elements.pickup_deadline.value = toDateTimeLocal(donation.pickup_deadline);
    form.elements.handling_instructions.value = donation.handling_instructions;
    form.elements.pickup_address.value = donation.pickup_address;
    imageInput.value = "";
    const existingImageUrl = imageUrls.get(donation.id);
    setImagePreview(existingImageUrl || null);
    formHeading.textContent = "Edit donation";
    submitLabel.textContent = "Save changes";
    cancelEditButton.hidden = false;
    setActiveView("create");
    document.querySelector("#foodName").focus();
  }

  function validateForm() {
    const preparation = new Date(form.elements.preparation_time.value);
    const deadline = new Date(form.elements.pickup_deadline.value);
    const validDates =
      !Number.isNaN(preparation.getTime()) &&
      !Number.isNaN(deadline.getTime()) &&
      deadline > preparation;
    form.elements.pickup_deadline.setCustomValidity(
      validDates ? "" : "Pickup deadline must be after preparation time."
    );
    form.classList.add("was-validated");
    if (form.checkValidity()) return true;
    form.querySelector(":invalid").focus();
    return false;
  }

  function buildPayload() {
    return {
      food_name: form.elements.food_name.value.trim(),
      description: form.elements.description.value.trim(),
      category: form.elements.category.value,
      quantity: Number(form.elements.quantity.value).toFixed(2),
      unit: form.elements.unit.value,
      preparation_time: new Date(form.elements.preparation_time.value).toISOString(),
      pickup_deadline: new Date(form.elements.pickup_deadline.value).toISOString(),
      handling_instructions: form.elements.handling_instructions.value.trim(),
      pickup_address: form.elements.pickup_address.value.trim()
    };
  }

  async function uploadSelectedImage() {
    const file = imageInput.files[0];
    if (!file) return null;

    const extension = file.name.split(".").pop().toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(allowedImages, extension) ||
        (file.type && file.type !== allowedImages[extension])) {
      throw new Error("Choose a JPG, JPEG, PNG, or WEBP food image.");
    }
    if (file.size > window.FoodRescueConfig.maxImageSizeBytes) {
      throw new Error("The food image exceeds the 10 MB upload limit.");
    }

    const uploadData = new FormData();
    uploadData.append("file", file);
    const uploaded = await window.FoodRescueApi.postForm(
      "/api/donations/images",
      uploadData,
      { authenticated: true }
    );
    return uploaded.image_path;
  }

  async function submitDonation(event) {
    event.preventDefault();
    hideAlert();
    if (!validateForm()) return;

    setFormLoading(true);
    try {
      const wasEditing = editingDonationId !== null;
      const payload = buildPayload();
      const uploadedImagePath = await uploadSelectedImage();
      if (uploadedImagePath) {
        payload.image_path = uploadedImagePath;
      } else if (editingDonationId !== null && clearExistingImage) {
        payload.image_path = null;
      }

      if (editingDonationId === null) {
        await window.FoodRescueApi.post(
          "/api/donations/",
          payload,
          { authenticated: true }
        );
      } else {
        await window.FoodRescueApi.patch(
          "/api/donations/" + editingDonationId,
          payload,
          { authenticated: true }
        );
      }

      resetDonationForm();
      setActiveView("donations");
      const refreshed = await refreshData({ silent: true });
      if (refreshed) {
        showAlert(
          wasEditing ? "Your donation has been updated." : "Your donation has been published.",
          false
        );
      }
    } catch (error) {
      showAlert(error.message, true);
    } finally {
      setFormLoading(false);
    }
  }

  async function cancelDonation(donation) {
    const confirmed = window.confirm(
      "Cancel “" + donation.food_name + "”? This will keep the donation record but mark it cancelled."
    );
    if (!confirmed) return;

    hideAlert();
    try {
      await window.FoodRescueApi.delete(
        "/api/donations/" + donation.id,
        { authenticated: true }
      );
      if (await refreshData({ silent: true })) {
        showAlert("The donation has been cancelled.", false);
      }
    } catch (error) {
      showAlert(error.message, true);
    }
  }

  function handleImageSelection() {
    const file = imageInput.files[0];
    if (!file) return;
    clearAiAnalysis();
    const extension = file.name.split(".").pop().toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(allowedImages, extension) ||
        (file.type && file.type !== allowedImages[extension])) {
      imageInput.value = "";
      showAlert("Choose a JPG, JPEG, PNG, or WEBP food image.", true);
      return;
    }
    if (file.size > window.FoodRescueConfig.maxImageSizeBytes) {
      imageInput.value = "";
      showAlert("The food image exceeds the 10 MB upload limit.", true);
      return;
    }
    clearExistingImage = false;
    setImagePreview(URL.createObjectURL(file));
    hideAlert();
  }

  async function initialize() {
    if (!window.FoodRescueAuth.getToken()) {
      window.location.replace("../login.html");
      return;
    }

    try {
      currentUser = await window.FoodRescueAuth.me();
      if (currentUser.role !== "restaurant") {
        window.location.replace("../login.html?reason=restaurant-required");
        return;
      }
      loading.hidden = true;
      dashboard.hidden = false;
      await refreshData();
    } catch (error) {
      if (error.status === 401) {
        window.location.replace("../login.html");
        return;
      }
      loading.textContent = error.message;
    }
  }

  document.querySelectorAll("[data-nav]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (button.dataset.nav === "create") {
        resetDonationForm();
      }
      setActiveView(button.dataset.nav);
    });
  });

  document.querySelectorAll("[data-refresh]").forEach(function (button) {
    button.addEventListener("click", function () {
      refreshData();
    });
  });

  document.querySelector("[data-sidebar-toggle]").addEventListener("click", function () {
    setSidebarOpen(!sidebar.classList.contains("is-open"));
  });
  backdrop.addEventListener("click", function () {
    setSidebarOpen(false);
  });
  document.querySelectorAll(".dashboard-nav-link[data-nav]").forEach(function (button) {
    button.addEventListener("click", function () {
      setSidebarOpen(false);
    });
  });
  document.querySelector("[data-cancel-edit]").addEventListener("click", function () {
    resetDonationForm();
    setActiveView("donations");
  });
  document.querySelector("[data-remove-image]").addEventListener("click", function () {
    imageInput.value = "";
    if (editingImagePath) clearExistingImage = true;
    setImagePreview(null);
    clearAiAnalysis();
  });

  analyzeButton.addEventListener("click", analyzeSelectedImage);
  applySuggestionsButton.addEventListener("click", applyAnalysisSuggestions);
  imageInput.addEventListener("change", handleImageSelection);
  form.addEventListener("submit", submitDonation);
  searchInput.addEventListener("input", renderDonations);
  statusFilter.addEventListener("change", renderDonations);

  window.addEventListener("foodrescue:auth-expired", function () {
    window.location.replace("../login.html");
  });
  window.addEventListener("foodrescue:logged-out", function () {
    window.location.replace("../login.html");
  });
  window.addEventListener("beforeunload", releaseDonationImages);

  initialize();
})();
