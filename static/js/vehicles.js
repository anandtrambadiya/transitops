// vehicles.js — MoveSync Vehicle Registry page
// Talks to the real API: GET/POST /api/vehicles, PUT /api/vehicles/<id>.
// Client-side checks below are for instant feedback only — the server in
// routes/vehicles.py re-validates everything and is the actual source of
// truth, since client-side validation can be bypassed entirely.

let VEHICLES = [];

const STATUS_BADGE = {
  "Available": "badge-green",
  "On Trip": "badge-blue",
  "In Shop": "badge-amber",
  "Retired": "badge-red",
};

function formatCost(n) {
  return Number(n).toLocaleString("en-IN");
}

async function fetchVehicles() {
  try {
    const res = await fetch("/api/vehicles");
    if (!res.ok) throw new Error("Failed to load vehicles.");
    VEHICLES = await res.json();
  } catch (err) {
    console.error(err);
    VEHICLES = [];
    showAlert("Couldn't load vehicles. Refresh to try again.");
  }
  renderVehicleTable();
}

function renderVehicleTable() {
  const type = val("filterType");
  const status = val("filterStatus");
  const search = (val("filterSearch") || "").trim().toLowerCase();

  const rows = VEHICLES.filter(v => {
    if (type !== "all" && v.type !== type) return false;
    if (status !== "all" && v.status !== status) return false;
    if (search && !v.regNo.toLowerCase().includes(search)) return false;
    return true;
  });

  const tbody = document.getElementById("vehicleTableBody");
  tbody.innerHTML = "";

  if (rows.length === 0) {
    show("vehicleEmptyState");
    return;
  }
  hide("vehicleEmptyState");

  rows.forEach(v => {
    const tr = document.createElement("tr");
    tr.classList.add("row-clickable");
    tr.onclick = () => openVehicleModal(v.id);
    tr.innerHTML = `
      <td class="mono">${escapeHtml(v.regNo)}</td>
      <td>${escapeHtml(v.name)}</td>
      <td>${escapeHtml(v.type)}</td>
      <td>${escapeHtml(v.capacity)}</td>
      <td class="mono">${Number(v.odometer).toLocaleString("en-IN")}</td>
      <td class="mono">${formatCost(v.cost)}</td>
      <td><span class="badge ${STATUS_BADGE[v.status] || 'badge-gray'}">${v.status}</span></td>
    `;
    tbody.appendChild(tr);
  });
}

function openVehicleModal(vehicleId) {
  clearVehicleFormErrors();
  const overlay = document.getElementById("vehicleModalOverlay");
  const title = document.getElementById("vehicleModalTitle");

  if (vehicleId) {
    const v = VEHICLES.find(x => x.id === vehicleId);
    if (!v) return;
    title.textContent = "Edit Vehicle";
    document.getElementById("vehicleId").value = v.id;
    document.getElementById("vehicleRegNo").value = v.regNo;
    document.getElementById("vehicleName").value = v.name;
    document.getElementById("vehicleType").value = v.type;
    document.getElementById("vehicleCapacity").value = v.capacity;
    document.getElementById("vehicleOdometer").value = v.odometer;
    document.getElementById("vehicleCost").value = v.cost;
    document.getElementById("vehicleStatus").value = v.status;
  } else {
    title.textContent = "Add Vehicle";
    document.getElementById("vehicleId").value = "";
    document.getElementById("vehicleRegNo").value = "";
    document.getElementById("vehicleName").value = "";
    document.getElementById("vehicleType").value = "Van";
    document.getElementById("vehicleCapacity").value = "";
    document.getElementById("vehicleOdometer").value = "";
    document.getElementById("vehicleCost").value = "";
    document.getElementById("vehicleStatus").value = "Available";
  }

  overlay.classList.add("open");
}

function closeVehicleModal() {
  document.getElementById("vehicleModalOverlay").classList.remove("open");
}

function clearVehicleFormErrors() {
  ["errRegNo", "errName", "errCapacity", "errOdometer", "errCost"].forEach(id => setText(id, ""));
  hide("vehicleFormAlert");
}

// Quick client-side pass — catches obvious empty fields before we even hit
// the network. Server-side validate_vehicle_payload() in vehicles.py is
// the real check (uniqueness, type ranges, etc.) and always runs too.
function clientValidateVehicle() {
  const errors = {};
  if (!val("vehicleRegNo").trim()) errors.regNo = "Registration number is required.";
  if (!val("vehicleName").trim()) errors.name = "Name / model is required.";
  if (!val("vehicleCapacity").trim()) errors.capacity = "Capacity is required.";
  const odometer = val("vehicleOdometer");
  if (!odometer || isNaN(Number(odometer)) || Number(odometer) < 0) errors.odometer = "Enter a valid odometer reading.";
  const cost = val("vehicleCost");
  if (!cost || isNaN(Number(cost)) || Number(cost) <= 0) errors.cost = "Enter a valid acquisition cost.";
  return errors;
}

function applyFieldErrors(errors) {
  const map = { regNo: "errRegNo", name: "errName", capacity: "errCapacity", odometer: "errOdometer", cost: "errCost" };
  Object.entries(errors).forEach(([key, msg]) => {
    if (map[key]) setText(map[key], msg);
  });
}

async function saveVehicle() {
  clearVehicleFormErrors();

  const clientErrors = clientValidateVehicle();
  if (Object.keys(clientErrors).length > 0) {
    applyFieldErrors(clientErrors);
    return;
  }

  const id = val("vehicleId");
  const payload = {
    regNo: val("vehicleRegNo").trim(),
    name: val("vehicleName").trim(),
    type: val("vehicleType"),
    capacity: val("vehicleCapacity").trim(),
    odometer: Number(val("vehicleOdometer")),
    cost: Number(val("vehicleCost")),
    status: val("vehicleStatus"),
  };

  const btn = document.getElementById("btnSaveVehicle");
  setLoading(btn, "Saving…");

  try {
    const res = await fetch(id ? `/api/vehicles/${id}` : "/api/vehicles", {
      method: id ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) {
      if (data.errors) applyFieldErrors(data.errors);
      else showAlert(data.message || "Couldn't save vehicle.");
      resetBtn(btn, "", "Save Vehicle");
      return;
    }

    resetBtn(btn, "", "Save Vehicle");
    closeVehicleModal();
    await fetchVehicles();
  } catch (err) {
    console.error(err);
    resetBtn(btn, "", "Save Vehicle");
    showAlert("Network error — please try again.");
  }
}

function showAlert(msg) {
  const el = document.getElementById("vehicleFormAlert");
  if (el) { setText("vehicleFormAlert", msg); show("vehicleFormAlert"); }
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

document.addEventListener("DOMContentLoaded", fetchVehicles);