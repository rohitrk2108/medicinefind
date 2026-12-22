/**
 * MedFind Medicine Search & Pharmacy Availability Controller
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", () => {
    const boot = window.SEARCH_PAGE_BOOT || {};
    const searchForm = document.getElementById("medicine-search-form");
    const searchInput = document.getElementById("med-search-input");
    const autocompleteBox = document.getElementById("med-autocomplete");
    const sortEl = document.getElementById("filter-sort");
    const availEl = document.getElementById("filter-availability");
    const distEl = document.getElementById("filter-distance");
    const maxPriceEl = document.getElementById("filter-max-price");
    const pharmFilterEl = document.getElementById("filter-pharmacy-name");
    const resultsList = document.getElementById("pharmacy-results-list");
    const resultsCount = document.getElementById("results-count");
    const medSummary = document.getElementById("matched-medicines-summary");
    const locBadge = document.getElementById("active-location-badge");
    const locBtn = document.getElementById("search-location-btn");

    let mapInstance = null;
    let currentLocation = window.MedFind.getSavedLocation();
    if (boot.initialLocation) {
      currentLocation = {
        lat: null,
        lng: null,
        label: boot.initialLocation,
        manualQuery: boot.initialLocation
      };
      window.MedFind.saveLocation(currentLocation);
    }

    function updateLocationBadge() {
      if (currentLocation && currentLocation.label) {
        locBadge.textContent = `Location: ${currentLocation.label}`;
      } else {
        locBadge.textContent = "Location: Not set (Optional)";
      }
    }

    function initMap(pharmacies, resolvedCenter) {
      if (!mapInstance && window.MedFindMaps) {
        mapInstance = window.MedFindMaps.createMap({
          containerId: "search-map-container",
          bannerId: "map-mode-banner",
          drawerId: "search-map-drawer",
          onSelectPharmacy: (p) => highlightCard(p.id)
        });
      }
      if (mapInstance) {
        mapInstance.setData(pharmacies, resolvedCenter);
      }
    }

    function highlightCard(pharmacyId) {
      document.querySelectorAll(".pharmacy-result-card").forEach((card) => {
        card.classList.toggle("selected", Number(card.dataset.pharmacyId) === pharmacyId);
      });
    }

    function renderMatchedMedicines(medicines, query) {
      if (!query) {
        medSummary.innerHTML = "";
        return;
      }
      if (!medicines.length) {
        medSummary.innerHTML = `
          <div class="alert alert-info">
            <div>
              <strong>No catalog match for "${window.MedFind.escapeHtml(query)}".</strong>
              Check spelling or try searching by generic compound (e.g., Paracetamol, Cetirizine, Amoxicillin).
            </div>
          </div>`;
        return;
      }

      medSummary.innerHTML = `
        <div class="grid-${medicines.length === 1 ? "2" : "2"}" style="grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));">
          ${medicines
            .map(
              (m) => `
            <div class="card" style="padding:1.1rem 1.25rem; background:#ffffff;">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem;">
                <div>
                  <h3 style="margin:0 0 0.2rem; font-size:1.05rem;">${window.MedFind.escapeHtml(m.medicine_name)}</h3>
                  <div style="font-size:0.84rem; color:var(--text-secondary);">
                    Brand: <strong>${window.MedFind.escapeHtml(m.brand_name)}</strong>
                    ${m.generic_name ? ` &bull; Generic: <strong>${window.MedFind.escapeHtml(m.generic_name)}</strong>` : ""}
                  </div>
                </div>
                <span class="badge badge-verified">${window.MedFind.escapeHtml(m.category)}</span>
              </div>
              <p style="margin:0.55rem 0 0; font-size:0.86rem; color:var(--text-muted);">${window.MedFind.escapeHtml(m.description)}</p>
            </div>`
            )
            .join("")}
        </div>`;
    }

    function renderResults(results, medicines, query) {
      resultsCount.textContent = `${results.length} pharmacy result${results.length === 1 ? "" : "s"}`;

      if (!results.length) {
        const medMatchedMsg = medicines.length
          ? `We found <strong>${window.MedFind.escapeHtml(medicines[0].medicine_name)}</strong> in our catalog, but no registered pharmacy currently reports it matching your active filters.`
          : `No pharmacy stock matched "<strong>${window.MedFind.escapeHtml(query)}</strong>".`;

        resultsList.innerHTML = `
          <div class="card">
            <h3 style="margin:0 0 0.45rem;">No Available Stock Found</h3>
            <p style="margin:0 0 0.75rem; color:var(--text-secondary);">${medMatchedMsg}</p>
            <p style="margin:0; font-size:0.86rem; color:var(--text-muted);">
              Tip: Try widening your distance filter, resetting availability filters, or contacting nearby pharmacies directly.
            </p>
          </div>`;
        initMap([], currentLocation);
        return;
      }

      resultsList.innerHTML = results
        .map((item) => {
          const p = item.pharmacy;
          const m = item.medicine;
          const badgeCls = window.MedFind.statusBadgeClass(item.availability_status);
          const qtyText =
            item.availability_status === "Availability Not Confirmed"
              ? `Unconfirmed (last count: ${item.quantity})`
              : `${item.quantity} unit${item.quantity === 1 ? "" : "s"} reported`;
          const priceHtml =
            item.price !== null
              ? `<div class="price-tag">&#8377;${Number(item.price).toFixed(2)}</div>`
              : `<div style="font-size:0.88rem; color:var(--text-muted);">Price not listed</div>`;
          const distHtml =
            p.distance_km !== null && p.distance_km !== undefined
              ? `<span class="badge badge-verified">${p.distance_km} km away</span>`
              : "";

          return `
            <article class="pharmacy-result-card" data-pharmacy-id="${p.id}">
              <div class="result-card-top">
                <div>
                  <h3 style="margin:0 0 0.25rem; font-size:1.12rem;">${window.MedFind.escapeHtml(p.pharmacy_name)}</h3>
                  <div style="font-size:0.9rem; font-weight:600; color:var(--blue-700); margin-bottom:0.45rem;">
                    ${window.MedFind.escapeHtml(m.medicine_name)} (${window.MedFind.escapeHtml(m.brand_name)})
                  </div>
                  <div style="display:flex; gap:0.45rem; flex-wrap:wrap;">
                    <span class="badge ${badgeCls}">${window.MedFind.escapeHtml(item.availability_status)} &bull; ${qtyText}</span>
                    ${distHtml}
                  </div>
                </div>
                <div style="text-align:right;">
                  ${priceHtml}
                  <small style="color:var(--text-muted); display:block; margin-top:0.2rem;">
                    Updated ${window.MedFind.escapeHtml(item.last_updated_relative)}
                  </small>
                </div>
              </div>

              <div class="result-meta">
                <span><strong>Address:</strong> ${window.MedFind.escapeHtml(p.address)}, ${window.MedFind.escapeHtml(p.city)} - ${window.MedFind.escapeHtml(p.pincode)}</span>
                <span><strong>Phone:</strong> ${window.MedFind.escapeHtml(p.phone)}</span>
              </div>

              <div class="result-actions">
                <button type="button" class="btn btn-primary btn-sm view-map-btn" data-pid="${p.id}">View on Map</button>
                <button type="button" class="btn btn-soft-blue btn-sm directions-btn" data-pid="${p.id}">Get Directions</button>
                <a href="tel:${window.MedFind.escapeHtml(p.phone)}" class="btn btn-soft-green btn-sm">Call Pharmacy</a>
                <a href="/pharmacy/${p.id}" class="btn btn-outline btn-sm">View Store</a>
              </div>
            </article>
          `;
        })
        .join("");

      const uniquePharmacies = [];
      const seen = new Set();
      results.forEach((item) => {
        if (item.pharmacy && !seen.has(item.pharmacy.id)) {
          seen.add(item.pharmacy.id);
          uniquePharmacies.push(item.pharmacy);
        }
      });

      resultsList.querySelectorAll(".view-map-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const pid = Number(btn.dataset.pid);
          const pharm = uniquePharmacies.find((x) => x.id === pid);
          highlightCard(pid);
          if (mapInstance && pharm) mapInstance.focusPharmacy(pharm, false);
        });
      });

      resultsList.querySelectorAll(".directions-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const pid = Number(btn.dataset.pid);
          const pharm = uniquePharmacies.find((x) => x.id === pid);
          highlightCard(pid);
          if (mapInstance && pharm) mapInstance.focusPharmacy(pharm, true);
        });
      });

      return uniquePharmacies;
    }

    async function runSearch(recordHistory = true) {
      const q = searchInput.value.trim();
      if (!q) {
        window.MedFind.showToast("Please enter a medicine name, brand, or generic compound.", "error");
        return;
      }

      const params = new URLSearchParams();
      params.set("q", q);
      params.set("sort_by", sortEl.value);
      params.set("availability", availEl.value);
      if (distEl.value) params.set("max_distance", distEl.value);
      if (maxPriceEl.value.trim()) params.set("max_price", maxPriceEl.value.trim());
      if (pharmFilterEl.value.trim()) params.set("pharmacy_name", pharmFilterEl.value.trim());
      if (recordHistory) params.set("record_history", "1");

      if (currentLocation) {
        if (currentLocation.lat !== null && currentLocation.lng !== null) {
          params.set("lat", currentLocation.lat);
          params.set("lng", currentLocation.lng);
        } else if (currentLocation.manualQuery) {
          params.set("location", currentLocation.manualQuery);
        }
      }

      resultsList.innerHTML = `<div class="card">Searching pharmacy stock in database...</div>`;
      try {
        const res = await window.MedFind.apiFetch(`/api/inventory/search?${params.toString()}`);
        renderMatchedMedicines(res.medicines || [], q);
        const pharmacies = renderResults(res.results || [], res.medicines || [], q);
        initMap(pharmacies || [], res.resolved_location || currentLocation);
      } catch (err) {
        resultsList.innerHTML = `<div class="alert alert-error">${window.MedFind.escapeHtml(err.message)}</div>`;
      }
    }

    if (searchInput && autocompleteBox) {
      window.MedFind.attachAutocomplete(searchInput, autocompleteBox, (med) => {
        searchInput.value = med.medicine_name;
        runSearch(true);
      });
    }

    searchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      runSearch(true);
    });

    [sortEl, availEl, distEl].forEach((el) => {
      el.addEventListener("change", () => {
        if (searchInput.value.trim()) runSearch(false);
      });
    });

    [maxPriceEl, pharmFilterEl].forEach((el) => {
      let t = null;
      el.addEventListener("input", () => {
        clearTimeout(t);
        t = setTimeout(() => {
          if (searchInput.value.trim()) runSearch(false);
        }, 300);
      });
    });

    document.querySelectorAll(".quick-med-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        searchInput.value = btn.dataset.q;
        runSearch(true);
      });
    });

    locBtn.addEventListener("click", () => {
      window.MedFind.openLocationModal((loc) => {
        currentLocation = loc;
        updateLocationBadge();
        if (searchInput.value.trim()) runSearch(false);
      });
    });

    const recenterBtn = document.getElementById("map-recenter-btn");
    if (recenterBtn) {
      recenterBtn.addEventListener("click", () => {
        if (mapInstance) mapInstance.resetView();
      });
    }

    updateLocationBadge();
    if (boot.initialQuery) {
      runSearch(true);
    } else {
      initMap([], currentLocation);
    }
  });
})();
