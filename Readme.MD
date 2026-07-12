# MoveSync — Smart Transport Operations Platform

A full-stack fleet management system built for the **TransitOps Hackathon**. MoveSync digitizes the complete lifecycle of transport operations — from vehicle registration and driver management to trip dispatch, maintenance, fuel tracking, and live fleet visibility.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, Flask, SQLAlchemy |
| Database | SQLite (dev) — swap URI for PostgreSQL/MySQL in prod |
| Frontend | Jinja2 templates, Vanilla JS, Plain CSS |
| Charts | Chart.js (CDN, no API key) |
| Maps | Leaflet.js + OpenStreetMap (CDN, no API key) |
| GPS | Browser Geolocation API (built-in, no API key) |

**No paid APIs. No Google Maps. No npm. No build step.**

---

## Roles

| Role | Access |
|------|--------|
| Fleet Manager | Full access — vehicles, drivers, maintenance, reports |
| Dispatcher | Trips, assign vehicles/drivers, live map |
| Safety Officer | Driver compliance, license tracking, safety scores |
| Financial Analyst | Fuel logs, expenses, cost reports, CSV export |
| Driver | Personal trip portal, GPS location sharing, fuel receipts |

---

## Setup

### 1. Clone and install

```bash
git clone <repo-url>
cd transitops
pip install -r requirements.txt
```

### 2. Run the app

```bash
python app.py
```

Tables are created automatically on first run.

### 3. Seed test data

In a second terminal:

```bash
python seed.py
```

This creates users, vehicles, drivers, trips, maintenance logs, fuel logs, expenses, and demo GPS locations.

### 4. Open in browser

```
http://127.0.0.1:5000
```

---

## Login Credentials (after seeding)

| Email | Password | Role |
|-------|----------|------|
| fleet@test.com | password123 | Fleet Manager |
| dispatch@test.com | password123 | Dispatcher |
| safety@test.com | password123 | Safety Officer |
| finance@test.com | password123 | Financial Analyst |
| alex@test.com | password123 | Driver |

---

## Project Structure

```
transitops/
├── app.py                  # Flask app factory, blueprint registration
├── models.py               # SQLAlchemy models
├── permissions.py          # RBAC decorators and role access map
├── seed.py                 # Test data seeder
├── validators.py           # Input validation helpers
├── requirements.txt
│
├── routes/
│   ├── auth.py             # Login, logout, dashboard
│   ├── vehicles.py         # Vehicle CRUD
│   ├── drivers.py          # Driver CRUD, suspend/unsuspend
│   ├── trips.py            # Trip lifecycle (draft → dispatch → complete)
│   ├── maintenance.py      # Maintenance records, open/close
│   ├── fuel.py             # Fuel logs and expense tracking
│   ├── reports.py          # Analytics, CSV export
│   ├── my_trips.py         # Driver portal (assigned trips, fuel receipt)
│   └── map.py              # Live map, GPS location API
│
├── templates/
│   ├── base.html           # Sidebar, topbar, dark/light theme toggle
│   ├── login.html          # Login + request access
│   ├── dashboard.html      # Role-aware KPI dashboard
│   ├── vehicles/           # Vehicle list, form, detail panel
│   ├── drivers/            # Driver list, form, detail panel
│   ├── trips/              # Trip list, create, detail, complete form
│   ├── maintenance/        # Maintenance log + initiate form
│   ├── fuel/               # Fuel logs and expenses (tabbed)
│   ├── reports/            # Analytics + CSV export
│   ├── my_trips/           # Driver portal
│   └── map.html            # Live Leaflet map
│
└── static/
    ├── css/style.css       # Global stylesheet with dark/light theme
    └── js/
        ├── app.js          # Global JS (login, theme toggle, utilities)
        └── vehicles.js     # Vehicle page specific JS
```

---

## Key Features

### Authentication & Security
- Email + password login with role selection
- 5 failed attempts → account locked automatically
- Session-based authentication
- Role-based access control on every route

### Vehicle Management
- Full CRUD with unique registration number enforcement
- Status lifecycle: Available → On Trip → In Shop → Retired
- Retired and In Shop vehicles excluded from dispatch automatically
- Slide-out detail panel with maintenance and trip history

### Driver Management
- Driver profiles with license expiry tracking
- License expiry warnings at 90 days, blocked at expiry
- Safety score (0–100) with automatic badge: Excellent / Good / Needs Attention / High Risk / Unsafe
- Suspend/unsuspend with trip protection (cannot suspend driver on trip)
- Driver login account created simultaneously with driver profile

### Trip Management
- Full lifecycle: Draft → Dispatched → Completed → Cancelled
- Smart dropdowns — only eligible vehicles and drivers shown
- Cargo weight validation against vehicle max load capacity
- Dispatch auto-sets vehicle + driver to "On Trip"
- Completion auto-sets both back to "Available" and updates odometer
- Cancellation restores both to previous status

### Maintenance
- Create records for Available or In Shop vehicles
- Creating a record auto-sets vehicle to "In Shop" → disappears from dispatch
- Close maintenance with final cost → vehicle restored to Available
- Multiple open records per vehicle supported

### Fuel & Expenses
- Fuel logs with per-liter cost calculation
- Expense categories: Toll, Parking, Driver Allowance, Repair, Cleaning, Other
- Per-vehicle operational cost rollup (fuel + maintenance + expenses)
- Vehicle ROI = (Revenue − Operational Cost) / Acquisition Cost × 100

### Reports & Analytics
- Fleet utilization percentage (live)
- Monthly completed trips bar chart (Chart.js)
- Per-vehicle: trips, distance, fuel efficiency (km/L), op cost, revenue, ROI
- Per-driver: safety score, badge, trips completed, cancellations
- CSV export for vehicles and trips (one click, no server processing)

### Live Fleet Map
- Leaflet.js + OpenStreetMap — zero cost, zero API key
- Driver shares GPS via browser Geolocation API (one-click permission)
- Location sent to backend every 30 seconds automatically
- Dispatcher map auto-refreshes every 30 seconds
- Click marker → popup with driver name, vehicle, trip ID, last update time
- Architecture ready for ETA calculation, route deviation, geofencing

### UI/UX
- Dark / Light theme toggle (persists in localStorage)
- Role-aware sidebar — each role sees only their permitted pages
- Responsive layout
- Flash messages for every action
- Inline form validation with field-level errors
- Empty states with contextual action prompts
- Status badges color-coded across all pages

---

## Business Rules Enforced

| Rule | Where enforced |
|------|---------------|
| Unique vehicle registration number | DB unique constraint + route validation |
| Retired/In Shop vehicles excluded from dispatch | Route query filter + UI dropdown |
| Expired license drivers excluded from dispatch | Route query filter + UI dropdown |
| Suspended drivers excluded from dispatch | Route query filter + UI dropdown |
| Cargo weight ≤ vehicle max load capacity | Route validation |
| Driver/vehicle cannot be double-assigned | Status check before dispatch |
| Dispatch sets both vehicle + driver to On Trip | Atomic DB transaction |
| Completion restores both to Available | Atomic DB transaction |
| Maintenance auto-sets vehicle to In Shop | Route side effect |
| Close maintenance restores vehicle to Available | Route side effect (checks for other open records) |

---

## Live Map — How It Works

```
Driver opens MoveSync on mobile browser
        ↓
Clicks "Share My Location"
        ↓
Browser asks: "Allow location access?" → Allow
        ↓
Browser Geolocation API retrieves GPS coordinates
        ↓
Every 30 seconds → POST /map/api/location/update
        ↓
Backend upserts VehicleLocation table (one row per trip)
        ↓
Dispatcher map polls /map/api/locations every 30 seconds
        ↓
Leaflet markers update on map
```

**For demo on local network:**
1. Run `python app.py`
2. Find your IP: `ipconfig` (Windows) or `ifconfig` (Mac/Linux)
3. Open `http://YOUR_IP:5000` on phone (same WiFi)
4. Log in as driver → active trip → Share My Location
5. Dispatcher sees marker on map

---

## Future Enhancements

- Admin panel for user management and account unlock
- Real-time updates via Socket.IO (no polling)
- ETA calculation based on distance and average speed
- Route deviation detection and alerts
- Overspeeding detection (requires continuous GPS)
- Trip replay (GPS history)
- Predictive maintenance alerts
- AI-powered safety risk scoring
- Mobile app (PWA)
- Email/SMS notifications for license expiry

---

## Team

Built in 8 hours at TransitOps Hackathon.

- **Heer Chokshi** — Frontend and system flow setup and arch.
- **Anand Trambadiya** — Backend