(function () {
  var productionApiUrl = "https://foodrescue-ai-backend.onrender.com";
  var hostname = window.location && window.location.hostname
    ? window.location.hostname.toLowerCase()
    : "";
  var isLocalDevelopment = hostname === "localhost" ||
    hostname === "127.0.0.1" ||
    hostname === "::1";

  if (!isLocalDevelopment) {
    window.FOODRESCUE_API_BASE_URL = productionApiUrl;
  } else if (!window.FOODRESCUE_API_BASE_URL) {
    window.FOODRESCUE_API_BASE_URL = "http://127.0.0.1:8000";
  }
})();
