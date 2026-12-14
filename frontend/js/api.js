(function () {
  class ApiError extends Error {
    constructor(message, status, details) {
      super(message);
      this.name = "ApiError";
      this.status = status;
      this.details = details;
    }
  }

  function validationMessage(details) {
    if (!Array.isArray(details)) return "";

    return details
      .map(function (item) {
        return typeof item.msg === "string" ? item.msg.replace(/^Value error,\s*/i, "") : "";
      })
      .filter(Boolean)
      .slice(0, 3)
      .join(" ");
  }

  function friendlyError(status, payload, path) {
    if (status === 0) {
      return "We couldn’t reach FoodRescue AI. Check that the backend is running and try again.";
    }
    if (status === 401) {
      return path === "/api/auth/login"
        ? "That email and password combination wasn’t recognized. Please try again."
        : "Your session has expired. Please sign in again.";
    }
    if (status === 403) {
      return "Your account doesn’t have permission to do that.";
    }
    if (status === 409 && path === "/api/auth/register") {
      return "An account with this email already exists. Try signing in instead.";
    }
    if (status === 422) {
      return validationMessage(payload && payload.detail) || "Please check the information you entered.";
    }
    if (status === 429) {
      return "The image analysis provider is busy. Please try again later.";
    }
    if (status === 503) {
      return (payload && typeof payload.detail === "string")
        ? payload.detail
        : "AI image analysis is not configured.";
    }
    if (status === 504) {
      return "The image analysis provider timed out. Please try again.";
    }
    if (status >= 500) {
      return "FoodRescue AI is having trouble right now. Please try again shortly.";
    }
    if (payload && typeof payload.detail === "string") {
      return payload.detail;
    }
    if (status === 409) {
      return "This action conflicts with the current donation status. Refresh and try again.";
    }
    return "We couldn’t complete that request. Please review your details and try again.";
  }

  async function request(path, options) {
    const requestOptions = options || {};
    const headers = new Headers(requestOptions.headers || {});
    const isFormData = typeof FormData !== "undefined" &&
      requestOptions.body instanceof FormData;
    headers.set("Accept", "application/json");

    if (requestOptions.body !== undefined && !isFormData) {
      headers.set("Content-Type", "application/json");
    }

    if (requestOptions.authenticated) {
      const token = sessionStorage.getItem(window.FoodRescueConfig.tokenStorageKey);
      if (!token) {
        throw new ApiError("Please sign in to continue.", 401, null);
      }
      headers.set("Authorization", "Bearer " + token);
    }

    let response;
    try {
      response = await fetch(window.FoodRescueConfig.apiBaseUrl + path, {
        method: requestOptions.method || "GET",
        headers: headers,
        body: requestOptions.body === undefined
          ? undefined
          : isFormData
            ? requestOptions.body
            : JSON.stringify(requestOptions.body)
      });
    } catch (_) {
      throw new ApiError(friendlyError(0, null, path), 0, null);
    }

    const contentType = response.headers.get("content-type") || "";
    let payload = null;
    if (contentType.includes("application/json")) {
      try {
        payload = await response.json();
      } catch (_) {
        payload = null;
      }
    } else if (response.ok && requestOptions.responseType === "blob") {
      payload = await response.blob();
    }

    if (!response.ok) {
      if (requestOptions.authenticated && response.status === 401) {
        sessionStorage.removeItem(window.FoodRescueConfig.tokenStorageKey);
        sessionStorage.removeItem(window.FoodRescueConfig.userStorageKey);
        window.dispatchEvent(new CustomEvent("foodrescue:auth-expired"));
      }
      throw new ApiError(
        friendlyError(response.status, payload, path),
        response.status,
        payload
      );
    }

    return payload;
  }

  window.FoodRescueApi = Object.freeze({
    ApiError: ApiError,
    get: function (path, options) {
      return request(path, Object.assign({}, options, { method: "GET" }));
    },
    post: function (path, body, options) {
      return request(path, Object.assign({}, options, { method: "POST", body: body }));
    },
    postForm: function (path, formData, options) {
      return request(path, Object.assign({}, options, {
        method: "POST",
        body: formData
      }));
    },
    patch: function (path, body, options) {
      return request(path, Object.assign({}, options, { method: "PATCH", body: body }));
    },
    delete: function (path, options) {
      return request(path, Object.assign({}, options, { method: "DELETE" }));
    },
    getBlob: function (path, options) {
      return request(path, Object.assign({}, options, { responseType: "blob" }));
    }
  });
})();
