/**
 * MedFind Maps Integration Module:
 * - Uses Google Maps JavaScript API + DirectionsService when GOOGLE_MAPS_API_KEY is configured.
 * - Automatically runs a clearly labelled interactive HTML5 Canvas Development Map Fallback
 *   when Google Maps API credentials are unavailable (e.g., local / offline evaluation).
 */
(function () {
  "use strict";

  let googleScriptPromise = null;
  let placesAttached = false;

  function attachGooglePlacesToInputs(maps) {
    if (placesAttached || !maps.places || !maps.places.Autocomplete) return;
    placesAttached = true;

    const modalInput = document.getElementById("modal-manual-location");
    const nearbyInput = document.getElementById("nearby-location-input");

    [modalInput, nearbyInput].forEach((inputEl) => {
      if (!inputEl) return;
      const ac = new maps.places.Autocomplete(inputEl, {
        fields: ["formatted_address", "geometry", "name"]
      });
      ac.addListener("place_changed", () => {
        const place = ac.getPlace();
        if (!place || !place.geometry || !place.geometry.location) return;
        const loc = {
          lat: Number(place.geometry.location.lat().toFixed(6)),
          lng: Number(place.geometry.location.lng().toFixed(6)),
          label: place.name || place.formatted_address || inputEl.value,
          manualQuery: place.formatted_address || inputEl.value
        };
        if (window.MedFind && window.MedFind.saveLocation) {
          window.MedFind.saveLocation(loc);
        }
      });
    });
  }

  function loadGoogleMapsApi(apiKey) {
    if (window.google && window.google.maps) {
      attachGooglePlacesToInputs(window.google.maps);
      return Promise.resolve(window.google.maps);
    }
    if (googleScriptPromise) return googleScriptPromise;
    googleScriptPromise = new Promise((resolve, reject) => {
      const cbName = "__medfindGoogleMapsReady";
      window.gm_authFailure = () => {
        reject(new Error("Google Maps API key authentication failed."));
      };
      window[cbName] = () => {
        attachGooglePlacesToInputs(window.google.maps);
        resolve(window.google.maps);
      };
      const script = document.createElement("script");
      script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(
        apiKey
      )}&libraries=places&callback=${cbName}`;
      script.async = true;
      script.defer = true;
      script.onerror = () => reject(new Error("Google Maps API failed to load."));
      document.head.appendChild(script);
    });
    return googleScriptPromise;
  }

  function haversineKm(lat1, lng1, lat2, lng2) {
    const R = 6371;
    const toRad = (d) => (d * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLng = toRad(lng2 - lng1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function createFallbackCanvasMap(opts) {
    const container = document.getElementById(opts.containerId);
    const banner = opts.bannerId ? document.getElementById(opts.bannerId) : null;
    const drawer = opts.drawerId ? document.getElementById(opts.drawerId) : null;

    if (banner) {
      banner.style.display = "block";
      banner.innerHTML =
        "<strong>Development Map Fallback Active:</strong> Interactive local coordinate map (no external Google Maps API key set in <code>.env</code>).";
    }

    container.innerHTML = `
      <canvas style="width:100%; height:100%; display:block; cursor:grab;"></canvas>
      <div class="map-controls">
        <button type="button" class="map-ctrl-btn" data-zoom="in" title="Zoom In">+</button>
        <button type="button" class="map-ctrl-btn" data-zoom="out" title="Zoom Out">&minus;</button>
      </div>
    `;

    const canvas = container.querySelector("canvas");
    const ctx = canvas.getContext("2d");

    let pharmacies = [];
    let userCenter = null;
    let selectedPharmacy = null;
    let routeTarget = null;
    let zoom = 1;
    let panX = 0;
    let panY = 0;
    let markerHitboxes = [];
    let dragging = false;
    let dragStart = { x: 0, y: 0 };

    function resizeCanvas() {
      const rect = container.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.max(300, Math.floor(rect.width * dpr));
      canvas.height = Math.max(300, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    }

    function getBounds() {
      const points = pharmacies
        .filter((p) => p.latitude !== null && p.longitude !== null)
        .map((p) => ({ lat: Number(p.latitude), lng: Number(p.longitude) }));
      if (userCenter && userCenter.lat !== null && userCenter.lng !== null) {
        points.push({ lat: Number(userCenter.lat), lng: Number(userCenter.lng) });
      }
      if (!points.length) {
        return { minLat: 12.9, maxLat: 13.02, minLng: 77.54, maxLng: 77.76 };
      }
      let minLat = Math.min(...points.map((pt) => pt.lat));
      let maxLat = Math.max(...points.map((pt) => pt.lat));
      let minLng = Math.min(...points.map((pt) => pt.lng));
      let maxLng = Math.max(...points.map((pt) => pt.lng));
      const padLat = Math.max(0.02, (maxLat - minLat) * 0.25);
      const padLng = Math.max(0.02, (maxLng - minLng) * 0.25);
      return {
        minLat: minLat - padLat,
        maxLat: maxLat + padLat,
        minLng: minLng - padLng,
        maxLng: maxLng + padLng
      };
    }

    function project(lat, lng, width, height, bounds) {
      const nx = (lng - bounds.minLng) / Math.max(0.0001, bounds.maxLng - bounds.minLng);
      const ny = 1 - (lat - bounds.minLat) / Math.max(0.0001, bounds.maxLat - bounds.minLat);
      const cx = width / 2;
      const cy = height / 2;
      return {
        x: cx + (nx * width - cx) * zoom + panX,
        y: cy + (ny * height - cy) * zoom + panY
      };
    }

    function draw() {
      const width = container.clientWidth || 420;
      const height = container.clientHeight || 430;
      const bounds = getBounds();

      // Background map surface
      ctx.fillStyle = "#eef6fc";
      ctx.fillRect(0, 0, width, height);

      // Subtle arterial street grid
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 2;
      const step = 46 * Math.max(0.7, Math.min(1.6, zoom));
      for (let x = (panX % step); x < width; x += step) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
        ctx.stroke();
      }
      for (let y = (panY % step); y < height; y += step) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
      }

      // Secondary neighborhood roads
      ctx.strokeStyle = "rgba(148, 163, 184, 0.2)";
      ctx.lineWidth = 1;
      for (let x = (panX % (step * 2)); x < width; x += step * 2) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x + 28, height);
        ctx.stroke();
      }

      // Draw route line if directions requested
      if (
        routeTarget &&
        routeTarget.latitude !== null &&
        routeTarget.longitude !== null &&
        userCenter &&
        userCenter.lat !== null &&
        userCenter.lng !== null
      ) {
        const startPt = project(userCenter.lat, userCenter.lng, width, height, bounds);
        const endPt = project(routeTarget.latitude, routeTarget.longitude, width, height, bounds);
        ctx.save();
        ctx.strokeStyle = "#0284c7";
        ctx.lineWidth = 3.5;
        ctx.setLineDash([8, 6]);
        ctx.beginPath();
        ctx.moveTo(startPt.x, startPt.y);
        ctx.lineTo(endPt.x, endPt.y);
        ctx.stroke();
        ctx.restore();
      }

      // Draw user location marker
      if (userCenter && userCenter.lat !== null && userCenter.lng !== null) {
        const up = project(userCenter.lat, userCenter.lng, width, height, bounds);
        ctx.fillStyle = "rgba(2, 132, 199, 0.18)";
        ctx.beginPath();
        ctx.arc(up.x, up.y, 18, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = "#0284c7";
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(up.x, up.y, 7.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = "#0369a1";
        ctx.font = "600 11px system-ui, sans-serif";
        ctx.fillText(userCenter.label || "You", up.x + 11, up.y + 4);
      }

      // Draw pharmacy markers
      markerHitboxes = [];
      pharmacies.forEach((p) => {
        if (p.latitude === null || p.longitude === null) return;
        const pt = project(Number(p.latitude), Number(p.longitude), width, height, bounds);
        const isSelected = selectedPharmacy && selectedPharmacy.id === p.id;
        const radius = isSelected ? 13 : 10;

        // Pin drop shadow
        ctx.fillStyle = "rgba(15, 23, 42, 0.18)";
        ctx.beginPath();
        ctx.arc(pt.x, pt.y + 2, radius, 0, Math.PI * 2);
        ctx.fill();

        // Pin circle
        ctx.fillStyle = isSelected ? "#0284c7" : "#059669";
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, radius, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        // White medical cross inside pin
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(pt.x - 1.8, pt.y - 5, 3.6, 10);
        ctx.fillRect(pt.x - 5, pt.y - 1.8, 10, 3.6);

        // Pharmacy name pill
        const shortName = p.pharmacy_name.replace(" (Demo)", "");
        ctx.font = isSelected ? "700 11.5px system-ui, sans-serif" : "600 10.5px system-ui, sans-serif";
        const textW = ctx.measureText(shortName).width;
        const pillX = pt.x - textW / 2 - 6;
        const pillY = pt.y - radius - 24;
        ctx.fillStyle = isSelected ? "#0f172a" : "rgba(255,255,255,0.92)";
        ctx.strokeStyle = isSelected ? "#0f172a" : "#cbd5e1";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(pillX, pillY, textW + 12, 18, 6);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = isSelected ? "#ffffff" : "#0f172a";
        ctx.fillText(shortName, pillX + 6, pillY + 12.5);

        markerHitboxes.push({ pharmacy: p, x: pt.x, y: pt.y, r: radius + 6 });
      });
    }

    function updateDrawer(p, withRoute) {
      if (!drawer || !p) return;
      let routeHtml = "";
      if (withRoute && userCenter && userCenter.lat !== null && p.latitude !== null) {
        const km = haversineKm(userCenter.lat, userCenter.lng, Number(p.latitude), Number(p.longitude));
        const mins = Math.max(3, Math.round((km / 22) * 60));
        routeHtml = `<div class="alert alert-info" style="margin:0.6rem 0; padding:0.55rem 0.75rem; font-size:0.82rem;">
          Estimated Route: <strong>${km.toFixed(2)} km</strong> (~${mins} mins drive). Use Google Maps below for turn-by-turn GPS navigation.
        </div>`;
      }
      drawer.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem;">
          <div>
            <strong style="font-size:0.96rem;">${window.MedFind.escapeHtml(p.pharmacy_name)}</strong>
            <div style="font-size:0.82rem; color:var(--text-secondary); margin-top:0.2rem;">
              ${window.MedFind.escapeHtml(p.address)}, ${window.MedFind.escapeHtml(p.city)} - ${window.MedFind.escapeHtml(p.pincode)}
            </div>
            <div style="font-size:0.82rem; color:var(--text-secondary); margin-top:0.15rem;">
              Phone: <strong>${window.MedFind.escapeHtml(p.phone)}</strong>
              ${p.distance_km !== null && p.distance_km !== undefined ? ` &bull; ${p.distance_km} km away` : ""}
            </div>
          </div>
        </div>
        ${routeHtml}
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap; margin-top:0.65rem;">
          <a href="${window.MedFind.escapeHtml(p.google_maps_url)}" target="_blank" rel="noopener" class="btn btn-primary btn-sm">Open Google Maps Directions</a>
          <a href="tel:${window.MedFind.escapeHtml(p.phone)}" class="btn btn-soft-green btn-sm">Call Pharmacy</a>
          <a href="/pharmacy/${p.id}" class="btn btn-outline btn-sm">Store Profile</a>
        </div>
      `;
    }

    canvas.addEventListener("mousedown", (e) => {
      dragging = true;
      dragStart = { x: e.clientX - panX, y: e.clientY - panY };
      canvas.style.cursor = "grabbing";
    });

    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      panX = e.clientX - dragStart.x;
      panY = e.clientY - dragStart.y;
      draw();
    });

    window.addEventListener("mouseup", () => {
      if (dragging) {
        dragging = false;
        canvas.style.cursor = "grab";
      }
    });

    canvas.addEventListener("click", (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      for (let i = markerHitboxes.length - 1; i >= 0; i--) {
        const m = markerHitboxes[i];
        const dist = Math.hypot(x - m.x, y - m.y);
        if (dist <= m.r) {
          selectedPharmacy = m.pharmacy;
          updateDrawer(selectedPharmacy, false);
          draw();
          if (opts.onSelectPharmacy) opts.onSelectPharmacy(selectedPharmacy);
          break;
        }
      }
    });

    container.querySelectorAll("[data-zoom]").forEach((btn) => {
      btn.addEventListener("click", () => {
        zoom = btn.dataset.zoom === "in" ? Math.min(3.5, zoom * 1.25) : Math.max(0.6, zoom * 0.8);
        draw();
      });
    });

    window.addEventListener("resize", resizeCanvas);
    setTimeout(resizeCanvas, 30);

    return {
      setData(newPharmacies, newCenter) {
        pharmacies = newPharmacies || [];
        userCenter = newCenter || null;
        if (!userCenter && pharmacies.length) {
          const valid = pharmacies.find((p) => p.latitude !== null && p.longitude !== null);
          if (valid) {
            userCenter = { lat: Number(valid.latitude), lng: Number(valid.longitude), label: "Search Area" };
          }
        }
        draw();
      },
      focusPharmacy(pharmacy, drawRoute = false) {
        selectedPharmacy = pharmacy;
        routeTarget = drawRoute ? pharmacy : null;
        updateDrawer(pharmacy, drawRoute);
        draw();
      },
      resetView() {
        zoom = 1;
        panX = 0;
        panY = 0;
        routeTarget = null;
        draw();
      }
    };
  }

  function createGoogleMapWrapper(opts, apiKey) {
    const fallback = createFallbackCanvasMap(opts);
    const container = document.getElementById(opts.containerId);
    const banner = opts.bannerId ? document.getElementById(opts.bannerId) : null;
    const drawer = opts.drawerId ? document.getElementById(opts.drawerId) : null;

    let gMap = null;
    let gMarkers = [];
    let gInfoWindow = null;
    let gDirectionsService = null;
    let gDirectionsRenderer = null;
    let latestPharmacies = [];
    let latestCenter = null;

    loadGoogleMapsApi(apiKey)
      .then((maps) => {
        if (banner) banner.style.display = "none";
        container.innerHTML = "";
        const initialCenter = latestCenter
          ? { lat: Number(latestCenter.lat), lng: Number(latestCenter.lng) }
          : { lat: 12.9716, lng: 77.5946 };

        gMap = new maps.Map(container, {
          center: initialCenter,
          zoom: 12,
          mapTypeControl: false,
          streetViewControl: false
        });
        gInfoWindow = new maps.InfoWindow();
        gDirectionsService = new maps.DirectionsService();
        gDirectionsRenderer = new maps.DirectionsRenderer({ map: gMap });
        renderGoogleMarkers();
      })
      .catch(() => {
        // Fallback canvas already active
      });

    function renderGoogleMarkers() {
      if (!gMap || !window.google?.maps) return;
      const maps = window.google.maps;
      gMarkers.forEach((m) => m.setMap(null));
      gMarkers = [];
      const bounds = new maps.LatLngBounds();

      if (latestCenter && latestCenter.lat !== null && latestCenter.lng !== null) {
        const uPos = { lat: Number(latestCenter.lat), lng: Number(latestCenter.lng) };
        const userMarker = new maps.Marker({
          position: uPos,
          map: gMap,
          title: latestCenter.label || "Your Location",
          icon: {
            path: maps.SymbolPath.CIRCLE,
            scale: 8,
            fillColor: "#0284c7",
            fillOpacity: 1,
            strokeColor: "#ffffff",
            strokeWeight: 2
          }
        });
        gMarkers.push(userMarker);
        bounds.extend(uPos);
      }

      latestPharmacies.forEach((p) => {
        if (p.latitude === null || p.longitude === null) return;
        const pos = { lat: Number(p.latitude), lng: Number(p.longitude) };
        const marker = new maps.Marker({
          position: pos,
          map: gMap,
          title: p.pharmacy_name
        });
        marker.addListener("click", () => {
          gInfoWindow.setContent(
            `<div><strong>${window.MedFind.escapeHtml(p.pharmacy_name)}</strong><br>${window.MedFind.escapeHtml(p.address)}<br>Phone: ${window.MedFind.escapeHtml(p.phone)}</div>`
          );
          gInfoWindow.open(gMap, marker);
          if (opts.onSelectPharmacy) opts.onSelectPharmacy(p);
        });
        gMarkers.push(marker);
        bounds.extend(pos);
      });

      if (!bounds.isEmpty()) {
        gMap.fitBounds(bounds);
      }
    }

    function updateGoogleDrawer(pharmacy, routeInfoHtml = "") {
      if (!drawer || !pharmacy) return;
      drawer.innerHTML = `
        <strong>${window.MedFind.escapeHtml(pharmacy.pharmacy_name)}</strong>
        <div style="font-size:0.84rem; color:var(--text-secondary);">
          ${window.MedFind.escapeHtml(pharmacy.address)}, ${window.MedFind.escapeHtml(pharmacy.city)} - ${window.MedFind.escapeHtml(pharmacy.pincode)}
        </div>
        <div style="font-size:0.82rem; color:var(--text-secondary); margin-top:0.2rem;">
          Phone: <strong>${window.MedFind.escapeHtml(pharmacy.phone)}</strong>
          ${pharmacy.distance_km !== null && pharmacy.distance_km !== undefined ? ` &bull; ${pharmacy.distance_km} km away` : ""}
        </div>
        ${routeInfoHtml}
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap; margin-top:0.55rem;">
          <a href="${window.MedFind.escapeHtml(pharmacy.google_maps_url)}" target="_blank" rel="noopener" class="btn btn-primary btn-sm">Google Maps Directions</a>
          <a href="tel:${window.MedFind.escapeHtml(pharmacy.phone)}" class="btn btn-soft-green btn-sm">Call Pharmacy</a>
          <a href="/pharmacy/${pharmacy.id}" class="btn btn-outline btn-sm">Store Profile</a>
        </div>
      `;
    }

    return {
      setData(newPharmacies, newCenter) {
        latestPharmacies = newPharmacies || [];
        latestCenter = newCenter || null;
        if (!gMap) {
          fallback.setData(newPharmacies, newCenter);
        } else {
          renderGoogleMarkers();
        }
      },
      focusPharmacy(pharmacy, drawRoute = false) {
        if (!gMap) {
          fallback.focusPharmacy(pharmacy, drawRoute);
          return;
        }
        updateGoogleDrawer(pharmacy);
        if (pharmacy.latitude !== null && pharmacy.longitude !== null) {
          const dest = { lat: Number(pharmacy.latitude), lng: Number(pharmacy.longitude) };
          gMap.panTo(dest);
          gMap.setZoom(14);
          if (drawRoute && latestCenter && latestCenter.lat !== null && gDirectionsService) {
            gDirectionsService.route(
              {
                origin: { lat: Number(latestCenter.lat), lng: Number(latestCenter.lng) },
                destination: dest,
                travelMode: window.google.maps.TravelMode.DRIVING
              },
              (result, status) => {
                if (status === "OK") {
                  gDirectionsRenderer.setDirections(result);
                  const leg = result.routes?.[0]?.legs?.[0];
                  if (leg) {
                    updateGoogleDrawer(
                      pharmacy,
                      `<div class="alert alert-info" style="margin:0.55rem 0; padding:0.5rem 0.75rem; font-size:0.82rem;">
                        Driving Route: <strong>${window.MedFind.escapeHtml(leg.distance.text)}</strong> (${window.MedFind.escapeHtml(leg.duration.text)})
                      </div>`
                    );
                  }
                }
              }
            );
          }
        }
      },
      resetView() {
        if (!gMap) {
          fallback.resetView();
        } else {
          if (gDirectionsRenderer) gDirectionsRenderer.set("directions", null);
          renderGoogleMarkers();
        }
      }
    };
  }

  function createMap(opts) {
    const cfg = window.MEDFIND_CONFIG || {};
    if (cfg.googleMapsEnabled && cfg.googleMapsApiKey) {
      return createGoogleMapWrapper(opts, cfg.googleMapsApiKey);
    }
    return createFallbackCanvasMap(opts);
  }

  window.MedFindMaps = { createMap };
})();
