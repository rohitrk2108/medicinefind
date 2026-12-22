/**
 * MedFind Dashboards Controller (Customer, Pharmacy Partner, and Administrator)
 */
(function () {
  "use strict";

  function initDashTabs() {
    const btns = document.querySelectorAll("[data-dash-tab]");
    btns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.dashTab;
        btns.forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".dash-panel").forEach((panel) => {
          panel.classList.toggle("active", panel.id === target);
        });
      });
    });
  }

  /* ========================================================================
     1. CUSTOMER DASHBOARD
     ======================================================================== */
  function initCustomerDashboard() {
    const searchForm = document.getElementById("cust-search-form");
    if (!searchForm) return;

    const searchInput = document.getElementById("cust-search-input");
    const searchResultsEl = document.getElementById("cust-search-results");
    const historyEl = document.getElementById("cust-history-list");
    const nearbyEl = document.getElementById("cust-nearby-list");
    const historyCountEl = document.getElementById("cust-history-count");
    const nearbyCountEl = document.getElementById("cust-nearby-count");
    const logoutBtn = document.getElementById("dash-logout-btn");

    if (logoutBtn) {
      logoutBtn.addEventListener("click", window.MedFind.performLogout);
    }

    async function loadHistory() {
      try {
        const res = await window.MedFind.apiFetch("/api/user/history");
        const history = res.history || [];
        historyCountEl.textContent = history.length;
        if (!history.length) {
          historyEl.innerHTML = `<p style="margin:0; color:var(--text-muted); font-size:0.9rem;">You haven't searched any medicines yet.</p>`;
          return;
        }
        historyEl.innerHTML = history
          .map(
            (h) => `
          <div style="display:flex; justify-content:space-between; align-items:center; padding:0.55rem 0; border-bottom:1px solid #f1f5f9;">
            <div>
              <strong>${window.MedFind.escapeHtml(h.search_query)}</strong>
              ${h.medicine ? `<div style="font-size:0.78rem; color:var(--text-muted);">${window.MedFind.escapeHtml(h.medicine.brand_name)} &bull; ${window.MedFind.escapeHtml(h.medicine.category)}</div>` : ""}
            </div>
            <button type="button" class="btn btn-soft-blue btn-sm rerun-search-btn" data-q="${window.MedFind.escapeHtml(h.search_query)}">Search Again</button>
          </div>`
          )
          .join("");

        historyEl.querySelectorAll(".rerun-search-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            searchInput.value = btn.dataset.q;
            runQuickSearch(btn.dataset.q);
          });
        });
      } catch (_err) {
        historyEl.textContent = "Unable to load search history.";
      }
    }

    async function loadNearby() {
      const loc = window.USER_PROFILE_LOCATION || "";
      try {
        const res = await window.MedFind.apiFetch(
          `/api/pharmacies/nearby?location=${encodeURIComponent(loc)}`
        );
        const pharmacies = res.pharmacies || [];
        nearbyCountEl.textContent = pharmacies.length;
        if (!pharmacies.length) {
          nearbyEl.innerHTML = `<p style="margin:0; color:var(--text-muted);">No pharmacies listed near your PIN yet.</p>`;
          return;
        }
        nearbyEl.innerHTML = pharmacies
          .slice(0, 4)
          .map(
            (p) => `
          <div style="padding:0.65rem 0; border-bottom:1px solid #f1f5f9; display:flex; justify-content:space-between; gap:0.75rem; align-items:center;">
            <div>
              <strong style="font-size:0.95rem;">${window.MedFind.escapeHtml(p.pharmacy_name)}</strong>
              <div style="font-size:0.8rem; color:var(--text-muted);">${window.MedFind.escapeHtml(p.address)} (${p.distance_km !== null ? p.distance_km + " km" : p.pincode})</div>
            </div>
            <a href="/pharmacy/${p.id}" class="btn btn-outline btn-sm">View</a>
          </div>`
          )
          .join("");
      } catch (_err) {
        nearbyEl.textContent = "Unable to load nearby pharmacies.";
      }
    }

    async function runQuickSearch(q) {
      const loc = window.USER_PROFILE_LOCATION || "";
      searchResultsEl.innerHTML = "Searching...";
      try {
        const res = await window.MedFind.apiFetch(
          `/api/inventory/search?q=${encodeURIComponent(q)}&location=${encodeURIComponent(loc)}&record_history=1`
        );
        const items = res.results || [];
        if (!items.length) {
          searchResultsEl.innerHTML = `<div class="alert alert-info" style="margin:0;">No registered pharmacy currently reports stock for "${window.MedFind.escapeHtml(q)}".</div>`;
        } else {
          searchResultsEl.innerHTML = items
            .slice(0, 5)
            .map(
              (item) => `
            <div style="padding:0.7rem; border:1px solid var(--border-subtle); border-radius:8px; margin-bottom:0.55rem;">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                <strong>${window.MedFind.escapeHtml(item.pharmacy.pharmacy_name)}</strong>
                <span class="badge ${window.MedFind.statusBadgeClass(item.availability_status)}">${window.MedFind.escapeHtml(item.availability_status)} (${item.quantity})</span>
              </div>
              <div style="font-size:0.82rem; color:var(--text-secondary); margin-top:0.25rem;">
                ${window.MedFind.escapeHtml(item.medicine.medicine_name)} &bull;
                ${item.price !== null ? "&#8377;" + Number(item.price).toFixed(2) : "Price N/A"} &bull;
                Phone: ${window.MedFind.escapeHtml(item.pharmacy.phone)}
              </div>
            </div>`
            )
            .join("") + `<a href="/medicines?q=${encodeURIComponent(q)}" class="btn btn-soft-blue btn-sm">Open Full Results &amp; Map</a>`;
        }
        loadHistory();
      } catch (err) {
        searchResultsEl.innerHTML = `<div class="alert alert-error">${window.MedFind.escapeHtml(err.message)}</div>`;
      }
    }

    searchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = searchInput.value.trim();
      if (q) runQuickSearch(q);
    });

    const profileForm = document.getElementById("cust-profile-form");
    const profileAlert = document.getElementById("cust-profile-alert");
    profileForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      profileAlert.style.display = "none";
      try {
        const res = await window.MedFind.apiFetch("/api/user/profile", {
          method: "PUT",
          body: JSON.stringify({
            full_name: document.getElementById("prof-name").value.trim(),
            phone: document.getElementById("prof-phone").value.trim(),
            address: document.getElementById("prof-address").value.trim(),
            city: document.getElementById("prof-city").value.trim(),
            pincode: document.getElementById("prof-pincode").value.trim()
          })
        });
        profileAlert.className = "alert alert-success";
        profileAlert.textContent = res.message;
        profileAlert.style.display = "flex";
        window.USER_PROFILE_LOCATION = res.user.pincode;
        loadNearby();
      } catch (err) {
        profileAlert.className = "alert alert-error";
        profileAlert.textContent = err.message;
        profileAlert.style.display = "flex";
      }
    });

    loadHistory();
    loadNearby();
  }

  /* ========================================================================
     2. PHARMACY DASHBOARD
     ======================================================================== */
  function initPharmacyDashboard() {
    const tbody = document.getElementById("pharm-inv-tbody");
    if (!tbody) return;

    let fullInventory = [];
    let catalogMedicines = [];
    let pharmacyInfo = null;

    const approvalBadge = document.getElementById("pharm-approval-badge");
    const statusAlert = document.getElementById("pharm-status-alert");
    const addBtn = document.getElementById("open-add-inv-btn");
    const invSearch = document.getElementById("pharm-inv-search");
    const medSelect = document.getElementById("inv-medicine-select");
    const newMedFields = document.getElementById("inv-new-med-fields");
    const invForm = document.getElementById("inv-modal-form");
    const invModalAlert = document.getElementById("inv-modal-alert");

    async function loadCatalogMedicines() {
      try {
        const res = await window.MedFind.apiFetch("/api/medicines");
        catalogMedicines = res.medicines || [];
        medSelect.innerHTML =
          `<option value="">-- Choose an existing medicine --</option>` +
          `<option value="__new__">+ Add a New Medicine to Catalog</option>` +
          catalogMedicines
            .map(
              (m) =>
                `<option value="${m.id}">${window.MedFind.escapeHtml(m.medicine_name)} (${window.MedFind.escapeHtml(m.brand_name)})</option>`
            )
            .join("");
      } catch (_err) {
        // Ignore
      }
    }

    function renderInventoryRows() {
      const q = (invSearch.value || "").trim().toLowerCase();
      const rows = q
        ? fullInventory.filter(
            (i) =>
              (i.medicine?.medicine_name || "").toLowerCase().includes(q) ||
              (i.medicine?.brand_name || "").toLowerCase().includes(q) ||
              (i.medicine?.category || "").toLowerCase().includes(q)
          )
        : fullInventory;

      if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; color:var(--text-muted);">No inventory records found.</td></tr>`;
        return;
      }

      tbody.innerHTML = rows
        .map(
          (item) => `
        <tr>
          <td><strong>${window.MedFind.escapeHtml(item.medicine?.medicine_name)}</strong></td>
          <td>${window.MedFind.escapeHtml(item.medicine?.brand_name)}<br><small style="color:var(--text-muted);">${window.MedFind.escapeHtml(item.medicine?.generic_name || "-")}</small></td>
          <td>${window.MedFind.escapeHtml(item.medicine?.category)}</td>
          <td><strong>${item.quantity}</strong></td>
          <td>${item.price !== null ? "&#8377;" + Number(item.price).toFixed(2) : "Not listed"}</td>
          <td><span class="badge ${window.MedFind.statusBadgeClass(item.availability_status)}">${window.MedFind.escapeHtml(item.availability_status)}</span></td>
          <td><small>${window.MedFind.escapeHtml(item.last_updated_relative)}</small></td>
          <td>
            <div style="display:flex; gap:0.35rem;">
              <button type="button" class="btn btn-soft-blue btn-sm edit-inv-btn" data-id="${item.id}">Edit</button>
              <button type="button" class="btn btn-danger btn-sm del-inv-btn" data-id="${item.id}">Delete</button>
            </div>
          </td>
        </tr>`
        )
        .join("");

      tbody.querySelectorAll(".edit-inv-btn").forEach((btn) => {
        btn.addEventListener("click", () => openEditModal(Number(btn.dataset.id)));
      });
      tbody.querySelectorAll(".del-inv-btn").forEach((btn) => {
        btn.addEventListener("click", () => deleteInventoryItem(Number(btn.dataset.id)));
      });
    }

    function openAddModal() {
      document.getElementById("inv-modal-title").textContent = "Add Medicine to Inventory";
      document.getElementById("inv-edit-id").value = "";
      document.getElementById("inv-select-med-wrap").style.display = "block";
      medSelect.value = "";
      newMedFields.style.display = "none";
      document.getElementById("inv-quantity").value = "20";
      document.getElementById("inv-price").value = "";
      document.getElementById("inv-confirm-stock").checked = true;
      invModalAlert.style.display = "none";
      window.MedFind.openModal("inv-modal");
    }

    function openEditModal(invId) {
      const item = fullInventory.find((i) => i.id === invId);
      if (!item) return;
      document.getElementById("inv-modal-title").textContent = `Update Stock: ${item.medicine.medicine_name}`;
      document.getElementById("inv-edit-id").value = String(item.id);
      document.getElementById("inv-select-med-wrap").style.display = "none";
      newMedFields.style.display = "none";
      document.getElementById("inv-quantity").value = item.quantity;
      document.getElementById("inv-price").value = item.price !== null ? item.price : "";
      document.getElementById("inv-confirm-stock").checked =
        item.availability_status !== "Availability Not Confirmed";
      invModalAlert.style.display = "none";
      window.MedFind.openModal("inv-modal");
    }

    async function deleteInventoryItem(invId) {
      if (!confirm("Remove this medicine from your pharmacy inventory?")) return;
      try {
        await window.MedFind.apiFetch(`/api/inventory/${invId}`, { method: "DELETE" });
        window.MedFind.showToast("Inventory record removed.", "success");
        loadDashboard();
      } catch (err) {
        window.MedFind.showToast(err.message, "error");
      }
    }

    async function loadDashboard() {
      try {
        const res = await window.MedFind.apiFetch("/api/pharmacy/dashboard");
        pharmacyInfo = res.pharmacy;
        fullInventory = res.inventory || [];
        const s = res.summary;

        document.getElementById("pharm-dash-title").textContent = pharmacyInfo.pharmacy_name;
        document.getElementById("pharm-dash-subtitle").textContent =
          `${pharmacyInfo.address}, ${pharmacyInfo.city} - ${pharmacyInfo.pincode} • License: ${pharmacyInfo.registration_number}`;

        if (pharmacyInfo.approval_status === "approved") {
          approvalBadge.className = "badge badge-in-stock";
          approvalBadge.textContent = pharmacyInfo.is_verified ? "Approved & Verified" : "Approved";
          statusAlert.style.display = "none";
          addBtn.disabled = false;
        } else if (pharmacyInfo.approval_status === "pending") {
          approvalBadge.className = "badge badge-pending";
          approvalBadge.textContent = "Pending Admin Approval";
          statusAlert.className = "alert alert-warning";
          statusAlert.textContent =
            "Your pharmacy registration is awaiting administrator approval. Once approved, you can publish and update live inventory.";
          statusAlert.style.display = "flex";
          addBtn.disabled = true;
        } else {
          approvalBadge.className = "badge badge-rejected";
          approvalBadge.textContent = "Registration Rejected";
          statusAlert.className = "alert alert-error";
          statusAlert.textContent = "Your pharmacy application was rejected. Contact MedFind support for details.";
          statusAlert.style.display = "flex";
          addBtn.disabled = true;
        }

        document.getElementById("kpi-total-meds").textContent = s.total_medicines;
        document.getElementById("kpi-avail-meds").textContent = s.available_medicines;
        document.getElementById("kpi-low-meds").textContent = s.low_stock_medicines;
        document.getElementById("kpi-out-meds").textContent = s.out_of_stock_medicines;
        document.getElementById("kpi-unconfirmed-meds").textContent = s.unconfirmed_medicines;

        // Populate profile form
        document.getElementById("pp-name").value = pharmacyInfo.pharmacy_name;
        document.getElementById("pp-phone").value = pharmacyInfo.phone;
        document.getElementById("pp-address").value = pharmacyInfo.address;
        document.getElementById("pp-city").value = pharmacyInfo.city;
        document.getElementById("pp-pincode").value = pharmacyInfo.pincode;
        document.getElementById("pp-lat").value = pharmacyInfo.latitude ?? "";
        document.getElementById("pp-lng").value = pharmacyInfo.longitude ?? "";

        // Recent updates & approval logs
        const updatesEl = document.getElementById("pharm-recent-updates");
        updatesEl.innerHTML = (res.recent_updates || []).length
          ? res.recent_updates
              .map(
                (u) => `
            <div style="padding:0.55rem 0; border-bottom:1px solid #f1f5f9; display:flex; justify-content:space-between; gap:0.5rem;">
              <div>
                <strong>${window.MedFind.escapeHtml(u.medicine?.medicine_name)}</strong>
                <div style="font-size:0.8rem; color:var(--text-muted);">Qty: ${u.quantity} &bull; ${u.last_updated_relative}</div>
              </div>
              <span class="badge ${window.MedFind.statusBadgeClass(u.availability_status)}">${window.MedFind.escapeHtml(u.availability_status)}</span>
            </div>`
              )
              .join("")
          : `<p style="color:var(--text-muted);">No inventory updates yet.</p>`;

        const logsEl = document.getElementById("pharm-approval-logs");
        logsEl.innerHTML = (res.approval_logs || []).length
          ? res.approval_logs
              .map(
                (l) => `
            <div style="padding:0.55rem 0; border-bottom:1px solid #f1f5f9;">
              <strong style="text-transform:capitalize;">${window.MedFind.escapeHtml(l.action)}</strong>
              <span style="font-size:0.8rem; color:var(--text-muted);">by ${window.MedFind.escapeHtml(l.admin_name || "Admin")}</span>
              <div style="font-size:0.85rem; color:var(--text-secondary);">${window.MedFind.escapeHtml(l.remarks || "")}</div>
            </div>`
              )
              .join("")
          : `<p style="color:var(--text-muted);">No approval log entries yet.</p>`;

        renderInventoryRows();
      } catch (err) {
        window.MedFind.showToast(err.message, "error");
      }
    }

    addBtn.addEventListener("click", openAddModal);
    invSearch.addEventListener("input", renderInventoryRows);

    medSelect.addEventListener("change", () => {
      newMedFields.style.display = medSelect.value === "__new__" ? "block" : "none";
    });

    invForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      invModalAlert.style.display = "none";
      const editId = document.getElementById("inv-edit-id").value;
      const quantity = document.getElementById("inv-quantity").value;
      const price = document.getElementById("inv-price").value;
      const confirmStock = document.getElementById("inv-confirm-stock").checked;

      try {
        if (editId) {
          await window.MedFind.apiFetch(`/api/inventory/${editId}`, {
            method: "PUT",
            body: JSON.stringify({ quantity, price, confirm_stock: confirmStock })
          });
          window.MedFind.showToast("Inventory updated!", "success");
        } else {
          const payload = { quantity, price, confirm_stock: confirmStock };
          if (medSelect.value === "__new__") {
            payload.medicine_name = document.getElementById("new-med-name").value.trim();
            payload.brand_name = document.getElementById("new-med-brand").value.trim();
            payload.generic_name = document.getElementById("new-med-generic").value.trim();
            payload.category = document.getElementById("new-med-category").value.trim();
            payload.description = document.getElementById("new-med-desc").value.trim();
          } else {
            payload.medicine_id = medSelect.value;
          }
          await window.MedFind.apiFetch("/api/inventory", {
            method: "POST",
            body: JSON.stringify(payload)
          });
          window.MedFind.showToast("Medicine added to inventory!", "success");
          await loadCatalogMedicines();
        }
        window.MedFind.closeModal("inv-modal");
        loadDashboard();
      } catch (err) {
        invModalAlert.className = "alert alert-error";
        invModalAlert.textContent = err.message;
        invModalAlert.style.display = "flex";
      }
    });

    document.getElementById("pharm-profile-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertBox = document.getElementById("pharm-profile-alert");
      alertBox.style.display = "none";
      try {
        const res = await window.MedFind.apiFetch("/api/pharmacy/profile", {
          method: "PUT",
          body: JSON.stringify({
            pharmacy_name: document.getElementById("pp-name").value.trim(),
            phone: document.getElementById("pp-phone").value.trim(),
            address: document.getElementById("pp-address").value.trim(),
            city: document.getElementById("pp-city").value.trim(),
            pincode: document.getElementById("pp-pincode").value.trim(),
            latitude: document.getElementById("pp-lat").value.trim(),
            longitude: document.getElementById("pp-lng").value.trim()
          })
        });
        alertBox.className = "alert alert-success";
        alertBox.textContent = res.message;
        alertBox.style.display = "flex";
        loadDashboard();
      } catch (err) {
        alertBox.className = "alert alert-error";
        alertBox.textContent = err.message;
        alertBox.style.display = "flex";
      }
    });

    loadCatalogMedicines();
    loadDashboard();
  }

  /* ========================================================================
     3. ADMIN DASHBOARD
     ======================================================================== */
  function drawSimpleFallbackBarChart(canvas, labels, values, colors) {
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const width = canvas.parentElement.clientWidth || 300;
    const height = 220;
    canvas.width = width;
    canvas.height = height;
    ctx.clearRect(0, 0, width, height);

    const maxVal = Math.max(1, ...values);
    const barW = Math.min(48, Math.floor((width - 40) / Math.max(1, labels.length)) - 12);
    const gap = Math.floor((width - 40 - barW * labels.length) / Math.max(1, labels.length + 1));

    labels.forEach((lbl, idx) => {
      const val = values[idx] || 0;
      const barH = Math.round((val / maxVal) * (height - 65));
      const x = 20 + gap + idx * (barW + gap);
      const y = height - 35 - barH;

      ctx.fillStyle = colors[idx % colors.length];
      ctx.fillRect(x, y, barW, barH);

      ctx.fillStyle = "#0f172a";
      ctx.font = "700 11px system-ui";
      ctx.fillText(String(val), x + barW / 2 - 4, y - 6);

      ctx.fillStyle = "#475569";
      ctx.font = "600 10px system-ui";
      const shortLbl = lbl.length > 10 ? lbl.slice(0, 9) + ".." : lbl;
      ctx.fillText(shortLbl, x - 2, height - 15);
    });
  }

  function initAdminDashboard() {
    const pharmTbody = document.getElementById("adm-pharmacies-tbody");
    if (!pharmTbody) return;

    const chartInstances = {};
    let adminPharmacies = [];
    let adminMedicines = [];

    function renderChart(canvasId, type, labels, values, colors) {
      const canvas = document.getElementById(canvasId);
      if (!canvas) return;
      if (typeof window.Chart !== "undefined") {
        if (chartInstances[canvasId]) {
          chartInstances[canvasId].destroy();
        }
        chartInstances[canvasId] = new window.Chart(canvas, {
          type,
          data: {
            labels,
            datasets: [{ data: values, backgroundColor: colors, borderWidth: 1 }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: type !== "bar", position: "bottom" } }
          }
        });
      } else {
        drawSimpleFallbackBarChart(canvas, labels, values, colors);
      }
    }

    async function loadAnalytics() {
      const res = await window.MedFind.apiFetch("/api/admin/dashboard");
      const a = res.analytics;
      document.getElementById("adm-kpi-users").textContent = a.total_users;
      document.getElementById("adm-kpi-pharmacies").textContent = a.total_pharmacies;
      document.getElementById("adm-kpi-pending").textContent = a.pending_pharmacies;
      document.getElementById("adm-kpi-medicines").textContent = a.total_medicines;
      document.getElementById("adm-kpi-stock").textContent = a.total_stock_records;

      const invStatus = res.charts.inventory_status || {};
      renderChart(
        "chart-stock-status",
        "doughnut",
        Object.keys(invStatus),
        Object.values(invStatus),
        ["#10b981", "#f59e0b", "#ef4444", "#94a3b8"]
      );

      const pharmStatus = res.charts.pharmacy_status || {};
      renderChart(
        "chart-pharmacy-status",
        "doughnut",
        Object.keys(pharmStatus),
        Object.values(pharmStatus),
        ["#0284c7", "#f59e0b", "#ef4444"]
      );

      const cats = (res.charts.medicine_categories || []).slice(0, 6);
      renderChart(
        "chart-med-categories",
        "bar",
        cats.map((c) => c.category),
        cats.map((c) => c.count),
        ["#0284c7", "#059669", "#0ea5e9", "#10b981", "#3b82f6", "#14b8a6"]
      );

      const logsTbody = document.getElementById("adm-logs-tbody");
      logsTbody.innerHTML = (res.approval_logs || []).length
        ? res.approval_logs
            .map(
              (l) => `
          <tr>
            <td><strong>${window.MedFind.escapeHtml(l.pharmacy_name)}</strong></td>
            <td><span class="badge ${l.action === "approved" || l.action === "verified" ? "badge-in-stock" : "badge-rejected"}">${window.MedFind.escapeHtml(l.action)}</span></td>
            <td>${window.MedFind.escapeHtml(l.admin_name)}</td>
            <td>${window.MedFind.escapeHtml(l.remarks || "-")}</td>
            <td><small>${window.MedFind.escapeHtml((l.created_at || "").slice(0, 19).replace("T", " "))}</small></td>
          </tr>`
            )
            .join("")
        : `<tr><td colspan="5" style="text-align:center;">No approval logs yet.</td></tr>`;
    }

    async function loadPharmacies() {
      const status = document.getElementById("adm-pharm-filter").value;
      const res = await window.MedFind.apiFetch(
        `/api/admin/pharmacies${status ? "?status=" + encodeURIComponent(status) : ""}`
      );
      adminPharmacies = res.pharmacies || [];
      pharmTbody.innerHTML = adminPharmacies.length
        ? adminPharmacies
            .map((p) => {
              const statusCls =
                p.approval_status === "approved"
                  ? "badge-in-stock"
                  : p.approval_status === "pending"
                  ? "badge-pending"
                  : "badge-rejected";
              return `
            <tr>
              <td><strong>${window.MedFind.escapeHtml(p.pharmacy_name)}</strong><br><small style="color:var(--text-muted);">${window.MedFind.escapeHtml(p.address)}</small></td>
              <td>${window.MedFind.escapeHtml(p.owner_name || "-")}<br><small>${window.MedFind.escapeHtml(p.phone)}</small></td>
              <td>${window.MedFind.escapeHtml(p.city)} (${window.MedFind.escapeHtml(p.pincode)})</td>
              <td><code>${window.MedFind.escapeHtml(p.registration_number)}</code></td>
              <td><span class="badge ${statusCls}">${window.MedFind.escapeHtml(p.approval_status)}</span></td>
              <td>${p.is_verified ? '<span class="badge badge-verified">Verified</span>' : "Unverified"}</td>
              <td>
                <div style="display:flex; gap:0.35rem; flex-wrap:wrap;">
                  ${p.approval_status !== "approved" ? `<button type="button" class="btn btn-success btn-sm adm-approve-btn" data-id="${p.id}" data-action="approved">Approve</button>` : ""}
                  ${p.approval_status !== "rejected" ? `<button type="button" class="btn btn-danger btn-sm adm-approve-btn" data-id="${p.id}" data-action="rejected">Reject</button>` : ""}
                  <button type="button" class="btn btn-soft-blue btn-sm adm-edit-pharm-btn" data-id="${p.id}">Edit / Verify</button>
                </div>
              </td>
            </tr>`;
            })
            .join("")
        : `<tr><td colspan="7" style="text-align:center;">No pharmacies found.</td></tr>`;

      pharmTbody.querySelectorAll(".adm-approve-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const pid = Number(btn.dataset.id);
          const action = btn.dataset.action;
          const remarks = prompt(
            `Enter remarks for marking pharmacy as ${action}:`,
            action === "approved" ? "Drug license verified." : "Incomplete license documentation."
          );
          if (remarks === null) return;
          try {
            const res = await window.MedFind.apiFetch(`/api/admin/pharmacies/${pid}/approve`, {
              method: "PUT",
              body: JSON.stringify({ action, remarks })
            });
            window.MedFind.showToast(res.message, "success");
            refreshAll();
          } catch (err) {
            window.MedFind.showToast(err.message, "error");
          }
        });
      });

      pharmTbody.querySelectorAll(".adm-edit-pharm-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const p = adminPharmacies.find((x) => x.id === Number(btn.dataset.id));
          if (!p) return;
          document.getElementById("adm-pharm-id").value = p.id;
          document.getElementById("adm-p-name").value = p.pharmacy_name;
          document.getElementById("adm-p-phone").value = p.phone;
          document.getElementById("adm-p-reg").value = p.registration_number;
          document.getElementById("adm-p-address").value = p.address;
          document.getElementById("adm-p-city").value = p.city;
          document.getElementById("adm-p-pin").value = p.pincode;
          document.getElementById("adm-p-verified").checked = Boolean(p.is_verified);
          window.MedFind.openModal("adm-pharm-modal");
        });
      });
    }

    async function loadUsers() {
      const role = document.getElementById("adm-user-role-filter").value;
      const q = document.getElementById("adm-user-q").value.trim();
      const params = new URLSearchParams();
      if (role) params.set("role", role);
      if (q) params.set("q", q);

      const res = await window.MedFind.apiFetch(`/api/admin/users?${params.toString()}`);
      const usersTbody = document.getElementById("adm-users-tbody");
      const users = res.users || [];
      usersTbody.innerHTML = users
        .map(
          (u) => `
        <tr>
          <td><strong>${window.MedFind.escapeHtml(u.full_name)}</strong></td>
          <td>${window.MedFind.escapeHtml(u.email)}<br><small>${window.MedFind.escapeHtml(u.phone)}</small></td>
          <td>${window.MedFind.escapeHtml(u.city)} (${window.MedFind.escapeHtml(u.pincode)})</td>
          <td><span class="badge badge-verified" style="text-transform:capitalize;">${window.MedFind.escapeHtml(u.role)}</span></td>
          <td><span class="badge ${u.is_active ? "badge-in-stock" : "badge-out-of-stock"}">${u.is_active ? "Active" : "Deactivated"}</span></td>
          <td>
            ${
              u.role !== "admin"
                ? `<button type="button" class="btn ${u.is_active ? "btn-danger" : "btn-success"} btn-sm toggle-user-btn" data-id="${u.id}" data-active="${u.is_active}">
                     ${u.is_active ? "Deactivate" : "Activate"}
                   </button>`
                : `<small style="color:var(--text-muted);">Admin</small>`
            }
          </td>
        </tr>`
        )
        .join("");

      usersTbody.querySelectorAll(".toggle-user-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const uid = Number(btn.dataset.id);
          const nextActive = btn.dataset.active !== "true";
          try {
            const res = await window.MedFind.apiFetch(`/api/admin/users/${uid}/status`, {
              method: "PUT",
              body: JSON.stringify({ is_active: nextActive })
            });
            window.MedFind.showToast(res.message, "success");
            loadUsers();
          } catch (err) {
            window.MedFind.showToast(err.message, "error");
          }
        });
      });
    }

    async function loadMedicines() {
      const res = await window.MedFind.apiFetch("/api/admin/medicines");
      adminMedicines = res.medicines || [];
      const medsTbody = document.getElementById("adm-medicines-tbody");
      medsTbody.innerHTML = adminMedicines
        .map(
          (m) => `
        <tr>
          <td><strong>${window.MedFind.escapeHtml(m.medicine_name)}</strong></td>
          <td>${window.MedFind.escapeHtml(m.brand_name)}</td>
          <td>${window.MedFind.escapeHtml(m.generic_name || "-")}</td>
          <td>${window.MedFind.escapeHtml(m.category)}</td>
          <td>${m.inventory_count}</td>
          <td>
            <div style="display:flex; gap:0.35rem;">
              <button type="button" class="btn btn-soft-blue btn-sm adm-edit-med-btn" data-id="${m.id}">Edit</button>
              <button type="button" class="btn btn-danger btn-sm adm-del-med-btn" data-id="${m.id}">Delete</button>
            </div>
          </td>
        </tr>`
        )
        .join("");

      medsTbody.querySelectorAll(".adm-edit-med-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const m = adminMedicines.find((x) => x.id === Number(btn.dataset.id));
          if (!m) return;
          document.getElementById("adm-med-modal-title").textContent = "Edit Medicine";
          document.getElementById("adm-med-id").value = m.id;
          document.getElementById("adm-med-name").value = m.medicine_name;
          document.getElementById("adm-med-brand").value = m.brand_name;
          document.getElementById("adm-med-generic").value = m.generic_name || "";
          document.getElementById("adm-med-cat").value = m.category;
          document.getElementById("adm-med-desc").value = m.description;
          window.MedFind.openModal("adm-med-modal");
        });
      });

      medsTbody.querySelectorAll(".adm-del-med-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!confirm("Delete this medicine and its stock records?")) return;
          try {
            const res = await window.MedFind.apiFetch(`/api/admin/medicines/${btn.dataset.id}`, {
              method: "DELETE"
            });
            window.MedFind.showToast(res.message, "success");
            refreshAll();
          } catch (err) {
            window.MedFind.showToast(err.message, "error");
          }
        });
      });
    }

    async function loadAllInventory() {
      const res = await window.MedFind.apiFetch("/api/admin/inventory");
      const invTbody = document.getElementById("adm-inventory-tbody");
      invTbody.innerHTML = (res.inventory || [])
        .map(
          (i) => `
        <tr>
          <td>${window.MedFind.escapeHtml(i.pharmacy?.pharmacy_name)}</td>
          <td><strong>${window.MedFind.escapeHtml(i.medicine?.medicine_name)}</strong> (${window.MedFind.escapeHtml(i.medicine?.brand_name)})</td>
          <td>${i.quantity}</td>
          <td>${i.price !== null ? "&#8377;" + Number(i.price).toFixed(2) : "-"}</td>
          <td><span class="badge ${window.MedFind.statusBadgeClass(i.availability_status)}">${window.MedFind.escapeHtml(i.availability_status)}</span></td>
          <td><small>${window.MedFind.escapeHtml(i.last_updated_relative)}</small></td>
        </tr>`
        )
        .join("");
    }

    function openAddMedicineModal() {
      document.getElementById("adm-med-modal-title").textContent = "Add Medicine to Catalog";
      document.getElementById("adm-med-id").value = "";
      document.getElementById("adm-med-form").reset();
      window.MedFind.openModal("adm-med-modal");
    }

    document.getElementById("admin-add-med-btn").addEventListener("click", openAddMedicineModal);
    document.getElementById("adm-add-med-inline").addEventListener("click", openAddMedicineModal);
    document.getElementById("admin-refresh-btn").addEventListener("click", refreshAll);
    document.getElementById("adm-pharm-filter").addEventListener("change", loadPharmacies);
    document.getElementById("adm-user-role-filter").addEventListener("change", loadUsers);
    document.getElementById("adm-user-q").addEventListener("input", loadUsers);

    document.getElementById("adm-med-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("adm-med-id").value;
      const payload = {
        medicine_name: document.getElementById("adm-med-name").value.trim(),
        brand_name: document.getElementById("adm-med-brand").value.trim(),
        generic_name: document.getElementById("adm-med-generic").value.trim(),
        category: document.getElementById("adm-med-cat").value.trim(),
        description: document.getElementById("adm-med-desc").value.trim()
      };
      try {
        if (id) {
          await window.MedFind.apiFetch(`/api/admin/medicines/${id}`, {
            method: "PUT",
            body: JSON.stringify(payload)
          });
        } else {
          await window.MedFind.apiFetch("/api/admin/medicines", {
            method: "POST",
            body: JSON.stringify(payload)
          });
        }
        window.MedFind.closeModal("adm-med-modal");
        window.MedFind.showToast("Medicine catalog saved.", "success");
        refreshAll();
      } catch (err) {
        window.MedFind.showToast(err.message, "error");
      }
    });

    document.getElementById("adm-pharm-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("adm-pharm-id").value;
      try {
        const res = await window.MedFind.apiFetch(`/api/admin/pharmacies/${id}`, {
          method: "PUT",
          body: JSON.stringify({
            pharmacy_name: document.getElementById("adm-p-name").value.trim(),
            phone: document.getElementById("adm-p-phone").value.trim(),
            registration_number: document.getElementById("adm-p-reg").value.trim(),
            address: document.getElementById("adm-p-address").value.trim(),
            city: document.getElementById("adm-p-city").value.trim(),
            pincode: document.getElementById("adm-p-pin").value.trim(),
            is_verified: document.getElementById("adm-p-verified").checked
          })
        });
        window.MedFind.closeModal("adm-pharm-modal");
        window.MedFind.showToast(res.message, "success");
        refreshAll();
      } catch (err) {
        window.MedFind.showToast(err.message, "error");
      }
    });

    function refreshAll() {
      loadAnalytics();
      loadPharmacies();
      loadUsers();
      loadMedicines();
      loadAllInventory();
    }

    refreshAll();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initDashTabs();
    initCustomerDashboard();
    initPharmacyDashboard();
    initAdminDashboard();
  });
})();
