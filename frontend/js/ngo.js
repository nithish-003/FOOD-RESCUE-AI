(function () {
  let available = [];
  let matched = [];
  let accepted = [];
  let activePanel = "overview";

  function alertMessage(message) {
    const alert = document.querySelector("[data-alert]");
    alert.textContent = message;
    alert.hidden = false;
  }

  function formatDate(value) {
    return value ? new Date(value).toLocaleString() : "Not specified";
  }

  async function loadAll() {
    const [overview, availableData, matchedData, acceptedData, profile] = await Promise.all([
      window.FoodRescueApi.get("/api/ngos/overview", { authenticated: true }),
      window.FoodRescueApi.get("/api/ngos/donations/available", { authenticated: true }),
      window.FoodRescueApi.get("/api/ngos/donations/matched", { authenticated: true }),
      window.FoodRescueApi.get("/api/ngos/donations/accepted", { authenticated: true }),
      window.FoodRescueApi.get("/api/ngos/profile", { authenticated: true })
    ]);
    document.querySelector("[data-ngo-name]").textContent = overview.ngo_name;
    document.querySelector("[data-stat-available]").textContent = overview.available_donations;
    document.querySelector("[data-stat-matched]").textContent = overview.matched_donations;
    document.querySelector("[data-stat-accepted]").textContent = overview.accepted_donations;
    document.querySelector("[data-stat-active]").textContent = overview.active_donations;
    document.querySelector("[data-stat-delivered]").textContent = overview.delivered_donations;
    available = availableData;
    matched = matchedData;
    accepted = acceptedData;
    document.querySelector("[data-profile]").innerHTML =
      "<h3>" + escapeHtml(profile.organization_name) + "</h3>" +
      "<p>" + escapeHtml(profile.description) + "</p>" +
      "<p><strong>Address:</strong> " + escapeHtml(profile.address + ", " + profile.city + ", " + profile.state + " " + profile.pincode) + "</p>" +
      "<p><strong>Contact:</strong> " + escapeHtml(profile.contact_number) + "</p>" +
      "<p><strong>Availability:</strong> " + (profile.is_available ? "Available" : "Unavailable") + "</p>" +
      "<p><strong>Verification:</strong> " + (profile.is_verified ? "Verified" : "Pending") + "</p>";
    render();
  }

  function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
  }

  function currentItems() {
    if (activePanel === "matched") return matched;
    if (activePanel === "accepted") return accepted;
    return available;
  }

  function filteredItems() {
    const search = document.querySelector("[data-search]").value.trim().toLowerCase();
    const category = document.querySelector("[data-category]").value;
    const location = document.querySelector("[data-location]").value.trim().toLowerCase();
    const deadline = document.querySelector("[data-deadline]").value;
    return currentItems().filter(function (item) {
      if (search && !(item.food_name + " " + item.description).toLowerCase().includes(search)) return false;
      if (category && item.category !== category) return false;
      if (location && !item.pickup_address.toLowerCase().includes(location)) return false;
      if (deadline && new Date(item.pickup_deadline) > new Date(deadline)) return false;
      return true;
    });
  }

  function render() {
    const list = document.querySelector("[data-donation-list]");
    const toolbar = document.querySelector("[data-toolbar]");
    toolbar.hidden = activePanel === "profile" || activePanel === "overview";
    list.hidden = activePanel === "profile" || activePanel === "overview";
    if (toolbar.hidden || list.hidden) return;
    const items = filteredItems();
    list.innerHTML = "";
    if (!items.length) {
      list.innerHTML = '<article class="ngo-card"><strong>No donations found</strong><span>Adjust filters or refresh the dashboard.</span></article>';
      return;
    }
    items.forEach(function (item) {
      const card = document.createElement("article");
      card.className = "ngo-donation-card";
      card.innerHTML =
        '<div class="ngo-donation-image" aria-label="Food donation"></div>' +
        '<div class="ngo-donation-body"><h3>' + escapeHtml(item.food_name) + '</h3>' +
        '<p class="ngo-donation-meta">' + escapeHtml(item.quantity + " " + item.unit) + ' · ' + escapeHtml(item.category.replace("_", " ")) + '</p>' +
        '<p class="ngo-donation-meta"><i class="bi bi-geo-alt"></i> ' + escapeHtml(item.pickup_address) + '</p>' +
        '<p class="ngo-donation-meta"><i class="bi bi-clock"></i> Deadline: ' + escapeHtml(formatDate(item.pickup_deadline)) + '</p>' +
        (item.match_score != null ? '<span class="ngo-score">Match ' + item.match_score + '/100</span>' : '') +
        '<div class="ngo-actions"><button class="btn btn-soft btn-sm" data-details="' + item.id + '">Details</button>' +
        (activePanel === "accepted" ? '<span class="btn btn-sm btn-success disabled">Accepted · ' + escapeHtml(item.status.replace("_", " ")) + '</span>' +
          (item.volunteer_name ? '<span class="btn btn-sm btn-soft disabled"><i class="bi bi-person-badge me-1"></i>' + escapeHtml(item.volunteer_name) + '</span>' : '') +
          (item.delivery_task_status === "delivered" ? '<button class="btn btn-forest btn-sm" data-confirm="' + item.id + '">Confirm receipt</button>' : '') :
          '<button class="btn btn-forest btn-sm" data-accept="' + item.id + '">Accept</button>' + (activePanel === "matched" ? '<button class="btn btn-outline-danger btn-sm" data-reject="' + item.id + '">Reject</button>' : '')) +
        '</div></div>';
      list.appendChild(card);
    });
  }

  async function accept(id) {
    try {
      await window.FoodRescueApi.post("/api/ngos/donations/" + id + "/accept", {}, { authenticated: true });
      alertMessage("Donation accepted successfully.");
      await loadAll();
    } catch (error) { alertMessage(error.message); }
  }

  async function reject(id) {
    try {
      await window.FoodRescueApi.post("/api/ngos/donations/" + id + "/reject", {}, { authenticated: true });
      alertMessage("Match rejected.");
      await loadAll();
    } catch (error) { alertMessage(error.message); }
  }

  async function confirm(id) {
    try {
      await window.FoodRescueApi.post(
        "/api/ngos/donations/" + id + "/confirm",
        { confirmation: "Food received and confirmed by NGO" },
        { authenticated: true }
      );
      alertMessage("Delivery confirmed.");
      await loadAll();
    } catch (error) { alertMessage(error.message); }
  }

  async function details(id) {
    try {
      const item = await window.FoodRescueApi.get("/api/ngos/donations/" + id, { authenticated: true });
      const modal = document.querySelector("[data-modal-backdrop]");
      const image = document.querySelector("[data-modal-image]");
      if (item.image_path) {
        const blob = await window.FoodRescueApi.getBlob(
          "/api/donations/images/" + encodeURIComponent(item.image_path),
          { authenticated: true }
        );
        image.src = URL.createObjectURL(blob);
        image.hidden = false;
      } else {
        image.hidden = true;
      }
      document.querySelector("[data-modal-body]").innerHTML =
        "<h2>" + escapeHtml(item.food_name) + "</h2><p>" + escapeHtml(item.description) + "</p>" +
        "<p><strong>Quantity:</strong> " + escapeHtml(item.quantity + " " + item.unit) + "</p>" +
        "<p><strong>Pickup:</strong> " + escapeHtml(item.pickup_address) + "</p>" +
        "<p><strong>Deadline:</strong> " + escapeHtml(formatDate(item.pickup_deadline)) + "</p>" +
        "<p><strong>Handling:</strong> " + escapeHtml(item.handling_instructions) + "</p>" +
        (item.match_explanations && item.match_explanations.length ? "<h5>Why this matches</h5><ul>" + item.match_explanations.map(function (x) { return "<li>" + escapeHtml(x) + "</li>"; }).join("") + "</ul>" : "") +
        '<button class="btn btn-soft" data-modal-close>Close</button>';
      modal.hidden = false;
    } catch (error) { alertMessage(error.message); }
  }

  document.querySelectorAll("[data-nav]").forEach(function (button) {
    button.addEventListener("click", function () {
      activePanel = button.dataset.nav;
      document.querySelectorAll("[data-nav]").forEach(function (nav) { nav.classList.toggle("is-active", nav === button); });
      document.querySelectorAll("[data-panel]").forEach(function (panel) { panel.hidden = panel.dataset.panel !== activePanel; });
      render();
      if (activePanel !== "overview") document.querySelector("[data-donation-list]").hidden = activePanel === "profile";
    });
  });
  document.querySelectorAll("[data-search],[data-category],[data-location],[data-deadline]").forEach(function (input) { input.addEventListener("input", render); });
  document.querySelector("[data-donation-list]").addEventListener("click", function (event) {
    const acceptButton = event.target.closest("[data-accept]");
    const rejectButton = event.target.closest("[data-reject]");
    const detailsButton = event.target.closest("[data-details]");
    const confirmButton = event.target.closest("[data-confirm]");
    if (acceptButton) accept(acceptButton.dataset.accept);
    if (rejectButton) reject(rejectButton.dataset.reject);
    if (detailsButton) details(detailsButton.dataset.details);
    if (confirmButton) confirm(confirmButton.dataset.confirm);
  });
  document.querySelector("[data-modal-backdrop]").addEventListener("click", function (event) {
    if (event.target === event.currentTarget || event.target.matches("[data-modal-close]")) event.currentTarget.hidden = true;
  });
  document.querySelectorAll("[data-refresh]").forEach(function (button) { button.addEventListener("click", loadAll); });
  document.querySelectorAll("[data-logout]").forEach(function (button) { button.addEventListener("click", function () { window.FoodRescueAuth.logout(); window.location.replace("../login.html"); }); });

  (async function init() {
    try {
      const user = await window.FoodRescueAuth.me();
      if (user.role !== "ngo") { window.location.replace("../login.html?reason=ngo-required"); return; }
      await loadAll();
      document.querySelector("[data-loading]").hidden = true;
      document.querySelector("[data-app]").hidden = false;
    } catch (error) {
      window.location.replace("../login.html");
    }
  })();
})();
