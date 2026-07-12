# Trip Module — Backend Specification

**Stack:** Flask + Jinja2 + SQLAlchemy  
**File to create:** `routes/trips.py`  
**Register in `app.py` as:** `url_prefix="/trips"`

---

## Who sees what

| Role | Access |
|---|---|
| Fleet Manager | Create, view all trips, dispatch, cancel, view details |
| Dispatcher | Create, view all trips, dispatch, cancel, view details |
| Driver | Only `/my-trips` — sees their own assigned trips, starts and completes them |
| Safety Officer | Read-only view of all trips |
| Financial Analyst | Read-only view (for cost reporting) |

---

## Revised auth model (no public signup)

**Old thinking:** Driver signs up publicly → fleet manager approves.  
**New thinking:** Fleet manager creates the driver's login directly. Shares username + password with the real-world driver. Driver logs in and works.

This means:

- No `approval_status` field needed on `User`
- No pending queue
- No signup page at all for drivers
- Fleet manager goes to **Driver Management → Add Driver** — this creates BOTH the `Driver` profile record AND a `User` account in one form
- Fleet manager sets a temporary password, tells the driver, driver logs in

### What the "Add Driver" form creates (two records, one form)

```python
# Fleet manager fills one form. Backend creates two records atomically.

# 1. User account (for login)
user = User(
    name          = name,
    email         = email,           # or use a generated username like "driver_alex"
    role          = UserRole.DRIVER,
    is_active     = True,
)
user.set_password(temp_password)     # fleet manager sets this

# 2. Driver profile (for trip assignment)
driver = Driver(
    name             = name,
    license_number   = license_number,
    license_category = license_category,
    license_expiry   = license_expiry,
    contact_number   = contact_number,
    safety_score     = 100.0,
    status           = DriverStatus.AVAILABLE,
    user_id          = user.id,      # link them
)

db.session.add_all([user, driver])
db.session.commit()
```

Update the `DRIVER_MODULE.md` route `POST /drivers/create` to do this instead of creating only a `Driver` record.

---

## Trip lifecycle

```
DRAFT → DISPATCHED → COMPLETED
                   → CANCELLED
```

| Status | Who sets it | When |
|---|---|---|
| `draft` | System | On creation — default |
| `dispatched` | Dispatcher / Fleet Manager | When they hit "Dispatch" |
| `completed` | Driver | When driver submits final odometer + fuel |
| `cancelled` | Dispatcher / Fleet Manager | Any time before completion |

**There is no going back.** Completed and cancelled are terminal states.

---

## File structure

```
transitops/
├── routes/
│   ├── vehicles.py
│   ├── drivers.py
│   ├── trips.py          ← you build this
│   └── my_trips.py       ← driver's view (separate, build after trips)
├── templates/
│   └── trips/
│       ├── list.html
│       ├── create.html
│       ├── detail.html
│       └── _complete_form.html   ← modal for driver to enter final data
```

---

## Blueprint setup

```python
# routes/trips.py

from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from models import db, Trip, Vehicle, Driver, TripStatus, VehicleStatus, DriverStatus
from datetime import datetime

trips_bp = Blueprint("trips", __name__, template_folder="../templates/trips")
```

Register in `app.py`:
```python
from routes.trips import trips_bp
app.register_blueprint(trips_bp, url_prefix="/trips")
```

---

## Routes

### 1. List all trips

```
GET /trips
```

**Query params (all optional):**

| Param | Type | Example | What it does |
|---|---|---|---|
| `status` | string | `dispatched` | Filter by trip status |
| `vehicle_id` | int | `3` | Filter by vehicle |
| `driver_id` | int | `2` | Filter by driver |
| `q` | string | `Rajkot` | Search source or destination |

```python
@trips_bp.route("/", methods=["GET"])
def list_trips():
    query = Trip.query

    status     = request.args.get("status", "").strip()
    vehicle_id = request.args.get("vehicle_id", "").strip()
    driver_id  = request.args.get("driver_id", "").strip()
    q          = request.args.get("q", "").strip()

    if status and status in TripStatus.ALL:
        query = query.filter(Trip.status == status)
    if vehicle_id.isdigit():
        query = query.filter(Trip.vehicle_id == int(vehicle_id))
    if driver_id.isdigit():
        query = query.filter(Trip.driver_id == int(driver_id))
    if q:
        query = query.filter(
            db.or_(
                Trip.source.ilike(f"%{q}%"),
                Trip.destination.ilike(f"%{q}%")
            )
        )

    trips = query.order_by(Trip.created_at.desc()).all()

    return render_template("trips/list.html",
                           trips=trips,
                           filters={"status": status, "q": q})
```

---

### 2. Create trip (show form)

```
GET /trips/create
```

This page has two dropdowns that must only show eligible options:

```python
@trips_bp.route("/create", methods=["GET"])
def create_trip_form():
    # Only available vehicles — retired and in_shop never appear
    available_vehicles = Vehicle.query.filter_by(
        status=VehicleStatus.AVAILABLE
    ).order_by(Vehicle.name).all()

    # Only dispatchable drivers — available status AND valid license
    from datetime import date
    available_drivers = Driver.query.filter(
        Driver.status == DriverStatus.AVAILABLE,
        Driver.license_expiry >= date.today()
    ).order_by(Driver.name).all()

    return render_template("trips/create.html",
                           available_vehicles=available_vehicles,
                           available_drivers=available_drivers,
                           errors={},
                           form_data={})
```

---

### 3. Save trip as draft

```
POST /trips/create
```

**Form fields:**

| Field | Required | Validation |
|---|---|---|
| `source` | Yes | 1–200 chars |
| `destination` | Yes | 1–200 chars, must differ from source |
| `vehicle_id` | Yes | Must exist, must be `available` |
| `driver_id` | Yes | Must exist, must be `available` + valid license |
| `cargo_weight_kg` | Yes | Float > 0, must not exceed vehicle's `max_load_kg` |
| `planned_distance_km` | Yes | Float > 0 |

**Status is always `draft` on creation. Never accepted from form.**

```python
@trips_bp.route("/create", methods=["POST"])
def create_trip():
    from datetime import date
    errors = {}

    source      = request.form.get("source", "").strip()
    destination = request.form.get("destination", "").strip()
    vehicle_id  = request.form.get("vehicle_id", "").strip()
    driver_id   = request.form.get("driver_id", "").strip()

    try:
        cargo_weight = float(request.form.get("cargo_weight_kg", 0))
    except ValueError:
        cargo_weight = 0

    try:
        planned_dist = float(request.form.get("planned_distance_km", 0))
    except ValueError:
        planned_dist = 0

    # Field validations
    if not source:
        errors["source"] = "Source is required."
    if not destination:
        errors["destination"] = "Destination is required."
    if source and destination and source.lower() == destination.lower():
        errors["destination"] = "Destination must differ from source."
    if cargo_weight <= 0:
        errors["cargo_weight_kg"] = "Cargo weight must be greater than 0."
    if planned_dist <= 0:
        errors["planned_distance_km"] = "Planned distance must be greater than 0."

    # Vehicle validation
    vehicle = None
    if not vehicle_id.isdigit():
        errors["vehicle_id"] = "Select a vehicle."
    else:
        vehicle = Vehicle.query.get(int(vehicle_id))
        if not vehicle:
            errors["vehicle_id"] = "Selected vehicle does not exist."
        elif vehicle.status != VehicleStatus.AVAILABLE:
            errors["vehicle_id"] = f"'{vehicle.name}' is currently {vehicle.status}. Select an available vehicle."
        elif cargo_weight > 0 and cargo_weight > vehicle.max_load_kg:
            errors["cargo_weight_kg"] = (
                f"Cargo ({cargo_weight} kg) exceeds '{vehicle.name}' max capacity "
                f"({vehicle.max_load_kg} kg). Over by {cargo_weight - vehicle.max_load_kg:.1f} kg."
            )

    # Driver validation
    driver = None
    if not driver_id.isdigit():
        errors["driver_id"] = "Select a driver."
    else:
        driver = Driver.query.get(int(driver_id))
        if not driver:
            errors["driver_id"] = "Selected driver does not exist."
        elif driver.status != DriverStatus.AVAILABLE:
            errors["driver_id"] = f"'{driver.name}' is currently {driver.status}."
        elif driver.license_expiry < date.today():
            errors["driver_id"] = (
                f"'{driver.name}' license expired on {driver.license_expiry}. "
                f"Cannot be assigned to a trip."
            )

    if errors:
        available_vehicles = Vehicle.query.filter_by(status=VehicleStatus.AVAILABLE).all()
        available_drivers  = Driver.query.filter(
            Driver.status == DriverStatus.AVAILABLE,
            Driver.license_expiry >= date.today()
        ).all()
        flash("Please fix the errors below.", "error")
        return render_template("trips/create.html",
                               available_vehicles=available_vehicles,
                               available_drivers=available_drivers,
                               errors=errors,
                               form_data=request.form)

    trip = Trip(
        vehicle_id          = vehicle.id,
        driver_id           = driver.id,
        source              = source,
        destination         = destination,
        cargo_weight_kg     = cargo_weight,
        planned_distance_km = planned_dist,
        status              = TripStatus.DRAFT,
        odometer_start      = vehicle.odometer_km,   # snapshot now
    )
    db.session.add(trip)
    db.session.commit()

    flash(f"Trip #{trip.id} created as draft.", "success")
    return redirect(url_for("trips.trip_detail", trip_id=trip.id))
```

---

### 4. Dispatch trip

```
POST /trips/<int:trip_id>/dispatch
```

**Rules:**
- Trip must be in `draft` status
- Re-validate vehicle and driver at dispatch time (status may have changed since draft was created)
- On success: vehicle → `on_trip`, driver → `on_trip`, trip → `dispatched`
- All three DB changes happen in one `db.session.commit()` — atomic

```python
@trips_bp.route("/<int:trip_id>/dispatch", methods=["POST"])
def dispatch_trip(trip_id):
    from datetime import date
    trip    = Trip.query.get_or_404(trip_id)
    vehicle = trip.vehicle
    driver  = trip.driver

    # Guard: only draft trips can be dispatched
    if trip.status != TripStatus.DRAFT:
        flash(f"Trip #{trip.id} cannot be dispatched — it is already {trip.status}.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    # Re-validate vehicle
    if vehicle.status != VehicleStatus.AVAILABLE:
        flash(f"'{vehicle.name}' is no longer available (status: {vehicle.status}). Edit the trip first.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    # Re-validate driver
    if driver.status != DriverStatus.AVAILABLE:
        flash(f"'{driver.name}' is no longer available (status: {driver.status}). Edit the trip first.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    if driver.license_expiry < date.today():
        flash(f"'{driver.name}' license has expired. Cannot dispatch.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    # All good — atomic update
    trip.status        = TripStatus.DISPATCHED
    trip.dispatched_at = datetime.utcnow()
    trip.odometer_start = vehicle.odometer_km   # re-snapshot at dispatch

    vehicle.status     = VehicleStatus.ON_TRIP
    driver.status      = DriverStatus.ON_TRIP

    db.session.commit()

    flash(f"Trip #{trip.id} dispatched. {vehicle.name} and {driver.name} are now on trip.", "success")
    return redirect(url_for("trips.trip_detail", trip_id=trip_id))
```

---

### 5. Complete trip

```
POST /trips/<int:trip_id>/complete
```

**This route is called from the DRIVER's interface (`/my-trips`), not the dispatcher.**  
But it lives here in the trips module — `my_trips.py` can import and call the logic, or just redirect here.

**Form fields the driver submits:**

| Field | Required | Validation |
|---|---|---|
| `odometer_end` | Yes | Float, must be >= `trip.odometer_start` |
| `fuel_consumed_l` | Yes | Float, must be > 0 |

**On success (all atomic):**
1. `trip.status = completed`
2. `trip.completed_at = now`
3. `trip.odometer_end = value`
4. `trip.fuel_consumed_l = value`
5. `vehicle.odometer_km = odometer_end` ← odometer updates on vehicle permanently
6. `vehicle.status = available`
7. `driver.status = available`

```python
@trips_bp.route("/<int:trip_id>/complete", methods=["POST"])
def complete_trip(trip_id):
    trip    = Trip.query.get_or_404(trip_id)
    vehicle = trip.vehicle
    driver  = trip.driver

    if trip.status != TripStatus.DISPATCHED:
        flash(f"Trip #{trip.id} cannot be completed — it is {trip.status}.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    errors = {}

    try:
        odometer_end = float(request.form.get("odometer_end", 0))
    except ValueError:
        odometer_end = 0
        errors["odometer_end"] = "Enter a valid number."

    try:
        fuel_consumed = float(request.form.get("fuel_consumed_l", 0))
    except ValueError:
        fuel_consumed = 0
        errors["fuel_consumed_l"] = "Enter a valid number."

    if odometer_end < trip.odometer_start:
        errors["odometer_end"] = (
            f"Final odometer ({odometer_end} km) cannot be less than "
            f"start odometer ({trip.odometer_start} km)."
        )
    if fuel_consumed <= 0:
        errors["fuel_consumed_l"] = "Fuel consumed must be greater than 0."

    if errors:
        flash("Please fix the errors below.", "error")
        return render_template("trips/detail.html",
                               trip=trip,
                               errors=errors,
                               show_complete_modal=True)

    # Atomic update
    trip.status         = TripStatus.COMPLETED
    trip.completed_at   = datetime.utcnow()
    trip.odometer_end   = odometer_end
    trip.fuel_consumed_l = fuel_consumed

    vehicle.odometer_km = odometer_end      # permanent update
    vehicle.status      = VehicleStatus.AVAILABLE
    driver.status       = DriverStatus.AVAILABLE

    db.session.commit()

    flash(f"Trip #{trip.id} completed. {vehicle.name} and {driver.name} are now available.", "success")
    return redirect(url_for("trips.trip_detail", trip_id=trip_id))
```

---

### 6. Cancel trip

```
POST /trips/<int:trip_id>/cancel
```

**Rules:**
- Can cancel `draft` or `dispatched` trips only
- `completed` trips cannot be cancelled — ever
- On cancel from `dispatched`: vehicle → `available`, driver → `available`, safety score -5
- On cancel from `draft`: no status changes needed (vehicle and driver were never locked)

```python
@trips_bp.route("/<int:trip_id>/cancel", methods=["POST"])
def cancel_trip(trip_id):
    trip    = Trip.query.get_or_404(trip_id)
    vehicle = trip.vehicle
    driver  = trip.driver

    if trip.status == TripStatus.COMPLETED:
        flash(f"Trip #{trip.id} is already completed and cannot be cancelled.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    if trip.status == TripStatus.CANCELLED:
        flash(f"Trip #{trip.id} is already cancelled.", "warning")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    was_dispatched = trip.status == TripStatus.DISPATCHED

    trip.status = TripStatus.CANCELLED

    if was_dispatched:
        # Restore vehicle and driver
        vehicle.status = VehicleStatus.AVAILABLE
        driver.status  = DriverStatus.AVAILABLE
        # Safety score deduction
        driver.safety_score = max(0, driver.safety_score - 5)

    db.session.commit()

    msg = f"Trip #{trip.id} cancelled."
    if was_dispatched:
        msg += f" {driver.name} safety score: {driver.safety_score:.0f}/100."
    flash(msg, "success")
    return redirect(url_for("trips.list_trips"))
```

---

### 7. Trip detail page

```
GET /trips/<int:trip_id>
```

```python
@trips_bp.route("/<int:trip_id>", methods=["GET"])
def trip_detail(trip_id):
    trip = Trip.query.get_or_404(trip_id)
    return render_template("trips/detail.html",
                           trip=trip,
                           errors={},
                           show_complete_modal=False)
```

---

## My Trips module (driver's view)

**File:** `routes/my_trips.py`  
**URL prefix:** `/my-trips`  
**Access:** Driver role only

This is what the driver sees after logging in. They do not access `/trips` at all.

```python
# routes/my_trips.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from models import db, Driver, Trip, TripStatus

my_trips_bp = Blueprint("my_trips", __name__, template_folder="../templates/my_trips")

@my_trips_bp.route("/", methods=["GET"])
def my_trips():
    # Get driver profile linked to logged-in user
    driver = Driver.query.filter_by(user_id=current_user.id).first()

    if not driver:
        flash("No driver profile found for your account. Contact fleet manager.", "error")
        return redirect(url_for("auth.login"))

    # Active trip (should only ever be one)
    active_trip = Trip.query.filter_by(
        driver_id=driver.id,
        status=TripStatus.DISPATCHED
    ).first()

    # Past trips
    past_trips = Trip.query.filter(
        Trip.driver_id == driver.id,
        Trip.status.in_([TripStatus.COMPLETED, TripStatus.CANCELLED])
    ).order_by(Trip.completed_at.desc()).limit(10).all()

    return render_template("my_trips/dashboard.html",
                           driver=driver,
                           active_trip=active_trip,
                           past_trips=past_trips)


@my_trips_bp.route("/<int:trip_id>/complete", methods=["POST"])
def complete_my_trip(trip_id):
    # Verify this trip belongs to the logged-in driver
    driver = Driver.query.filter_by(user_id=current_user.id).first_or_404()
    trip   = Trip.query.filter_by(id=trip_id, driver_id=driver.id).first_or_404()

    # Reuse the same completion logic from trips_bp
    # Just redirect to that route — or copy the logic here
    return redirect(url_for("trips.complete_trip", trip_id=trip_id))
```

---

## What driver sees on their dashboard

One screen, two sections:

**Active trip card** (if they have a dispatched trip):
- Vehicle: `GJ05AB1234 — Van-05`
- Route: `Rajkot → Ahmedabad`
- Cargo: `450 kg`
- Planned distance: `220 km`
- Dispatched at: `Today, 9:15 AM`
- Button: **Complete Trip** → opens form to enter odometer + fuel

**Past trips table:**
- Date, route, distance, fuel efficiency, status badge

---

## Template variables reference

### `trips/list.html`

| Variable | Type | Description |
|---|---|---|
| `trips` | list of Trip | Filtered trip list |
| `filters` | dict | Current filter values |

### `trips/create.html`

| Variable | Type | Description |
|---|---|---|
| `available_vehicles` | list of Vehicle | Only `available` vehicles |
| `available_drivers` | list of Driver | Only `available` + valid license |
| `errors` | dict | Field-level errors |
| `form_data` | ImmutableMultiDict | Repopulate on failure |

### `trips/detail.html`

| Variable | Type | Description |
|---|---|---|
| `trip` | Trip | Full trip object with vehicle + driver via relationships |
| `errors` | dict | Errors from complete form |
| `show_complete_modal` | bool | Open completion modal on load |

### `my_trips/dashboard.html`

| Variable | Type | Description |
|---|---|---|
| `driver` | Driver | Logged-in driver's profile |
| `active_trip` | Trip or None | Their current dispatched trip |
| `past_trips` | list of Trip | Last 10 completed/cancelled |

---

## Business rules summary

| Rule | Where enforced |
|---|---|
| Retired / In Shop vehicles never in dropdown | `GET /trips/create` query |
| Suspended drivers never in dropdown | `GET /trips/create` query |
| Expired license drivers never in dropdown | `GET /trips/create` query |
| Cargo must not exceed max load | `POST /trips/create` |
| All validations re-run at dispatch | `POST /trips/<id>/dispatch` |
| Dispatch locks vehicle + driver atomically | `POST /trips/<id>/dispatch` |
| Complete unlocks vehicle + driver atomically | `POST /trips/<id>/complete` |
| Cancel from dispatched: -5 safety score | `POST /trips/<id>/cancel` |
| Completed trips cannot be cancelled | `POST /trips/<id>/cancel` |
| Driver only sees their own trips | `GET /my-trips` |

---

## Seed data

```python
from app import create_app
from models import db, Trip, TripStatus, Vehicle, Driver
from datetime import datetime

app = create_app()
with app.app_context():
    v1 = Vehicle.query.filter_by(registration_number="GJ05AB1234").first()
    d1 = Driver.query.filter_by(license_number="GJ0120230001").first()

    trips = [
        Trip(vehicle_id=v1.id, driver_id=d1.id,
             source="Rajkot", destination="Ahmedabad",
             cargo_weight_kg=450, planned_distance_km=220,
             status=TripStatus.DRAFT,
             odometer_start=v1.odometer_km),
    ]
    db.session.add_all(trips)
    db.session.commit()
    print("Seeded 1 trip.")
```

---

## Checklist for Anand

- [ ] Update `POST /drivers/create` to also create a `User` account (fleet manager sets temp password)
- [ ] Create `routes/trips.py` with all 7 routes
- [ ] Create `routes/my_trips.py` with driver dashboard + complete route
- [ ] Register both blueprints in `app.py`
- [ ] Create `templates/trips/` and `templates/my_trips/` folders
- [ ] Confirm `GET /trips/create` only shows available vehicles and valid-license drivers
- [ ] Test full lifecycle: create draft → dispatch → driver completes → both back to available
- [ ] Test cargo overload → blocked with specific error message
- [ ] Test cancel from dispatched → safety score deducted
- [ ] Test cancel from completed → blocked
- [ ] Confirm `vehicle.odometer_km` updates after trip completion
