/* SesameAI — Strict DB-Backed Reactive Frontend (Zero Hardcoded User Data, Zero ML) */

const WORKFLOW_STEPS = [
  { title: "Step 1: GPS & Farmland Polygon", desc: "Farmer clicks Get Location or draws field boundaries on an interactive satellite map to compute exact hectares and acres." },
  { title: "Step 2: Soil Profile Intelligence", desc: "Retrieves pH, organic carbon, texture fractions, and drainage with clear lab vs estimated provenance." },
  { title: "Step 3: Live Weather & Historical Climate", desc: "Combines 14-day weather forecast with multi-year seasonal rainfall normals and root-zone moisture." },
  { title: "Step 4: Sesame Suitability & Yield Analysis", desc: "Evaluates suitability class, expected yield (kg/ha & kg/acre), and weather risk indicators." },
  { title: "Step 5: Actionable Farmer Insights", desc: "Presents plain-language recommendations, total production in quintals/tonnes, and downloadable reports." }
];

const state = {
  modalTarget: "farmer",
  token: sessionStorage.getItem("sesame_token") || null,
  authUser: null,
  fertApplied: "Yes",
  wizardCoords: { lat: 22.05, lon: 70.80 },
  farmerFarms: [],
  farmerPredictions: [],
  adminData: { users: [], farms: [], predictions: [], audits: [], kpis: {} },
  leafletMap: null,
  leafletMarker: null,
  charts: {}
};

function showToast(msg) {
  const box = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

async function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const resp = await fetch(url, { ...options, headers });
  if (resp.status === 401 && state.token) {
    state.token = null;
    state.authUser = null;
    sessionStorage.removeItem("sesame_token");
    showToast("Session expired. Please sign in again.");
    openAuthPage(state.modalTarget, "login");
    throw new Error("Unauthorized");
  }
  return resp;
}

function switchView(viewName) {
  if (viewName === "farmer" && (!state.token || !state.authUser || state.authUser.role !== "farmer")) {
    showToast("Please sign in with a Farmer account to access the User Panel.");
    openAuthPage("farmer", "login");
    return;
  }
  if (viewName === "admin" && (!state.token || !state.authUser || state.authUser.role !== "admin")) {
    showToast("Administrator sign in required.");
    openAuthPage("admin", "login");
    return;
  }
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  const target = document.getElementById(`view-${viewName}`);
  if (target) target.classList.add("active");
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (viewName === "farmer") loadFarmerDashboard();
  if (viewName === "admin") loadAdminDashboard();
}

function requireAuthOrEnter(role, mode = "login") {
  if (state.token && state.authUser && state.authUser.role === role) {
    switchView(role);
    return;
  }
  openAuthPage(role, mode);
}

function logoutUser(role = "farmer") {
  state.token = null;
  state.authUser = null;
  state.farmerFarms = [];
  state.farmerPredictions = [];
  sessionStorage.removeItem("sesame_token");
  const lp = document.getElementById("login-pass");
  if (lp) lp.value = "";
  showToast("Logged out securely.");
  openAuthPage(role, "login");
}

function clearAuthError() {
  const errBox = document.getElementById("auth-error-box");
  if (errBox) {
    errBox.textContent = "";
    errBox.classList.remove("show");
  }
}

function showAuthError(msg) {
  const errBox = document.getElementById("auth-error-box");
  if (errBox) {
    errBox.textContent = msg;
    errBox.classList.add("show");
  }
}

function openAuthPage(role = "farmer", mode = "login") {
  clearAuthError();
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById("view-auth").classList.add("active");
  setAuthRole(role);
  setAuthMode(role === "admin" ? "login" : mode);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function setAuthRole(role) {
  clearAuthError();
  state.modalTarget = role;
  document.getElementById("role-btn-farmer").classList.toggle("active", role === "farmer");
  document.getElementById("role-btn-admin").classList.toggle("active", role === "admin");
  const tabs = document.getElementById("auth-mode-tabs");
  const uLabel = document.getElementById("login-user-label");
  const uInput = document.getElementById("login-user");
  const pInput = document.getElementById("login-pass");
  if (pInput) pInput.value = "";
  if (role === "admin") {
    tabs.style.display = "none";
    setAuthMode("login");
    document.getElementById("auth-heading").textContent = "Administrator Sign In";
    if (uLabel) uLabel.textContent = "Administrator Username";
    if (uInput) uInput.placeholder = "Enter admin username";
  } else {
    tabs.style.display = "flex";
    document.getElementById("auth-heading").textContent = "Welcome Back";
    if (uLabel) uLabel.textContent = "Farmer Username";
    if (uInput) uInput.placeholder = "Enter your farmer username";
  }
}

function setAuthMode(mode) {
  clearAuthError();
  const isLogin = mode === "login";
  document.getElementById("tab-btn-login").classList.toggle("active", isLogin);
  document.getElementById("tab-btn-signup").classList.toggle("active", !isLogin);
  document.getElementById("form-login").style.display = isLogin ? "block" : "none";
  document.getElementById("form-signup").style.display = isLogin ? "none" : "block";
  document.getElementById("auth-heading").textContent = isLogin
    ? (state.modalTarget === "admin" ? "Administrator Sign In" : "Welcome Back")
    : "Create Farmer Account";
}

function togglePassword(id) {
  const inp = document.getElementById(id);
  if (inp) inp.type = inp.type === "password" ? "text" : "password";
}

function updatePasswordStrength(pw) {
  const bar = document.getElementById("pw-strength-bar");
  const lbl = document.getElementById("pw-strength-label");
  if (!bar || !lbl) return;
  let score = 0;
  if (pw.length >= 6) score++;
  if (/[A-Z]/.test(pw) || /[0-9]/.test(pw)) score++;
  if (pw.length >= 10 && /[^A-Za-z0-9]/.test(pw)) score++;
  const levels = [
    { w: "15%", c: "#ef4444", t: "Too short (min 6 chars)" },
    { w: "45%", c: "#f59e0b", t: "Fair password" },
    { w: "75%", c: "#22c55e", t: "Good password" },
    { w: "100%", c: "#14532d", t: "Strong password" }
  ];
  const l = pw.length === 0 ? { w: "0%", c: "#e2e8f0", t: "Password strength" } : levels[score];
  bar.style.width = l.w;
  bar.style.background = l.c;
  lbl.textContent = l.t;
}

function _shakeAuthCard(msg) {
  const card = document.getElementById("auth-card-box");
  card.classList.remove("shake");
  void card.offsetWidth;
  card.classList.add("shake");
  showAuthError(msg);
  showToast(msg);
}

async function handleLoginSubmit(e) {
  e.preventDefault();
  const uname = document.getElementById("login-user").value.trim();
  const pass = document.getElementById("login-pass").value;
  if (uname.length < 2 || pass.length < 3) {
    _shakeAuthCard("Please enter valid credentials.");
    return;
  }
  const btn = document.getElementById("login-submit-btn");
  btn.textContent = "Authenticating...";
  btn.disabled = true;
  try {
    const resp = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: state.modalTarget, username: uname, password: pass })
    });
    const data = await resp.json();
    if (!resp.ok) {
      _shakeAuthCard(data.detail || "Invalid username or password.");
      return;
    }
    state.token = data.token;
    state.authUser = data.user;
    sessionStorage.setItem("sesame_token", data.token);
    switchView(data.user.role);
    showToast(`Welcome, ${data.user.full_name}!`);
  } catch (err) {
    _shakeAuthCard("Login request failed.");
  } finally {
    btn.textContent = "Sign In to Portal →";
    btn.disabled = false;
  }
}

async function handleSignupSubmit(e) {
  e.preventDefault();
  const name = document.getElementById("reg-name").value.trim();
  const uname = document.getElementById("reg-user").value.trim();
  const phone = document.getElementById("reg-phone")?.value.trim() || "";
  const dist = document.getElementById("reg-dist").value.trim();
  const pass = document.getElementById("reg-pass").value;
  if (pass.length < 6) {
    _shakeAuthCard("Password must be at least 6 characters.");
    return;
  }
  const btn = document.getElementById("signup-submit-btn");
  btn.textContent = "Creating Account...";
  btn.disabled = true;
  try {
    const resp = await fetch("/api/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_name: name, username: uname, phone, district: dist, password: pass })
    });
    const data = await resp.json();
    if (!resp.ok) {
      _shakeAuthCard(data.detail || "Could not create account.");
      return;
    }
    state.token = data.token;
    state.authUser = data.user;
    sessionStorage.setItem("sesame_token", data.token);
    switchView("farmer");
    showToast(`Account created! Welcome, ${data.user.full_name}!`);
  } catch (err) {
    _shakeAuthCard("Signup request failed.");
  } finally {
    btn.textContent = "Create Account & Enter →";
    btn.disabled = false;
  }
}

function selectWorkflowStep(idx, el) {
  document.querySelectorAll(".step-node").forEach((n) => n.classList.remove("active"));
  el.classList.add("active");
  const info = WORKFLOW_STEPS[idx];
  document.getElementById("wf-title").textContent = info.title;
  document.getElementById("wf-desc").textContent = info.desc;
}

function switchFarmerTab(tabId, btn) {
  document.querySelectorAll(".ftab").forEach((t) => (t.style.display = "none"));
  document.getElementById(`ftab-${tabId}`).style.display = "block";
  document.querySelectorAll("#view-farmer .side-btn").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  if (tabId === "map") setTimeout(initLeafletMap, 120);
}

function switchAdminTab(tabId, btn) {
  document.querySelectorAll(".atab").forEach((t) => (t.style.display = "none"));
  document.getElementById(`atab-${tabId}`).style.display = "block";
  document.querySelectorAll("#view-admin .side-btn").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
}

// ---------------- FARMER DASHBOARD (STRICTLY USER-SCOPED FROM DB) ----------------

async function loadFarmerDashboard() {
  try {
    const resp = await apiFetch("/api/farmer/dashboard");
    const data = await resp.json();
    if (!resp.ok) return;

    state.authUser = data.user;
    state.farmerFarms = data.farms || [];
    state.farmerPredictions = data.predictions || [];

    document.getElementById("farmer-greeting").textContent = `Welcome, ${data.user.full_name}! 🌱`;
    document.getElementById("f-kpi-farms").textContent = state.farmerFarms.length;

    if (state.farmerPredictions.length > 0) {
      const latest = state.farmerPredictions[0];
      document.getElementById("farmer-sub").textContent =
        `Latest Plot: ${latest.farm_name} (${latest.district || "—"}) · ${Number(latest.area_ha || 0).toFixed(2)} ha · Account @${data.user.username}`;
      document.getElementById("f-kpi-suit").textContent = latest.suitability_class;
      document.getElementById("f-kpi-suit-sub").textContent = "Saved in Your Account";
      document.getElementById("f-kpi-yield").textContent = `${Math.round(latest.predicted_yield_kg_ha)} kg/ha`;
      document.getElementById("f-kpi-yield-sub").textContent = `${Math.round(latest.predicted_yield_kg_ha / 2.471)} kg/acre`;
      document.getElementById("f-kpi-prod").textContent = `${Math.round(latest.predicted_production_kg).toLocaleString()} kg`;
      document.getElementById("f-kpi-prod-sub").textContent = `${(latest.predicted_production_kg / 100).toFixed(2)} Quintals`;
      document.getElementById("f-kpi-risk-sub").textContent = `Weather Risk: ${latest.weather_risk_level}`;
    } else {
      document.getElementById("farmer-sub").textContent =
        `Signed in as @${data.user.username} · You have no saved farms yet. Click '+ New Farm Analysis' to start.`;
      document.getElementById("f-kpi-suit").textContent = "No Data Yet";
      document.getElementById("f-kpi-suit-sub").textContent = "Add your farm first";
      document.getElementById("f-kpi-yield").textContent = "—";
      document.getElementById("f-kpi-yield-sub").textContent = "Personal account empty";
      document.getElementById("f-kpi-prod").textContent = "—";
      document.getElementById("f-kpi-prod-sub").textContent = "0.00 Quintals";
      document.getElementById("f-kpi-risk-sub").textContent = `Account @${data.user.username}`;
    }

    renderFarmerFarms();
    if (state.farmerFarms.length > 0) {
      const f0 = state.farmerFarms[0];
      state.wizardCoords = { lat: f0.latitude || 22.05, lon: f0.longitude || 70.80 };
    }
    initFarmerCharts();
    fetchLiveEnvironment(state.wizardCoords.lat, state.wizardCoords.lon);
  } catch (err) {
    console.error(err);
  }
}

async function fetchLiveEnvironment(lat = state.wizardCoords.lat, lon = state.wizardCoords.lon) {
  try {
    const resp = await apiFetch(`/api/external/environment?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&season=Kharif`);
    if (!resp.ok) return;
    const data = await resp.json();

    // Update SoilGrids & NASA POWER cards
    const s = data.soil?.ok ? data.soil.properties : {};
    const w = data.weather?.ok ? data.weather.current : {};
    const m = data.weather?.ok ? data.weather.modelled_moisture : {};
    const c = data.climate?.ok ? data.climate.summary : {};
    const g = data.geocoding?.ok ? data.geocoding : null;

    document.getElementById("live-soil-ph").textContent = s.soil_ph != null ? Number(s.soil_ph).toFixed(2) : "Unavailable";
    document.getElementById("live-soil-oc").textContent = s.soil_organic_carbon_pct != null ? `${Number(s.soil_organic_carbon_pct).toFixed(2)}%` : "Unavailable";
    document.getElementById("live-temp").textContent = w.current_temperature_c != null ? `${Number(w.current_temperature_c).toFixed(1)} °C` : "Unavailable";
    document.getElementById("live-rain-norm").textContent = c.historical_season_rainfall_normal_mm != null ? `${Math.round(c.historical_season_rainfall_normal_mm)} mm` : "Unavailable";

    if (g) {
      const locStr = [g.taluka, g.district, g.state].filter(Boolean).join(", ");
      document.getElementById("f-env-loc-badge").textContent = locStr ? `📍 ${locStr}` : `📍 ${lat.toFixed(3)}, ${lon.toFixed(3)}`;
      const fState = document.getElementById("f-state");
      const fDist = document.getElementById("f-district");
      if (fState && g.state) fState.value = g.state;
      if (fDist && g.district) fDist.value = [g.district, g.taluka].filter(Boolean).join(" / ");
    }

    // Update Moisture Depth Bars
    const depths = [
      ["0-10", m.soil_moisture_0_10cm_pct_vwc],
      ["10-30", m.soil_moisture_10_30cm_pct_vwc],
      ["30-60", m.soil_moisture_30_60cm_pct_vwc],
      ["60-100", m.soil_moisture_60_100cm_pct_vwc]
    ];
    depths.forEach(([id, val]) => {
      const lbl = document.getElementById(`m-${id}`);
      const bar = document.getElementById(`mb-${id}`);
      if (lbl && bar) {
        lbl.textContent = val != null ? `${val}% VWC` : "Unavailable";
        bar.style.width = val != null ? `${Math.min(100, Math.round(val * 2.5))}%` : "0%";
      }
    });
    document.getElementById("f-moisture-badge").textContent = data.weather?.ok ? "Open-Meteo Modelled" : "Unavailable";

    // Update Chart with real Open-Meteo 7-day forecast
    if (data.weather?.ok && Array.isArray(data.weather.daily_series)) {
      const fc = data.weather.daily_series.filter((d) => d.period === "Forecast").slice(0, 7);
      initFarmerCharts(fc);
    }
  } catch (err) {
    console.warn("Live API sync warning:", err);
  }
}

function renderFarmerFarms() {
  const tbody = document.querySelector("#farmer-farms-table tbody");
  if (!tbody) return;
  if (state.farmerFarms.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5"><div class="empty-state">No farms saved in your account yet. Click <b>+ Add New Farm</b> to create your first plot!</div></td></tr>`;
    return;
  }
  tbody.innerHTML = state.farmerFarms
    .map((f) => {
      const pred = state.farmerPredictions.find((p) => p.farm_id === f.id);
      const status = pred ? pred.suitability_class : "Saved Plot";
      return `<tr>
        <td><b>${f.farm_name}</b></td>
        <td>${f.district || "—"}, ${f.state || "—"}</td>
        <td>${Number(f.area_ha || 0).toFixed(2)} ha</td>
        <td><span class="badge badge-green">${status}</span></td>
        <td><button class="btn btn-outline" style="padding:0.3rem 0.65rem;font-size:0.78rem;color:#dc2626;" onclick="deleteFarmerFarm(${f.id})">Delete</button></td>
      </tr>`;
    })
    .join("");
}

async function deleteFarmerFarm(farmId) {
  const resp = await apiFetch(`/api/farmer/farms/${farmId}`, { method: "DELETE" });
  if (resp.ok) {
    showToast("Farm deleted from your account.");
    loadFarmerDashboard();
  } else {
    showToast("Could not delete farm.");
  }
}

function goWizardStep(step) {
  for (let i = 1; i <= 4; i++) {
    const pill = document.getElementById(`wiz-pill-${i}`);
    const pane = document.getElementById(`wiz-pane-${i}`);
    if (pill) {
      pill.classList.toggle("active", i === step);
      pill.classList.toggle("done", i < step);
    }
    if (pane) pane.classList.toggle("active", i === step);
  }
  if (step === 4) renderWizardReview();
}

function syncAreaConversion() {
  const val = Math.max(0.05, parseFloat(document.getElementById("f-area").value) || 0);
  const unit = document.getElementById("f-area-unit").value;
  const ha = unit === "ha" ? val : val * 0.404686;
  const ac = unit === "ac" ? val : val * 2.47105;
  const sqm = Math.round(ha * 10000);
  document.getElementById("f-area-conv").textContent =
    unit === "ha" ? `= ${ac.toFixed(2)} Acres (${sqm.toLocaleString()} m²)` : `= ${ha.toFixed(2)} Hectares (${sqm.toLocaleString()} m²)`;
}

function captureWizardGPS() {
  const stEl = document.getElementById("wiz-gps-status");
  if (!navigator.geolocation) {
    stEl.textContent = "Browser GPS unsupported; enter State/District manually.";
    return;
  }
  stEl.textContent = "Requesting GPS permission...";
  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      state.wizardCoords = { lat: pos.coords.latitude, lon: pos.coords.longitude };
      stEl.textContent = `GPS Fix: ${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)} — Resolving address...`;
      await fetchLiveEnvironment(pos.coords.latitude, pos.coords.longitude);
      stEl.textContent = `GPS Fix: ${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)} (APIs Synced)`;
      showToast("GPS & Live APIs synced");
    },
    () => { stEl.textContent = "GPS permission denied — using manual State/District."; }
  );
}

function updateSeasonBadge() {
  const m = parseInt(document.getElementById("f-month").value, 10);
  const season = m === 0 ? "To be decided" : [6, 7, 8].includes(m) ? "Kharif" : [10, 11, 12, 1].includes(m) ? "Rabi" : "Summer";
  document.getElementById("f-season-badge").textContent = `Detected Season: ${season}`;
}

function toggleInputIdK(inputId, isIdK) {
  const el = document.getElementById(inputId);
  if (!el) return;
  el.disabled = isIdK;
  if (isIdK) el.value = "";
}

function setFertChoice(choice, btn) {
  state.fertApplied = choice;
  document.querySelectorAll("#wiz-pane-3 .choice-chip").forEach((c) => c.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("wiz-fert-details").style.display = choice === "Yes" ? "grid" : "none";
}

function renderWizardReview() {
  const name = document.getElementById("f-name").value || "My Sesame Plot";
  const areaVal = parseFloat(document.getElementById("f-area").value) || 2.0;
  const unit = document.getElementById("f-area-unit").value;
  const ha = unit === "ha" ? areaVal : areaVal * 0.404686;
  const dist = document.getElementById("f-district").value;
  const stateName = document.getElementById("f-state").value;
  const variety = document.getElementById("f-var").value;
  const irr = document.getElementById("f-irr").value;
  const prevCrop = document.getElementById("f-prev-crop").value;
  const seed = document.getElementById("f-seed-idk").checked ? "I don't know" : `${document.getElementById("f-seed-rate").value} kg/ha`;
  const fert = state.fertApplied === "Yes"
    ? `${document.getElementById("f-fert-name").value} (${document.getElementById("f-fert-idk").checked ? "Unknown qty" : document.getElementById("f-fert-qty").value + " kg/ha"})`
    : state.fertApplied;

  document.getElementById("wiz-review-box").innerHTML = `
    <div class="grid-2">
      <div><b>Plot:</b> ${name}<br/><b>Location:</b> ${dist}, ${stateName}<br/><b>Area:</b> ${ha.toFixed(2)} ha</div>
      <div><b>Variety:</b> ${variety}<br/><b>Irrigation:</b> ${irr}<br/><b>Previous Crop:</b> ${prevCrop}<br/><b>Seed Rate:</b> ${seed}<br/><b>Fertilizer:</b> ${fert}</div>
    </div>`;
}

async function runFrontendDemoPrediction() {
  const rawArea = Math.max(0.05, parseFloat(document.getElementById("f-area").value) || 2.0);
  const unit = document.getElementById("f-area-unit").value;
  const ha = unit === "ha" ? rawArea : rawArea * 0.404686;
  const ac = unit === "ac" ? rawArea : rawArea * 2.47105;
  const m = parseInt(document.getElementById("f-month").value, 10);
  const season = [6, 7, 8].includes(m) ? "Kharif" : [10, 11, 12, 1].includes(m) ? "Rabi" : "Summer";

  const payload = {
    farm_name: document.getElementById("f-name").value || "My Sesame Plot",
    state: document.getElementById("f-state").value || "Gujarat",
    district: document.getElementById("f-district").value || "",
    latitude: state.wizardCoords.lat,
    longitude: state.wizardCoords.lon,
    area_ha: ha,
    area_acres: ac,
    sesame_variety: document.getElementById("f-var").value,
    sowing_month: m,
    season,
    irrigation_type: document.getElementById("f-irr").value,
    irrigation_method: document.getElementById("f-irr-method").value,
    irrigation_events: parseInt(document.getElementById("f-irr-events").value || "0", 10),
    previous_crop: document.getElementById("f-prev-crop").value,
    seed_rate_kg_ha: document.getElementById("f-seed-idk").checked ? null : parseFloat(document.getElementById("f-seed-rate").value || "4.5"),
    fertilizer_status: state.fertApplied,
    fertilizer_name: document.getElementById("f-fert-name").value,
    fertilizer_qty_kg_ha: (state.fertApplied === "Yes" && !document.getElementById("f-fert-idk").checked)
      ? parseFloat(document.getElementById("f-fert-qty").value || "0") : null,
    soil_ph: parseFloat(document.getElementById("f-soil-ph")?.value) || null,
    soil_oc: parseFloat(document.getElementById("f-soil-oc")?.value) || null,
    soil_texture: document.getElementById("f-soil-tex")?.value || "Loam",
    moisture_obs: document.getElementById("f-moisture-obs").value
  };

  const resp = await apiFetch("/api/farmer/farms", { method: "POST", body: JSON.stringify(payload) });
  const data = await resp.json();
  if (!resp.ok) {
    showToast(data.detail || "Could not save farm.");
    return;
  }

  const s = data.summary;
  document.getElementById("f-pred-result").style.display = "block";
  document.getElementById("f-pred-text").innerHTML =
    `Saved to your personal database! Plot: <b>${s.farm_name}</b> (${s.area_ha} ha) · Demo Suitability: <span class="badge badge-green">${s.suitability}</span> · ` +
    `Demo Yield: <b>${s.yield_kg_ha} kg/ha</b> · Total Harvest: <b>${s.production_kg.toLocaleString()} kg (${s.production_quintals} qtl)</b>`;

  showToast(`Saved ${s.farm_name} to your personal account!`);
  await loadFarmerDashboard();
}

function downloadFarmerSummaryJSON() {
  const blob = new Blob([JSON.stringify({ user: state.authUser, farms: state.farmerFarms, predictions: state.farmerPredictions }, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `SesameAI_${state.authUser?.username || "farmer"}_Report.json`;
  a.click();
  showToast("Downloaded your personal report.");
}

function initLeafletMap() {
  const mapEl = document.getElementById("farmer-leaflet-map");
  if (!mapEl) return;
  if (state.leafletMap) { state.leafletMap.invalidateSize(); return; }
  state.leafletMap = L.map("farmer-leaflet-map").setView([state.wizardCoords.lat, state.wizardCoords.lon], 12);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap" }).addTo(state.leafletMap);
  state.leafletMarker = L.marker([state.wizardCoords.lat, state.wizardCoords.lon]).addTo(state.leafletMap);
  state.leafletMap.on("click", async (e) => {
    state.wizardCoords = { lat: e.latlng.lat, lon: e.latlng.lng };
    state.leafletMarker.setLatLng([e.latlng.lat, e.latlng.lng]);
    document.getElementById("map-coords-readout").textContent = `Selected: ${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)} — Syncing live APIs...`;
    await fetchLiveEnvironment(e.latlng.lat, e.latlng.lng);
    document.getElementById("map-coords-readout").textContent = `Selected: ${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)} (Live Weather/Soil/Climate synced)`;
    showToast("Map location & live APIs updated");
  });
}

async function searchPlaceOnMap() {
  const q = document.getElementById("map-search-q")?.value.trim();
  if (!q) return;
  const resp = await apiFetch(`/api/external/search?q=${encodeURIComponent(q)}`);
  const data = await resp.json();
  if (resp.ok && data.results?.length) {
    const hit = data.results[0];
    state.wizardCoords = { lat: hit.lat, lon: hit.lon };
    initLeafletMap();
    state.leafletMap.setView([hit.lat, hit.lon], 13);
    state.leafletMarker.setLatLng([hit.lat, hit.lon]);
    document.getElementById("map-coords-readout").textContent = `Found: ${hit.display_name}`;
    await fetchLiveEnvironment(hit.lat, hit.lon);
    showToast("Place found & live APIs synced");
  } else {
    showToast("No matching place found");
  }
}

function requestDemoGPS() {
  if (!navigator.geolocation) { showToast("Browser GPS not supported"); return; }
  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      state.wizardCoords = { lat: pos.coords.latitude, lon: pos.coords.longitude };
      initLeafletMap();
      state.leafletMap.setView([pos.coords.latitude, pos.coords.longitude], 14);
      state.leafletMarker.setLatLng([pos.coords.latitude, pos.coords.longitude]);
      document.getElementById("map-coords-readout").textContent = `GPS Fix: ${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)}`;
      await fetchLiveEnvironment(pos.coords.latitude, pos.coords.longitude);
      showToast("GPS & Live APIs captured");
    },
    () => showToast("Location permission denied — click map to select manually")
  );
}

// ---------------- ADMIN DASHBOARD (REAL SQLITE DB) ----------------

async function loadAdminDashboard() {
  try {
    const resp = await apiFetch("/api/admin/overview");
    if (!resp.ok) return;
    const data = await resp.json();
    state.adminData = data;

    document.getElementById("adm-kpi-users").textContent = data.kpis.total_farmers ?? 0;
    document.getElementById("adm-kpi-farms").textContent = data.kpis.total_farms ?? 0;
    document.getElementById("adm-kpi-preds").textContent = data.kpis.total_predictions ?? 0;
    document.getElementById("adm-kpi-audits").textContent = data.kpis.total_audits ?? 0;

    renderAdminUsers();
    renderAdminPreds();
    renderAdminAudits();
    initAdminCharts(data);
  } catch (err) {
    console.error(err);
  }
}

function renderAdminUsers() {
  const q = (document.getElementById("adm-user-search")?.value || "").toLowerCase();
  const statusF = document.getElementById("adm-user-status-filter")?.value || "all";
  const users = (state.adminData.users || []).filter((u) => {
    const matchQ = `${u.full_name} ${u.username} ${u.phone || ""}`.toLowerCase().includes(q);
    const active = Number(u.is_active) === 1;
    const matchS = statusF === "all" || (statusF === "active" && active) || (statusF === "inactive" && !active);
    return matchQ && matchS;
  });

  const tbody = document.querySelector("#adm-users-table tbody");
  if (!tbody) return;
  if (users.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7"><div class="empty-state">No matching users found in database.</div></td></tr>`;
    return;
  }
  tbody.innerHTML = users
    .map((u) => {
      const initials = (u.full_name || "U").split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase();
      const active = Number(u.is_active) === 1;
      const isSelf = state.authUser && u.id === state.authUser.id;
      return `<tr>
        <td>#${u.id}</td>
        <td><span class="avatar-circle">${initials}</span><b>${u.full_name}</b></td>
        <td>@${u.username}</td>
        <td><span class="badge ${u.role === "admin" ? "badge-amber" : "badge-blue"}">${u.role}</span></td>
        <td>${u.farm_count ?? 0}</td>
        <td><span class="badge ${active ? "badge-green" : "badge-red"}">${active ? "Active" : "Inactive"}</span></td>
        <td>${isSelf ? "<span style='color:var(--slate-500);font-size:0.8rem;'>Current Admin</span>" : `<button class="btn btn-outline" style="padding:0.35rem 0.75rem;font-size:0.8rem;" onclick="toggleUserActive(${u.id})">${active ? "Deactivate" : "Activate"}</button>`}</td>
      </tr>`;
    })
    .join("");
}

function toggleAdminAddUser() {
  const f = document.getElementById("adm-add-user-form");
  f.style.display = f.style.display === "none" ? "block" : "none";
}

async function submitAdminAddUser(e) {
  e.preventDefault();
  const payload = {
    full_name: document.getElementById("adm-new-name").value.trim(),
    username: document.getElementById("adm-new-user").value.trim(),
    phone: document.getElementById("adm-new-phone").value.trim(),
    password: document.getElementById("adm-new-pass").value
  };
  const resp = await apiFetch("/api/admin/users", { method: "POST", body: JSON.stringify(payload) });
  const data = await resp.json();
  if (!resp.ok) { showToast(data.detail || "Failed to add user."); return; }
  e.target.reset();
  document.getElementById("adm-add-user-form").style.display = "none";
  showToast(`Created farmer @${data.user.username} in SQLite DB`);
  loadAdminDashboard();
}

async function toggleUserActive(uid) {
  const resp = await apiFetch(`/api/admin/users/${uid}/toggle`, { method: "POST" });
  const data = await resp.json();
  if (!resp.ok) { showToast(data.detail || "Action failed."); return; }
  showToast(`Account #${uid} is now ${data.is_active ? "Active" : "Inactive"}`);
  loadAdminDashboard();
}

function renderAdminPreds() {
  const tbody = document.querySelector("#adm-preds-table tbody");
  if (!tbody) return;
  const f = document.getElementById("adm-pred-filter")?.value || "all";
  const rows = (state.adminData.predictions || []).filter((r) => f === "all" || r.suitability_class === f);
  if (rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7"><div class="empty-state">No farm predictions recorded in database yet.</div></td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map((r) => `<tr>
      <td><b>${r.farm_name}</b></td>
      <td>@${r.owner_username || "—"}</td>
      <td>${r.district || "—"}</td>
      <td>${Number(r.area_ha || 0).toFixed(2)} ha</td>
      <td><span class="badge ${r.suitability_class === "Suitable" ? "badge-green" : "badge-amber"}">${r.suitability_class}</span></td>
      <td>${Math.round(r.predicted_yield_kg_ha || 0)}</td>
      <td><span class="badge badge-blue">${r.weather_risk_level}</span></td>
    </tr>`)
    .join("");
}

async function exportAdminPredsCSV() {
  const resp = await apiFetch("/api/admin/export-csv");
  if (!resp.ok) { showToast("Export failed."); return; }
  const text = await resp.text();
  const blob = new Blob([text], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "SesameAI_Admin_Predictions.csv";
  a.click();
  showToast("Exported authorised database CSV");
  loadAdminDashboard();
}

async function pingAdminAPIs() {
  const list = document.getElementById("adm-api-list");
  if (!list) return;
  list.innerHTML = `<div class="api-status-row"><span>Running live HTTP checks...</span><span class="badge badge-blue">Checking</span></div>`;
  try {
    const resp = await apiFetch("/api/admin/ping-apis");
    const data = await resp.json();
    if (!resp.ok) { showToast("API health check failed"); return; }
    list.innerHTML = data.checks
      .map((c) => `<div class="api-status-row"><span><b>${c.name}</b></span><span class="badge ${c.ok ? "badge-green" : "badge-red"}">● ${c.detail} (${c.latency_ms}ms)</span></div>`)
      .join("");
    showToast("Live API diagnostics complete");
    loadAdminDashboard();
  } catch (err) {
    showToast("Could not reach API diagnostics endpoint");
  }
}

function renderAdminAudits() {
  const tbody = document.querySelector("#adm-audit-table tbody");
  if (!tbody) return;
  const audits = state.adminData.audits || [];
  if (audits.length === 0) {
    tbody.innerHTML = `<tr><td colspan="4"><div class="empty-state">No audit logs yet.</div></td></tr>`;
    return;
  }
  tbody.innerHTML = audits
    .map((l) => `<tr><td>${l.created_at}</td><td><b>${l.actor_username || "system"}</b></td><td><span class="badge badge-blue">${l.action}</span></td><td>${l.details || ""}</td></tr>`)
    .join("");
}

function initFarmerCharts(forecastSeries = []) {
  const ctx = document.getElementById("farmerWeatherChart");
  if (!ctx) return;
  if (state.charts.farmer) state.charts.farmer.destroy();
  const labels = forecastSeries.length ? forecastSeries.map((d) => d.date.slice(5)) : ["Day 1", "Day 2", "Day 3", "Day 4", "Day 5", "Day 6", "Day 7"];
  const temps = forecastSeries.length ? forecastSeries.map((d) => d.temp_mean_c) : [0, 0, 0, 0, 0, 0, 0];
  const rains = forecastSeries.length ? forecastSeries.map((d) => d.rainfall_mm) : [0, 0, 0, 0, 0, 0, 0];
  state.charts.farmer = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Temp (°C)", data: temps, borderColor: "#14532d", tension: 0.35, fill: false },
        { label: "Rain (mm)", data: rains, borderColor: "#0284c7", backgroundColor: "rgba(2,132,199,0.12)", tension: 0.35, fill: true }
      ]
    }
  });
}

function initAdminCharts(data) {
  const preds = data.predictions || [];
  const suitCounts = {
    Suitable: preds.filter((p) => p.suitability_class === "Suitable").length,
    "Moderately Suitable": preds.filter((p) => p.suitability_class === "Moderately Suitable").length,
    "Not Suitable": preds.filter((p) => p.suitability_class === "Not Suitable").length
  };

  const c1 = document.getElementById("adminSuitChart");
  if (c1) {
    if (state.charts.admSuit) state.charts.admSuit.destroy();
    state.charts.admSuit = new Chart(c1, {
      type: "doughnut",
      data: {
        labels: Object.keys(suitCounts),
        datasets: [{ data: Object.values(suitCounts), backgroundColor: ["#14532d", "#f59e0b", "#ef4444"] }]
      }
    });
  }

  const byDistrict = {};
  preds.forEach((p) => {
    const d = p.district || "Unspecified";
    if (!byDistrict[d]) byDistrict[d] = [];
    byDistrict[d].push(Number(p.predicted_yield_kg_ha || 0));
  });
  const distLabels = Object.keys(byDistrict).length ? Object.keys(byDistrict) : ["No Data Yet"];
  const distVals = Object.keys(byDistrict).length
    ? distLabels.map((d) => Math.round(byDistrict[d].reduce((a, b) => a + b, 0) / byDistrict[d].length))
    : [0];

  const c2 = document.getElementById("adminYieldChart");
  if (c2) {
    if (state.charts.admYield) state.charts.admYield.destroy();
    state.charts.admYield = new Chart(c2, {
      type: "bar",
      data: {
        labels: distLabels,
        datasets: [{ label: "Avg Yield (kg/ha)", data: distVals, backgroundColor: ["#10b981", "#0ea5e9", "#8b5cf6", "#f59e0b", "#14b8a6"], borderRadius: 8 }]
      }
    });
  }

  const c3 = document.getElementById("adminTrendChart");
  if (c3) {
    if (state.charts.admTrend) state.charts.admTrend.destroy();
    state.charts.admTrend = new Chart(c3, {
      type: "bar",
      data: {
        labels: ["Registered Farmers", "Saved Farms", "Total Predictions", "Audit Events"],
        datasets: [{
          label: "Live SQLite Database Counts",
          data: [data.kpis.total_farmers || 0, data.kpis.total_farms || 0, data.kpis.total_predictions || 0, data.kpis.total_audits || 0],
          backgroundColor: ["#10b981", "#0ea5e9", "#8b5cf6", "#f59e0b"],
          borderRadius: 8
        }]
      }
    });
  }
}

// Smooth 60fps Scroll Progress, Hero Parallax & Scroll-Spy
let _scrollTicking = false;
window.addEventListener("scroll", () => {
  if (_scrollTicking) return;
  _scrollTicking = true;
  requestAnimationFrame(() => {
    const sy = window.scrollY;
    const nav = document.getElementById("main-navbar");
    if (nav) nav.classList.toggle("scrolled", sy > 20);
    const bar = document.getElementById("scroll-progress");
    if (bar) {
      const h = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = h > 0 ? `${Math.min(100, (sy / h) * 100)}%` : "0%";
    }
    const heroCard = document.querySelector(".hero-visual");
    if (heroCard && sy < 650) {
      heroCard.style.transform = `translate3d(0, ${sy * 0.08}px, 0) scale(${Math.max(0.94, 1 - sy * 0.00012)})`;
    }
    const sections = ["hero-sec", "features-sec", "workflow-sec", "tech-sec"];
    let currentId = sections[0];
    sections.forEach((id) => {
      const sec = document.getElementById(id);
      if (sec && sy >= sec.offsetTop - 160) currentId = id;
    });
    document.querySelectorAll(".nav-links a").forEach((a) => {
      a.classList.toggle("nav-active", a.getAttribute("href") === `#${currentId}`);
    });
    _scrollTicking = false;
  });
});

const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) entry.target.classList.add("visible");
      else if (entry.boundingClientRect.top > 0) entry.target.classList.remove("visible");
    });
  },
  { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
);

document.addEventListener("DOMContentLoaded", async () => {
  document.querySelectorAll(".reveal, .reveal-left, .reveal-right, .reveal-scale").forEach((el) => observer.observe(el));
  document.querySelectorAll(".feature-card").forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const r = card.getBoundingClientRect();
      const x = ((e.clientX - r.left) / r.width - 0.5) * 6;
      const y = ((e.clientY - r.top) / r.height - 0.5) * -6;
      card.style.transform = `perspective(700px) rotateX(${y}deg) rotateY(${x}deg) translateY(-5px)`;
    });
    card.addEventListener("mouseleave", () => { card.style.transform = ""; });
  });
  document.querySelectorAll(".count-up").forEach((el) => {
    const target = parseInt(el.dataset.target, 10);
    const suffix = el.dataset.suffix || "";
    let cur = 0;
    const step = Math.max(1, Math.ceil(target / 45));
    const timer = setInterval(() => {
      cur = Math.min(target, cur + step);
      el.textContent = cur.toLocaleString() + suffix;
      if (cur >= target) clearInterval(timer);
    }, 24);
  });

  // Restore valid session on refresh if token exists
  if (state.token) {
    try {
      const resp = await apiFetch("/api/auth/me");
      if (resp.ok) {
        const data = await resp.json();
        state.authUser = data.user;
      }
    } catch (_) {}
  }
});
