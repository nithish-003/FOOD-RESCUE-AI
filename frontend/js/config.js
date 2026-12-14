(function () {
  var productionApiUrl = "https://foodrescue-ai-backend.onrender.com";
  var hostname = window.location && window.location.hostname
    ? window.location.hostname.toLowerCase()
    : "";
  var isLocalDevelopment = hostname === "localhost" ||
    hostname === "127.0.0.1" ||
    hostname === "::1";
  var configuredApiUrl = isLocalDevelopment && window.FOODRESCUE_API_BASE_URL
    ? window.FOODRESCUE_API_BASE_URL
    : productionApiUrl;

  window.FoodRescueConfig = Object.freeze({
    apiBaseUrl: configuredApiUrl.replace(/\/+$/, ""),
    tokenStorageKey: "foodrescue.accessToken",
    userStorageKey: "foodrescue.user",
    maxImageSizeBytes: 10 * 1024 * 1024
  });
})();
