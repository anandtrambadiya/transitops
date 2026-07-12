// vehicles.js — MoveSync Vehicle Registry page
// Mock data. Anand: replace VEHICLES with data injected from Flask
// (e.g. `const VEHICLES = {{ vehicles | tojson }};`) and point
// saveVehicle() at a real API route (POST /api/vehicles, PUT /api/vehicles/<id>).

let VEHICLES = [
  { id: "v1", regNo: "GJ01AB452", name: "VAN-05",   type: "Van",   capacity: "500 kg", odometer: 74000,  cost: 620000,  status: "Available" },
  { id: "v2", regNo: "GJ01AB998", name: "TRUCK-11",  type: "Truck", capacity: "5 Ton",  odometer: 182000, cost: 2450000, status: "On Trip" },
  { id: "v3", regNo: "GJ01AB120", name: "MINI-03",   type: "Mini",  capacity: "1 Ton",  odometer: 66000,  cost: 410000,  status: "In Shop" },
  { id: "v4", regNo: "GJ01AB008", name: "VAN-04",    type: "Van",   capacity: "750 kg", odometer: 241900, cost: 590000,  status: "Retired" },
];

const STATUS_BADGE = {
  "Available": "badge-green",
  "On Trip": "badge-blue",
  "In Shop": "badge-amber",
  "Retired": "badge-red",
};

function formatCost(n) {
  // Indian numbering (lakh/crore style grouping), matches wireframe e.g. 6,20,000
  return Number(n).toLocaleString("en-IN");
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
      <td class="mono">${v.odometer.toLocaleString("en-IN")}</td>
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

function saveVehicle() {
  clearVehicleFormErrors();

  const id = val("vehicleId");
  const regNo = val("vehicleRegNo").trim();
  const name = val("vehicleName").trim();
  const type = val("vehicleType");
  const capacity = val("vehicleCapacity").trim();
  const odometerRaw = val("vehicleOdometer");
  const odometer = Number(odometerRaw);
  const costRaw = val("vehicleCost");
  const cost = Number(costRaw);
  const status = val("vehicleStatus");

  let hasError = false;

  if (!regNo) {
    setText("errRegNo", "Registration number is required.");
    hasError = true;
  } else {
    const dupe = VEHICLES.find(v => v.regNo.toLowerCase() === regNo.toLowerCase() && v.id !== id);
    if (dupe) {
      setText("errRegNo", "This registration number is already in use.");
      hasError = true;
    }
  }

  if (!name) {
    setText("errName", "Name / model is required.");
    hasError = true;
  }

  if (!capacity) {
    setText("errCapacity", "Capacity is required.");
    hasError = true;
  }

  if (!odometerRaw || isNaN(odometer) || odometer < 0) {
    setText("errOdometer", "Enter a valid odometer reading.");
    hasError = true;
  }

  if (!costRaw || isNaN(cost) || cost <= 0) {
    setText("errCost", "Enter a valid acquisition cost.");
    hasError = true;
  }

  if (hasError) return;

  const btn = document.getElementById("btnSaveVehicle");
  setLoading(btn, "Saving…");

  // Simulate save latency. Anand: replace with fetch() to the real API.
  setTimeout(() => {
    if (id) {
      const v = VEHICLES.find(x => x.id === id);
      Object.assign(v, { regNo, name, type, capacity, odometer, cost, status });
    } else {
      VEHICLES.push({
        id: "v" + (VEHICLES.length + 1) + "_" + Date.now(),
        regNo, name, type, capacity, odometer, cost, status,
      });
    }
    resetBtn(btn, "", "Save Vehicle");
    closeVehicleModal();
    renderVehicleTable();
  }, 400);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

document.addEventListener("DOMContentLoaded", renderVehicleTable);