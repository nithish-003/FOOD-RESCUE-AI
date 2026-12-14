(function () {
  const config = window.FoodRescueConfig;

  function getToken() {
    return sessionStorage.getItem(config.tokenStorageKey);
  }

  function getUser() {
    const storedUser = sessionStorage.getItem(config.userStorageKey);
    if (!storedUser) return null;

    try {
      return JSON.parse(storedUser);
    } catch (_) {
      sessionStorage.removeItem(config.userStorageKey);
      return null;
    }
  }

  function syncLogoutButtons() {
    document.querySelectorAll("[data-logout]").forEach(function (button) {
      button.hidden = !getToken();
    });
  }

  function clearSession() {
    sessionStorage.removeItem(config.tokenStorageKey);
    sessionStorage.removeItem(config.userStorageKey);
    syncLogoutButtons();
  }

  async function login(credentials) {
    const result = await window.FoodRescueApi.post("/api/auth/login", credentials);
    sessionStorage.setItem(config.tokenStorageKey, result.access_token);
    sessionStorage.setItem(config.userStorageKey, JSON.stringify(result.user));
    syncLogoutButtons();
    return result;
  }

  async function register(details) {
    return window.FoodRescueApi.post("/api/auth/register", details);
  }

  async function me() {
    const user = await window.FoodRescueApi.get("/api/auth/me", { authenticated: true });
    sessionStorage.setItem(config.userStorageKey, JSON.stringify(user));
    syncLogoutButtons();
    return user;
  }

  function logout() {
    clearSession();
    window.dispatchEvent(new CustomEvent("foodrescue:logged-out"));
  }

  document.querySelectorAll("[data-logout]").forEach(function (button) {
    button.addEventListener("click", logout);
  });
  syncLogoutButtons();

  document.querySelectorAll("[data-current-year]").forEach(function (element) {
    element.textContent = String(new Date().getFullYear());
  });

  window.FoodRescueAuth = Object.freeze({
    getToken: getToken,
    getUser: getUser,
    login: login,
    logout: logout,
    me: me,
    register: register,
    syncLogoutButtons: syncLogoutButtons
  });
})();
