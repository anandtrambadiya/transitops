// driver_dashboard.js — MoveSync Driver Dashboard
// Mock data. Anand: replace with data injected from Flask, scoped to the
// logged-in driver only, e.g.:
//   const CURRENT_TRIP = {{ current_trip | tojson }};
//   const MY_VEHICLE   = {{ my_vehicle | tojson }};
// Every query on the backend for this page MUST filter by the driver's own
// id (session['user_id']) — a driver should never be able to see another
// driver's trip, vehicle, or receipts by editing the request.

const CURRENT_TRIP = {
  id: "TRP-102",
  route: "Rajkot → Ahmedabad",
  vehicle: "VAN-05",
  cargo: "450 kg",
  status: "Dispatched",
};

const MY_VEHICLE = {
  model: "Tata Ace",
  regNo: "GJ03AB1234",
  capacity: "500 kg",
  odometer: "45,320 km",
};

const UPCOMING_TRIPS = [
  { when: "Tomorrow", route: "Rajkot → Surat" },
];

const MY_PROFILE = {
  licenseStatus: "Valid",
  safetyScore: 95,
};

const NOTIFICATIONS = [
  { text: "New Trip Assigned", type: "info" },
  { text: "License Valid", type: "success" },
  { text: "Vehicle Inspection Due Soon", type: "warning" },
  { text: "Fuel Receipt Pending Verification", type: "warning" },
];

const STATUS_BADGE = {
  "Dispatched": "badge-indigo",
  "On Trip": "badge-blue",
  "Completed": "badge-green",
  "Draft": "badge-gray",
};

const NOTIF_ICON = {
  info: "🔔",
  success: "✅",
  warning: "⚠️",
};

function renderCurrentTrip() {
  const el = document.getElementById("currentTripInfo");
  el.innerHTML = `
    <div class="info-row"><span class="info-label">Trip ID</span><span class="mono">${CURRENT_TRIP.id}</span></div>
    <div class="info-row"><span class="info-label">Route</span><span>${CURRENT_TRIP.route}</span></div>
    <div class="info-row"><span class="info-label">Vehicle</span><span>${CURRENT_TRIP.vehicle}</span></div>
    <div class="info-row"><span class="info-label">Cargo</span><span>${CURRENT_TRIP.cargo}</span></div>
    <div class="info-row"><span class="info-label">Status</span><span class="badge ${STATUS_BADGE[CURRENT_TRIP.status] || 'badge-gray'}">${CURRENT_TRIP.status}</span></div>
  `;
  const statusBadge = document.getElementById("driverStatusBadge");
  statusBadge.textContent = CURRENT_TRIP.status === "Dispatched" || CURRENT_TRIP.status === "On Trip" ? "On Trip" : "Available";
}

function renderMyVehicle() {
  const el = document.getElementById("myVehicleInfo");
  el.innerHTML = `
    <div class="info-row"><span class="info-label">Vehicle</span><span>${MY_VEHICLE.model}</span></div>
    <div class="info-row"><span class="info-label">Registration</span><span class="mono">${MY_VEHICLE.regNo}</span></div>
    <div class="info-row"><span class="info-label">Capacity</span><span>${MY_VEHICLE.capacity}</span></div>
    <div class="info-row"><span class="info-label">Current Odometer</span><span class="mono">${MY_VEHICLE.odometer}</span></div>
  `;
}

function renderUpcomingTrips() {
  const el = document.getElementById("upcomingTripsList");
  if (UPCOMING_TRIPS.length === 0) {
    el.innerHTML = `<li class="driver-empty-item">No upcoming trips scheduled.</li>`;
    return;
  }
  el.innerHTML = UPCOMING_TRIPS.map(t => `
    <li class="driver-upcoming-item">
      <span class="driver-upcoming-when">${t.when}</span>
      <span>${t.route}</span>
    </li>
  `).join("");
}

function renderMyProfile() {
  const el = document.getElementById("myProfileInfo");
  const scoreClass = MY_PROFILE.safetyScore >= 90 ? "text-success" : MY_PROFILE.safetyScore >= 70 ? "text-warning" : "text-danger";
  el.innerHTML = `
    <div class="info-row"><span class="info-label">License Status</span><span class="badge badge-green">${MY_PROFILE.licenseStatus}</span></div>
    <div class="info-row"><span class="info-label">Safety Score</span><span class="${scoreClass}" style="font-weight:600;">${MY_PROFILE.safetyScore}/100</span></div>
  `;
}

function renderNotifications() {
  const el = document.getElementById("notificationList");
  el.innerHTML = NOTIFICATIONS.map(n => `
    <li class="driver-notification-item">
      <span class="driver-notification-icon">${NOTIF_ICON[n.type] || "🔔"}</span>
      <span>${n.text}</span>
    </li>
  `).join("");
}

function submitReceipt(event) {
  event.preventDefault();
  hide("receiptFormAlert");
  setText("errReceiptImage", "");

  const fileInput = document.getElementById("receiptImage");
  if (!fileInput.files || fileInput.files.length === 0) {
    setText("errReceiptImage", "Please attach a receipt image.");
    return false;
  }

  const trip = val("receiptTrip");
  const vehicle = val("receiptVehicle");
  const btn = document.getElementById("btnUploadReceipt");
  setLoading(btn, "Uploading…");

  // Simulate upload. Anand: replace with fetch() POST to /api/fuel-receipts
  // (multipart/form-data — include the file, trip id, vehicle id).
  // Backend must associate the receipt with session['user_id'] server-side,
  // never trust a driver-supplied "driver_id" from the client.
  setTimeout(() => {
    resetBtn(btn, "", "Upload Receipt");
    document.getElementById("receiptStatusBadge").style.display = "inline-flex";
    fileInput.value = "";
  }, 500);

  return false;
}

document.addEventListener("DOMContentLoaded", () => {
  renderCurrentTrip();
  renderMyVehicle();
  renderUpcomingTrips();
  renderMyProfile();
  renderNotifications();
});