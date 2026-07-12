// drivers.js — MoveSync Driver Management page
// Talks to the real API: GET/POST /api/drivers, PUT /api/drivers/<id>.
// Client-side checks are instant-feedback only — routes/drivers.py's
// validate_driver_payload() is the real source of truth.

let DRIVERS = [];

const STATUS_BADGE = {
  "Active": "badge-green",
  "On Leave": "badge-amber",
  "Suspended": "badge-red",
};

async function fetchDrivers() {
  try {
    const res = await fetch("/api/drivers");
    if (!res.ok) throw new Error("Failed to load drivers.");
    DRIVERS = await res.json();
  } catch (err) {
    console.error(err);
    DRIVERS = [];
    showAlert("Couldn't load drivers. Refresh to try again.");
  }
  renderDriverTable();
}

function daysUntil(dateStr) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const target = new Date(dateStr);
  return Math.ceil((target - today) / (1000 * 60 * 60 * 24));
}

function licenseStatus(dateStr) {
  const days = daysUntil(dateStr);
  if (days < 0) return "expired";
  if (days <= 30) return "expiring";
  return "ok";
}

function formatExpiry(dateStr) {
  const days = daysUntil(dateStr);
  const label = new Date(dateStr).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  if (days < 0) return `<span class="text-danger">${label} (expired)</span>`;
  if (days <= 30) return `<span class="text-warning">${label} (${days}d left)</span>`;
  return label;
}

function renderDriverTable() {
  const status = val("filterStatus");
  const license = val("filterLicense");
  const search = (val("filterSearch") || "").trim().toLowerCase();

  const rows = DRIVERS.filter(d => {
    if (status !== "all" && d.status !== status) return false;
    if (license !== "all" && licenseStatus(d.expiry) !== license) return false;
    if (search) {
      const haystack = `${d.name} ${d.license}`.toLowerCase();
      if (!haystack.includes(search)) return false;
    }
    return true;
  });

  const tbody = document.getElementById("driverTableBody");
  tbody.innerHTML = "";

  if (rows.length === 0) {
    show("driverEmptyState");
    return;
  }
  hide("driverEmptyState");

  rows.forEach(d => {
    const tr = document.createElement("tr");
    tr.classList.add("row-clickable");
    tr.onclick = () => openDriverModal(d.id);
    tr.innerHTML = `
      <td>${escapeHtml(d.name)}</td>
      <td class="mono">${escapeHtml(d.license)}</td>
      <td class="mono">${formatExpiry(d.expiry)}</td>
      <td class="mono">${escapeHtml(d.phone)}</td>
      <td>${d.vehicle ? escapeHtml(d.vehicle) : '<span class="text-muted">Unassigned</span>'}</td>
      <td><span class="badge ${STATUS_BADGE[d.status] || 'badge-gray'}">${d.status}</span></td>
    `;
    tbody.appendChild(tr);
  });
}

function openDriverModal(driverId) {
  clearDriverFormErrors();
  const overlay = document.getElementById("driverModalOverlay");
  const title = document.getElementById("driverModalTitle");

  if (driverId) {
    const d = DRIVERS.find(x => x.id === driverId);
    if (!d) return;
    title.textContent = "Edit Driver";
    document.getElementById("driverId").value = d.id;
    document.getElementById("driverName").value = d.name;
    document.getElementById("driverLicense").value = d.license;
    document.getElementById("driverLicenseExpiry").value = d.expiry;
    document.getElementById("driverPhone").value = d.phone;
    document.getElementById("driverStatus").value = d.status;
  } else {
    title.textContent = "Add Driver";
    document.getElementById("driverId").value = "";
    document.getElementById("driverName").value = "";
    document.getElementById("driverLicense").value = "";
    document.getElementById("driverLicenseExpiry").value = "";
    document.getElementById("driverPhone").value = "";
    document.getElementById("driverStatus").value = "Active";
  }

  overlay.classList.add("open");
}

function closeDriverModal() {
  document.getElementById("driverModalOverlay").classList.remove("open");
}

function clearDriverFormErrors() {
  ["errName", "errLicense", "errExpiry", "errPhone"].forEach(id => setText(id, ""));
  hide("driverFormAlert");
}

function clientValidateDriver() {
  const errors = {};
  if (!val("driverName").trim()) errors.name = "Full name is required.";
  if (!val("driverLicense").trim()) errors.license = "License number is required.";
  if (!val("driverLicenseExpiry")) errors.expiry = "License expiry date is required.";
  if (!val("driverPhone").trim()) errors.phone = "Phone number is required.";
  return errors;
}

function applyFieldErrors(errors) {
  const map = { name: "errName", license: "errLicense", expiry: "errExpiry", phone: "errPhone" };
  Object.entries(errors).forEach(([key, msg]) => {
    if (map[key]) setText(map[key], msg);
  });
}

async function saveDriver() {
  clearDriverFormErrors();

  const clientErrors = clientValidateDriver();
  if (Object.keys(clientErrors).length > 0) {
    applyFieldErrors(clientErrors);
    return;
  }

  const id = val("driverId");
  const payload = {
    name: val("driverName").trim(),
    license: val("driverLicense").trim(),
    expiry: val("driverLicenseExpiry"),
    phone: val("driverPhone").trim(),
    vehicle: val("driverVehicle") || null,
    status: val("driverStatus"),
  };

  const btn = document.getElementById("btnSaveDriver");
  setLoading(btn, "Saving…");

  try {
    const res = await fetch(id ? `/api/drivers/${id}` : "/api/drivers", {
      method: id ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) {
      if (data.errors) applyFieldErrors(data.errors);
      else showAlert(data.message || "Couldn't save driver.");
      resetBtn(btn, "", "Save Driver");
      return;
    }

    resetBtn(btn, "", "Save Driver");
    closeDriverModal();
    await fetchDrivers();
  } catch (err) {
    console.error(err);
    resetBtn(btn, "", "Save Driver");
    showAlert("Network error — please try again.");
  }
}

function showAlert(msg) {
  const el = document.getElementById("driverFormAlert");
  if (el) { setText("driverFormAlert", msg); show("driverFormAlert"); }
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

document.addEventListener("DOMContentLoaded", fetchDrivers);