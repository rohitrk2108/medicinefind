/**
 * MedFind Global Core Utilities:
 * - CSRF-safe fetch wrapper
 * - XSS-safe HTML escaping
 * - Toast notifications & modals
 * - Browser Geolocation & manual location fallback
 * - Medicine autocomplete widget
 */
(function () {
  "use strict";

  let currentLocationCallback = null;
  let tabLocationState = null;

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function setCsrfToken(token) {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && token) {
      meta.setAttribute("content", token);
    }
  }

  async function apiFetch(url, options = {}) {
    const opts = { ...options };
    const method = (opts.method || "GET").toUpperCase();
    const headers = { ...(opts.headers || {}) };

    if (!headers["Accept"]) {
      headers["Accept"] = "application/json";
    }
    if (method !== "GET" && method !== "HEAD") {
      headers["X-CSRF-Token"] = getCsrfToken();
      if (opts.body && !headers["Content-Type"]) {
        headers["Content-Type"] = "application/json";
      }
    }
    opts.headers = headers;
    opts.credentials = "same-origin";

    const response = await fetch(url, opts);
    let data = {};
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      const text = await response.text();
      data = { message: text };
    }

    if (!response.ok) {
      const errMsg = data.error || data.message || `Request failed (${response.status})`;
      const err = new Error(errMsg);
      err.status = response.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function statusBadgeClass(status) {
    switch (status) {
      case "In Stock":
        return "badge-in-stock";
      case "Low Stock":
        return "badge-low-stock";
      case "Out of Stock":
        return "badge-out-of-stock";
      default:
        return "badge-unconfirmed";
    }
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) {
      el.classList.add("open");
      el.setAttribute("aria-hidden", "false");
    }
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) {
      el.classList.remove("open");
      el.setAttribute("aria-hidden", "true");
    }
  }

  function getSavedLocation() {
    if (tabLocationState) return tabLocationState;
    try {
      const raw = sessionStorage.getItem("medfind_session_location");
      if (raw) {
        tabLocationState = JSON.parse(raw);
        return tabLocationState;
      }
    } catch (_e) {
      // Ignore storage failures
    }
    return null;
  }

  function saveLocation(loc) {
    tabLocationState = loc;
    try {
      sessionStorage.setItem("medfind_session_location", JSON.stringify(loc));
    } catch (_e) {
      // Ignore storage failures
    }
  }

  function detectGpsLocation(onSuccess, onFailure) {
    if (!navigator.geolocation) {
      showToast("Geolocation is not supported by your browser. Please enter a city or PIN code.", "error");
      if (onFailure) onFailure();
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const loc = {
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
          label: "Current GPS Location",
          manualQuery: ""
        };
        saveLocation(loc);
        if (onSuccess) onSuccess(loc);
      },
      () => {
        showToast("Location permission denied. You can enter your city, locality, or PIN code.", "error");
        if (onFailure) onFailure();
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }

  function openLocationModal(callback) {
    currentLocationCallback = callback;
    const saved = getSavedLocation();
    const input = document.getElementById("modal-manual-location");
    if (input) {
      input.value = saved && saved.manualQuery ? saved.manualQuery : "";
    }
    openModal("location-modal");
  }

  function attachAutocomplete(inputEl, listEl, onSelect) {
    let timer = null;

    async function fetchSuggestions(query) {
      try {
        const res = await apiFetch(
          `/api/medicines/search?autocomplete=1&q=${encodeURIComponent(query)}`
        );
        const meds = res.medicines || [];
        if (!meds.length) {
          listEl.innerHTML = "";
          listEl.classList.remove("open");
          return;
        }
        listEl.innerHTML = meds
          .map(
            (m) => `
          <div class="autocomplete-item" data-med-id="${m.id}">
            <div>
              <strong>${escapeHtml(m.medicine_name)}</strong>
              <div style="font-size:0.78rem; color:var(--text-muted);">
                ${escapeHtml(m.brand_name)} ${m.generic_name ? "&bull; " + escapeHtml(m.generic_name) : ""}
              </div>
            </div>
            <span class="badge badge-verified">${escapeHtml(m.category)}</span>
          </div>`
          )
          .join("");
        listEl.classList.add("open");

        listEl.querySelectorAll(".autocomplete-item").forEach((itemEl, idx) => {
          itemEl.addEventListener("mousedown", (e) => {
            e.preventDefault();
            listEl.classList.remove("open");
            if (onSelect) onSelect(meds[idx]);
          });
        });
      } catch (_err) {
        listEl.classList.remove("open");
      }
    }

    inputEl.addEventListener("input", () => {
      const q = inputEl.value.trim();
      clearTimeout(timer);
      if (q.length < 1) {
        listEl.classList.remove("open");
        return;
      }
      timer = setTimeout(() => fetchSuggestions(q), 200);
    });

    inputEl.addEventListener("focus", () => {
      if (inputEl.value.trim().length >= 1) {
        fetchSuggestions(inputEl.value.trim());
      }
    });

    document.addEventListener("click", (e) => {
      if (!inputEl.contains(e.target) && !listEl.contains(e.target)) {
        listEl.classList.remove("open");
      }
    });
  }

  async function performLogout() {
    try {
      const res = await apiFetch("/api/logout", { method: "POST" });
      window.location.href = res.redirect_url || "/";
    } catch (err) {
      showToast(err.message || "Logout failed.", "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    // Mobile navbar toggle
    const navToggle = document.getElementById("nav-toggle");
    const navMenu = document.getElementById("nav-menu");
    if (navToggle && navMenu) {
      navToggle.addEventListener("click", () => {
        navMenu.classList.toggle("open");
      });
    }

    // Global logout button
    const logoutBtn = document.getElementById("global-logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", performLogout);
    }

    // Modal close buttons
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });
    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) {
          backdrop.classList.remove("open");
        }
      });
    });

    // Shared Location Modal handlers
    const gpsBtn = document.getElementById("modal-use-gps-btn");
    const saveLocBtn = document.getElementById("modal-save-location-btn");
    const manualInput = document.getElementById("modal-manual-location");

    if (gpsBtn) {
      gpsBtn.addEventListener("click", () => {
        detectGpsLocation((loc) => {
          closeModal("location-modal");
          showToast("GPS location applied.", "success");
          if (currentLocationCallback) currentLocationCallback(loc);
        });
      });
    }

    document.querySelectorAll(".quick-loc-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        if (manualInput) manualInput.value = chip.dataset.loc;
      });
    });

    if (saveLocBtn) {
      saveLocBtn.addEventListener("click", () => {
        const val = manualInput ? manualInput.value.trim() : "";
        if (!val) {
          showToast("Please enter a city, locality, or PIN code.", "error");
          return;
        }
        const loc = {
          lat: null,
          lng: null,
          label: val,
          manualQuery: val
        };
        saveLocation(loc);
        closeModal("location-modal");
        showToast(`Location set to ${val}`, "success");
        if (currentLocationCallback) currentLocationCallback(loc);
      });
    }
  });

  window.MedFind = {
    apiFetch,
    escapeHtml,
    statusBadgeClass,
    showToast,
    openModal,
    closeModal,
    getCsrfToken,
    setCsrfToken,
    getSavedLocation,
    saveLocation,
    detectGpsLocation,
    openLocationModal,
    attachAutocomplete,
    performLogout
  };
})();
