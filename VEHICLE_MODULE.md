# Vehicle Module — Backend Specification

**Stack:** Flask + Jinja2 + SQLAlchemy  
**File to create:** `routes/vehicles.py`  
**Register in `app.py` as:** `url_prefix="/vehicles"`  
**Who can access:** Fleet Manager (all actions) · Dispatcher (read + view list only)

---

## File structure to create

```
transitops/
├── routes/
│   └── vehicles.py        ← you build this
├── templates/
│   └── vehicles/
│       ├── list.html       ← Blossom builds this
│       ├── _form.html      ← Blossom builds this (modal partial)
│       └── _detail.html    ← Blossom builds this (detail partial)
├── models.py              ← already done, don't touch
└── app.py                 ← register blueprint here
```

---

## Blueprint setup

```python
# routes/vehicles.py

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from models import db, Vehicle, VehicleStatus, VehicleType
from datetime import datetime

vehicles_bp = Blueprint("vehicles", __name__, template_folder="../templates/vehicles")
```

Register in `app.py`:
```python
from routes.vehicles import vehicles_bp
app.register_blueprint(vehicles_bp, url_prefix="/vehicles")
```

---

## Routes

### 1. List all vehicles

```
GET /vehicles
```

**Query params (all optional):**

| Param | Type | Example | What it does |
|---|---|---|---|
| `q` | string | `Van-05` | Search by name OR registration number (case-insensitive) |
| `status` | string | `available` | Filter by status. Valid: `available`, `on_trip`, `in_shop`, `retired` |
| `type` | string | `van` | Filter by vehicle type. Valid: `van`, `truck`, `mini_truck`, `tempo` |
| `region` | string | `North` | Filter by region (case-insensitive) |

**Logic:**
```python
@vehicles_bp.route("/", methods=["GET"])
def list_vehicles():
    query = Vehicle.query

    q      = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    vtype  = request.args.get("type", "").strip()
    region = request.args.get("region", "").strip()

    if q:
        query = query.filter(
            db.or_(
                Vehicle.name.ilike(f"%{q}%"),
                Vehicle.registration_number.ilike(f"%{q}%")
            )
        )
    if status and status in VehicleStatus.ALL:
        query = query.filter(Vehicle.status == status)
    if vtype and vtype in VehicleType.ALL:
        query = query.filter(Vehicle.vehicle_type == vtype)
    if region:
        query = query.filter(Vehicle.region.ilike(f"%{region}%"))

    vehicles = query.order_by(Vehicle.created_at.desc()).all()

    return render_template("vehicles/list.html", vehicles=vehicles,
                           filters={"q": q, "status": status, "type": vtype, "region": region})
```

---

### 2. Create vehicle

```
POST /vehicles/create
```

**Form fields:**

| Field | Required | Validation |
|---|---|---|
| `registration_number` | Yes | Unique, 3–30 chars, alphanumeric + hyphen |
| `name` | Yes | 1–120 chars |
| `model` | No | Max 120 chars |
| `vehicle_type` | Yes | Must be in `VehicleType.ALL` |
| `max_load_kg` | Yes | Float, must be > 0 |
| `odometer_km` | No | Float, must be >= 0, defaults to 0 |
| `acquisition_cost` | No | Float, must be >= 0, defaults to 0 |
| `region` | No | Max 60 chars |

**Status is NEVER accepted from the form. Always set to `available` on create.**

**Logic:**
```python
@vehicles_bp.route("/create", methods=["POST"])
def create_vehicle():
    errors = {}

    reg_no = request.form.get("registration_number", "").strip().upper()
    name   = request.form.get("name", "").strip()
    model  = request.form.get("model", "").strip()
    vtype  = request.form.get("vehicle_type", "").strip()
    region = request.form.get("region", "").strip()

    try:
        max_load = float(request.form.get("max_load_kg", 0))
    except ValueError:
        max_load = 0

    try:
        odometer = float(request.form.get("odometer_km", 0))
    except ValueError:
        odometer = 0

    try:
        acq_cost = float(request.form.get("acquisition_cost", 0))
    except ValueError:
        acq_cost = 0

    # Validate
    if not reg_no or len(reg_no) < 3:
        errors["registration_number"] = "Registration number must be at least 3 characters."
    elif Vehicle.query.filter_by(registration_number=reg_no).first():
        errors["registration_number"] = f"Registration number '{reg_no}' is already registered."

    if not name:
        errors["name"] = "Vehicle name is required."

    if vtype not in VehicleType.ALL:
        errors["vehicle_type"] = "Select a valid vehicle type."

    if max_load <= 0:
        errors["max_load_kg"] = "Max load must be greater than 0."

    if odometer < 0:
        errors["odometer_km"] = "Odometer cannot be negative."

    if acq_cost < 0:
        errors["acquisition_cost"] = "Acquisition cost cannot be negative."

    if errors:
        # Return errors to template — Blossom will display them inline
        flash("Please fix the errors below.", "error")
        return render_template("vehicles/list.html",
                               vehicles=Vehicle.query.order_by(Vehicle.created_at.desc()).all(),
                               errors=errors,
                               form_data=request.form,
                               show_modal=True,
                               filters={})

    vehicle = Vehicle(
        registration_number = reg_no,
        name                = name,
        model               = model or None,
        vehicle_type        = vtype,
        max_load_kg         = max_load,
        odometer_km         = odometer,
        acquisition_cost    = acq_cost,
        region              = region or None,
        status              = VehicleStatus.AVAILABLE,  # always
    )
    db.session.add(vehicle)
    db.session.commit()

    flash(f"Vehicle '{vehicle.name}' added successfully.", "success")
    return redirect(url_for("vehicles.list_vehicles"))
```

---

### 3. Edit vehicle

```
GET  /vehicles/<int:vehicle_id>/edit   → renders form populated with existing data
POST /vehicles/<int:vehicle_id>/edit   → saves changes
```

**Editable fields only:**
- `name`, `model`, `vehicle_type`, `max_load_kg`, `odometer_km`, `acquisition_cost`, `region`

**NOT editable through this route:**
- `registration_number` — permanent identifier, never changes
- `status` — only changes through trips and maintenance actions

**Logic:**
```python
@vehicles_bp.route("/<int:vehicle_id>/edit", methods=["GET", "POST"])
def edit_vehicle(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)

    if request.method == "GET":
        return render_template("vehicles/list.html",
                               vehicles=Vehicle.query.order_by(Vehicle.created_at.desc()).all(),
                               edit_vehicle=vehicle,
                               show_modal=True,
                               errors={},
                               filters={})

    errors = {}
    name   = request.form.get("name", "").strip()
    model  = request.form.get("model", "").strip()
    vtype  = request.form.get("vehicle_type", "").strip()
    region = request.form.get("region", "").strip()

    try:
        max_load = float(request.form.get("max_load_kg", 0))
    except ValueError:
        max_load = 0

    try:
        odometer = float(request.form.get("odometer_km", 0))
    except ValueError:
        odometer = 0

    try:
        acq_cost = float(request.form.get("acquisition_cost", 0))
    except ValueError:
        acq_cost = 0

    if not name:
        errors["name"] = "Vehicle name is required."
    if vtype not in VehicleType.ALL:
        errors["vehicle_type"] = "Select a valid vehicle type."
    if max_load <= 0:
        errors["max_load_kg"] = "Max load must be greater than 0."
    if odometer < 0:
        errors["odometer_km"] = "Odometer cannot be negative."
    if acq_cost < 0:
        errors["acquisition_cost"] = "Acquisition cost cannot be negative."

    if errors:
        flash("Please fix the errors below.", "error")
        return render_template("vehicles/list.html",
                               vehicles=Vehicle.query.order_by(Vehicle.created_at.desc()).all(),
                               edit_vehicle=vehicle,
                               errors=errors,
                               form_data=request.form,
                               show_modal=True,
                               filters={})

    vehicle.name             = name
    vehicle.model            = model or None
    vehicle.vehicle_type     = vtype
    vehicle.max_load_kg      = max_load
    vehicle.odometer_km      = odometer
    vehicle.acquisition_cost = acq_cost
    vehicle.region           = region or None
    vehicle.updated_at       = datetime.utcnow()

    db.session.commit()

    flash(f"Vehicle '{vehicle.name}' updated successfully.", "success")
    return redirect(url_for("vehicles.list_vehicles"))
```

---

### 4. Retire vehicle

```
POST /vehicles/<int:vehicle_id>/retire
```

**Rules:**
- Only Fleet Manager can do this
- If vehicle is `on_trip` → block with error, do not retire
- If vehicle is already `retired` → block (idempotent protection)
- Sets status to `retired`, does NOT delete the record

```python
@vehicles_bp.route("/<int:vehicle_id>/retire", methods=["POST"])
def retire_vehicle(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)

    if vehicle.status == VehicleStatus.ON_TRIP:
        flash(f"Cannot retire '{vehicle.name}' — it is currently on a trip.", "error")
        return redirect(url_for("vehicles.list_vehicles"))

    if vehicle.status == VehicleStatus.RETIRED:
        flash(f"'{vehicle.name}' is already retired.", "warning")
        return redirect(url_for("vehicles.list_vehicles"))

    vehicle.status     = VehicleStatus.RETIRED
    vehicle.updated_at = datetime.utcnow()
    db.session.commit()

    flash(f"Vehicle '{vehicle.name}' has been retired.", "success")
    return redirect(url_for("vehicles.list_vehicles"))
```

---

### 5. Vehicle detail (partial for side panel)

```
GET /vehicles/<int:vehicle_id>/detail
```

Returns an HTML partial (`_detail.html`) loaded into the side panel via AJAX or htmx.  
Passes `vehicle.to_dict(include_costs=True)` data plus recent maintenance logs.

```python
@vehicles_bp.route("/<int:vehicle_id>/detail", methods=["GET"])
def vehicle_detail(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    recent_maintenance = (vehicle.maintenance_logs
                          .order_by(db.desc("created_at"))
                          .limit(5).all())

    return render_template("vehicles/_detail.html",
                           vehicle=vehicle,
                           recent_maintenance=recent_maintenance)
```

---

## Status transition rules (for reference — enforced by OTHER modules)

This table shows what changes vehicle status. The vehicle routes themselves only handle create, edit, and retire. All other transitions are side effects of trip and maintenance routes.

| Trigger | From | To | Route responsible |
|---|---|---|---|
| Vehicle created | — | `available` | `POST /vehicles/create` |
| Trip dispatched | `available` | `on_trip` | `POST /trips/<id>/dispatch` |
| Trip completed | `on_trip` | `available` | `POST /trips/<id>/complete` |
| Trip cancelled | `on_trip` | `available` | `POST /trips/<id>/cancel` |
| Maintenance opened | `available` | `in_shop` | `POST /maintenance/create` |
| Maintenance closed | `in_shop` | `available` | `POST /maintenance/<id>/close` |
| Fleet manager retires | `available` or `in_shop` | `retired` | `POST /vehicles/<id>/retire` |

**`retired` is permanent. No route ever moves a vehicle out of retired.**

---

## Template variables reference

What each template receives:

### `vehicles/list.html`

| Variable | Type | Description |
|---|---|---|
| `vehicles` | list of Vehicle | All vehicles after filters applied |
| `filters` | dict | Current filter values `{q, status, type, region}` — to keep inputs populated |
| `errors` | dict | Field-level errors `{field_name: message}` — empty `{}` if no errors |
| `form_data` | ImmutableMultiDict | `request.form` on validation failure — to repopulate form fields |
| `show_modal` | bool | `True` to open the add/edit modal on page load |
| `edit_vehicle` | Vehicle or None | If set, modal is in edit mode with this vehicle's data |

### `vehicles/_detail.html`

| Variable | Type | Description |
|---|---|---|
| `vehicle` | Vehicle | Full vehicle object (costs computable via `.total_fuel_cost` etc.) |
| `recent_maintenance` | list of MaintenanceLog | Last 5 records for this vehicle |

---

## Error response conventions

All errors use `flash()` for page-level messages and `errors` dict for field-level inline errors.

| Situation | HTTP | Behaviour |
|---|---|---|
| Validation failed on create/edit | 200 | Re-render list page with `show_modal=True`, `errors` dict passed |
| Vehicle not found | 404 | `get_or_404()` handles automatically |
| Retire blocked (on trip) | 200 | `flash()` error, redirect to list |
| Reg number clash | 200 | Re-render with `errors["registration_number"]` |

---

## Seed data (for testing before UI is done)

Add this to a `seed.py` or run in Flask shell:

```python
from app import create_app
from models import db, Vehicle, VehicleStatus, VehicleType

app = create_app()
with app.app_context():
    vehicles = [
        Vehicle(registration_number="GJ05AB1234", name="Van-05",
                model="Tata Ace", vehicle_type=VehicleType.VAN,
                max_load_kg=500, odometer_km=12400,
                acquisition_cost=450000, status=VehicleStatus.AVAILABLE, region="North"),

        Vehicle(registration_number="GJ05CD5678", name="Truck-02",
                model="Ashok Leyland", vehicle_type=VehicleType.TRUCK,
                max_load_kg=5000, odometer_km=54200,
                acquisition_cost=1800000, status=VehicleStatus.ON_TRIP, region="South"),

        Vehicle(registration_number="GJ05EF9012", name="Tempo-01",
                model="Mahindra Supro", vehicle_type=VehicleType.TEMPO,
                max_load_kg=750, odometer_km=8900,
                acquisition_cost=320000, status=VehicleStatus.IN_SHOP, region="West"),

        Vehicle(registration_number="GJ05GH3456", name="Mini-03",
                model="Tata Intra", vehicle_type=VehicleType.MINI_TRUCK,
                max_load_kg=1200, odometer_km=31000,
                acquisition_cost=680000, status=VehicleStatus.RETIRED, region="North"),
    ]
    db.session.add_all(vehicles)
    db.session.commit()
    print("Seeded 4 vehicles.")
```

---

## Checklist for Anand

- [ ] Create `routes/` folder
- [ ] Create `routes/__init__.py` (empty)
- [ ] Create `routes/vehicles.py` with all 5 routes above
- [ ] Register blueprint in `app.py`
- [ ] Create `templates/vehicles/` folder (empty HTMLs for now, Blossom fills them)
- [ ] Run seed script, confirm 4 vehicles appear in DB
- [ ] Test `GET /vehicles` returns list
- [ ] Test `POST /vehicles/create` with valid data → redirects, vehicle in DB
- [ ] Test `POST /vehicles/create` with duplicate reg number → error shown
- [ ] Test `POST /vehicles/<id>/retire` on `on_trip` vehicle → blocked with message
- [ ] Test `GET /vehicles/<id>/detail` → returns partial without error
