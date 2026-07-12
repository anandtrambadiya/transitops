# Driver Module — Backend Specification

**Stack:** Flask + Jinja2 + SQLAlchemy  
**File to create:** `routes/drivers.py`  
**Register in `app.py` as:** `url_prefix="/drivers"`  
**Who can access what:**

| Role | What they can do |
|---|---|
| Fleet Manager | Full CRUD — add, edit, suspend, view all drivers |
| Dispatcher | Read only — view list to assign drivers to trips |
| Driver (user) | Cannot access `/drivers` at all — they have their own `/my-trips` section |

---

## Auth model for drivers — no public signup

Drivers do not sign up themselves. Fleet manager creates everything.

**Flow:**
1. Fleet manager opens **Driver Management → Add Driver**
2. Fills one form: name, license details, contact, temp password
3. Backend creates two records atomically — `User` (login) + `Driver` (profile)
4. Fleet manager shares the email/username and temp password with the real driver
5. Driver logs in and sees only `/my-trips`

No approval queue. No pending status. No public signup page.

**The two things "driver" means in this system:**

`Driver` (DB record) — the professional profile. License number, safety score, status. Gets assigned to trips.

`User` with `role="driver"` — the login account. Linked to the `Driver` record via `user_id`.

`POST /drivers/create` creates BOTH in one transaction. See implementation below.

---

## Model change needed before starting

Current `Driver` model in `models.py` has no link to `User`. Add this one field:

```python
class Driver(db.Model):
    __tablename__ = "drivers"

    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, unique=True)
    # nullable=True because fleet manager can add a driver record
    # without that driver having a login account yet.
    # unique=True because one user = one driver profile.

    name             = db.Column(db.String(120), nullable=False)
    license_number   = db.Column(db.String(60), unique=True, nullable=False)
    license_category = db.Column(db.String(10))
    license_expiry   = db.Column(db.Date, nullable=False)
    contact_number   = db.Column(db.String(20))
    safety_score     = db.Column(db.Float, default=100.0)
    status           = db.Column(db.String(20), nullable=False, default=DriverStatus.AVAILABLE)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at       = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    trips = db.relationship("Trip", back_populates="driver", lazy="dynamic")
    user  = db.relationship("User", backref=db.backref("driver_profile", uselist=False))

    @property
    def is_license_valid(self) -> bool:
        return self.license_expiry >= date.today()

    @property
    def is_dispatchable(self) -> bool:
        return (
            self.status in DriverStatus.DISPATCHABLE
            and self.is_license_valid
        )

    @property
    def days_until_license_expiry(self) -> int:
        return (self.license_expiry - date.today()).days

    @property
    def license_expiry_warning(self) -> str:
        """Returns warning level for UI badge."""
        days = self.days_until_license_expiry
        if days < 0:
            return "expired"
        elif days <= 30:
            return "critical"
        elif days <= 90:
            return "warning"
        return "ok"

    def to_dict(self):
        return {
            "id":               self.id,
            "user_id":          self.user_id,
            "name":             self.name,
            "license_number":   self.license_number,
            "license_category": self.license_category,
            "license_expiry":   self.license_expiry.isoformat(),
            "contact_number":   self.contact_number,
            "safety_score":     self.safety_score,
            "status":           self.status,
            "is_dispatchable":  self.is_dispatchable,
            "license_expiry_warning": self.license_expiry_warning,
            "days_until_expiry": self.days_until_license_expiry,
            "created_at":       self.created_at.isoformat(),
            "updated_at":       self.updated_at.isoformat() if self.updated_at else None,
        }
```

---

## File structure to create

```
transitops/
├── routes/
│   ├── vehicles.py        ← already documented
│   └── drivers.py         ← you build this
├── templates/
│   └── drivers/
│       ├── list.html       ← Blossom builds this
│       ├── _form.html      ← Blossom builds this (modal partial)
│       └── _detail.html    ← Blossom builds this (side panel partial)
```

---

## Blueprint setup

```python
# routes/drivers.py

from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, Driver, DriverStatus
from datetime import datetime, date

drivers_bp = Blueprint("drivers", __name__, template_folder="../templates/drivers")
```

Register in `app.py`:
```python
from routes.drivers import drivers_bp
app.register_blueprint(drivers_bp, url_prefix="/drivers")
```

---

## Routes

### 1. List all drivers

```
GET /drivers
```

**Query params (all optional):**

| Param | Type | Example | What it does |
|---|---|---|---|
| `q` | string | `Alex` | Search by name OR license number (case-insensitive) |
| `status` | string | `available` | Filter by status |
| `expiry` | string | `expiring` | `expiring` = expiry within 90 days. `expired` = already expired |

```python
@drivers_bp.route("/", methods=["GET"])
def list_drivers():
    query = Driver.query

    q      = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    expiry = request.args.get("expiry", "").strip()

    if q:
        query = query.filter(
            db.or_(
                Driver.name.ilike(f"%{q}%"),
                Driver.license_number.ilike(f"%{q}%")
            )
        )

    if status and status in DriverStatus.ALL:
        query = query.filter(Driver.status == status)

    if expiry == "expired":
        query = query.filter(Driver.license_expiry < date.today())
    elif expiry == "expiring":
        from datetime import timedelta
        query = query.filter(
            Driver.license_expiry >= date.today(),
            Driver.license_expiry <= date.today() + timedelta(days=90)
        )

    drivers = query.order_by(Driver.created_at.desc()).all()

    return render_template("drivers/list.html",
                           drivers=drivers,
                           filters={"q": q, "status": status, "expiry": expiry},
                           errors={},
                           show_modal=False,
                           edit_driver=None)
```

---

### 2. Create driver

```
POST /drivers/create
```

**Form fields:**

| Field | Required | Validation |
|---|---|---|
| `name` | Yes | 1–120 chars |
| `license_number` | Yes | Unique, 1–60 chars |
| `license_category` | No | Max 10 chars. Common values: LMV, HMV, HPMV, MGV |
| `license_expiry` | Yes | Valid date (YYYY-MM-DD), must not be in the past |
| `contact_number` | No | Max 20 chars |

**Safety score always starts at 100. Never accepted from form.**  
**Status always starts as `available`. Never accepted from form.**  
**This route creates BOTH a `User` login account AND a `Driver` profile in one transaction.**

**Extra form fields needed (beyond driver profile):**

| Field | Required | Notes |
|---|---|---|
| `email` | Yes | Used as login username. Must be unique in users table. |
| `temp_password` | Yes | Fleet manager sets this. Driver should change on first login. Min 8 chars. |

```python
@drivers_bp.route("/create", methods=["POST"])
def create_driver():
    from models import User, UserRole
    errors = {}

    name             = request.form.get("name", "").strip()
    email            = request.form.get("email", "").strip().lower()
    temp_password    = request.form.get("temp_password", "").strip()
    license_number   = request.form.get("license_number", "").strip().upper()
    license_category = request.form.get("license_category", "").strip().upper()
    contact_number   = request.form.get("contact_number", "").strip()

    expiry_str = request.form.get("license_expiry", "").strip()
    license_expiry = None
    try:
        license_expiry = date.fromisoformat(expiry_str)
    except ValueError:
        errors["license_expiry"] = "Enter a valid date."

    # Validate
    if not name:
        errors["name"] = "Driver name is required."

    if not email or "@" not in email:
        errors["email"] = "Enter a valid email address."
    elif User.query.filter_by(email=email).first():
        errors["email"] = f"Email '{email}' is already registered."

    if not temp_password or len(temp_password) < 8:
        errors["temp_password"] = "Password must be at least 8 characters."

    if not license_number:
        errors["license_number"] = "License number is required."
    elif Driver.query.filter_by(license_number=license_number).first():
        errors["license_number"] = f"License number '{license_number}' already exists."

    if errors:
        flash("Please fix the errors below.", "error")
        return render_template("drivers/list.html",
                               drivers=Driver.query.order_by(Driver.created_at.desc()).all(),
                               errors=errors,
                               form_data=request.form,
                               show_modal=True,
                               edit_driver=None,
                               filters={})

    # Create User login account
    user = User(
        name      = name,
        email     = email,
        role      = UserRole.DRIVER,
        is_active = True,
    )
    user.set_password(temp_password)
    db.session.add(user)
    db.session.flush()   # get user.id before committing

    # Create Driver profile linked to that user
    driver = Driver(
        user_id          = user.id,
        name             = name,
        license_number   = license_number,
        license_category = license_category or None,
        license_expiry   = license_expiry,
        contact_number   = contact_number or None,
        safety_score     = 100.0,
        status           = DriverStatus.AVAILABLE,
    )
    db.session.add(driver)
    db.session.commit()

    flash(
        f"Driver '{driver.name}' added. Login: {email} | Temp password: {temp_password} — share with driver.",
        "success"
    )
    return redirect(url_for("drivers.list_drivers"))
```

---

### 3. Edit driver

```
GET  /drivers/<int:driver_id>/edit
POST /drivers/<int:driver_id>/edit
```

**Editable fields:**
- `name`, `license_number`, `license_category`, `license_expiry`, `contact_number`

**NOT editable through this route:**
- `safety_score` — auto-managed by trip completion and system rules
- `status` — only changed by trip dispatch/complete and suspend action
- `user_id` — linked separately

```python
@drivers_bp.route("/<int:driver_id>/edit", methods=["GET", "POST"])
def edit_driver(driver_id):
    driver = Driver.query.get_or_404(driver_id)

    if request.method == "GET":
        return render_template("drivers/list.html",
                               drivers=Driver.query.order_by(Driver.created_at.desc()).all(),
                               edit_driver=driver,
                               show_modal=True,
                               errors={},
                               filters={})

    errors = {}
    name             = request.form.get("name", "").strip()
    license_number   = request.form.get("license_number", "").strip().upper()
    license_category = request.form.get("license_category", "").strip().upper()
    contact_number   = request.form.get("contact_number", "").strip()

    expiry_str = request.form.get("license_expiry", "").strip()
    license_expiry = None
    try:
        license_expiry = date.fromisoformat(expiry_str)
    except ValueError:
        errors["license_expiry"] = "Enter a valid date."

    if not name:
        errors["name"] = "Driver name is required."

    if not license_number:
        errors["license_number"] = "License number is required."
    else:
        # Check uniqueness but exclude current driver
        existing = Driver.query.filter(
            Driver.license_number == license_number,
            Driver.id != driver_id
        ).first()
        if existing:
            errors["license_number"] = f"License number '{license_number}' already belongs to another driver."

    if errors:
        flash("Please fix the errors below.", "error")
        return render_template("drivers/list.html",
                               drivers=Driver.query.order_by(Driver.created_at.desc()).all(),
                               edit_driver=driver,
                               errors=errors,
                               form_data=request.form,
                               show_modal=True,
                               filters={})

    driver.name             = name
    driver.license_number   = license_number
    driver.license_category = license_category or None
    driver.license_expiry   = license_expiry
    driver.contact_number   = contact_number or None
    driver.updated_at       = datetime.utcnow()

    db.session.commit()

    flash(f"Driver '{driver.name}' updated.", "success")
    return redirect(url_for("drivers.list_drivers"))
```

---

### 4. Suspend / Unsuspend driver

```
POST /drivers/<int:driver_id>/suspend
POST /drivers/<int:driver_id>/unsuspend
```

**Rules for suspend:**
- Cannot suspend a driver who is currently `on_trip`
- Sets status to `suspended`
- Suspended drivers will not appear in trip dispatch dropdowns

**Rules for unsuspend:**
- Sets status back to `available`
- Does not restore safety score

```python
@drivers_bp.route("/<int:driver_id>/suspend", methods=["POST"])
def suspend_driver(driver_id):
    driver = Driver.query.get_or_404(driver_id)

    if driver.status == DriverStatus.ON_TRIP:
        flash(f"Cannot suspend '{driver.name}' — they are currently on a trip.", "error")
        return redirect(url_for("drivers.list_drivers"))

    if driver.status == DriverStatus.SUSPENDED:
        flash(f"'{driver.name}' is already suspended.", "warning")
        return redirect(url_for("drivers.list_drivers"))

    driver.status     = DriverStatus.SUSPENDED
    driver.updated_at = datetime.utcnow()
    db.session.commit()

    flash(f"Driver '{driver.name}' has been suspended.", "success")
    return redirect(url_for("drivers.list_drivers"))


@drivers_bp.route("/<int:driver_id>/unsuspend", methods=["POST"])
def unsuspend_driver(driver_id):
    driver = Driver.query.get_or_404(driver_id)

    if driver.status != DriverStatus.SUSPENDED:
        flash(f"'{driver.name}' is not suspended.", "warning")
        return redirect(url_for("drivers.list_drivers"))

    driver.status     = DriverStatus.AVAILABLE
    driver.updated_at = datetime.utcnow()
    db.session.commit()

    flash(f"Driver '{driver.name}' is now active again.", "success")
    return redirect(url_for("drivers.list_drivers"))
```

---

### 5. Driver detail (partial for side panel)

```
GET /drivers/<int:driver_id>/detail
```

Returns HTML partial loaded into side panel. Includes recent trip history and full profile.

```python
@drivers_bp.route("/<int:driver_id>/detail", methods=["GET"])
def driver_detail(driver_id):
    driver = Driver.query.get_or_404(driver_id)
    recent_trips = (driver.trips
                    .order_by(db.desc("created_at"))
                    .limit(5).all())

    return render_template("drivers/_detail.html",
                           driver=driver,
                           recent_trips=recent_trips)
```

---

## Safety score rules

Safety score starts at 100 and only goes down. It is **never edited manually** — only adjusted automatically by these events. Anand implements the deduction inside the relevant route (trips module), not here.

| Event | Deduction | Where it happens |
|---|---|---|
| Trip cancelled after dispatch | -5 | `POST /trips/<id>/cancel` |
| Trip completed late (beyond planned time) | -3 | `POST /trips/<id>/complete` |
| Driver suspended manually | No score change | `POST /drivers/<id>/suspend` |

Score floor is 0 — never goes negative. Apply like this:
```python
driver.safety_score = max(0, driver.safety_score - 5)
```

---

## Driver status transition rules

| Trigger | From | To | Route responsible |
|---|---|---|---|
| Driver created | — | `available` | `POST /drivers/create` |
| Trip dispatched | `available` | `on_trip` | `POST /trips/<id>/dispatch` |
| Trip completed | `on_trip` | `available` | `POST /trips/<id>/complete` |
| Trip cancelled | `on_trip` | `available` | `POST /trips/<id>/cancel` |
| Fleet manager suspends | `available` or `off_duty` | `suspended` | `POST /drivers/<id>/suspend` |
| Fleet manager unsuspends | `suspended` | `available` | `POST /drivers/<id>/unsuspend` |
| Driver marks self off duty | `available` | `off_duty` | `POST /my-trips/go-offline` ← future module |

**Dispatch validation** (enforced in trips module, not here):
```python
# In POST /trips/<id>/dispatch — before assigning driver
if not driver.is_dispatchable:
    if driver.status != DriverStatus.AVAILABLE:
        error = f"{driver.name} is currently {driver.status}."
    elif not driver.is_license_valid:
        error = f"{driver.name}'s license expired on {driver.license_expiry}."
```

---

## Template variables reference

### `drivers/list.html`

| Variable | Type | Description |
|---|---|---|
| `drivers` | list of Driver | All drivers after filters applied |
| `filters` | dict | Current filter values `{q, status, expiry}` |
| `errors` | dict | Field-level errors. Empty `{}` if none |
| `form_data` | ImmutableMultiDict | `request.form` on validation failure |
| `show_modal` | bool | `True` to open modal on page load |
| `edit_driver` | Driver or None | Set when editing, `None` when adding |

### `drivers/_detail.html`

| Variable | Type | Description |
|---|---|---|
| `driver` | Driver | Full driver object with all properties |
| `recent_trips` | list of Trip | Last 5 trips for this driver |

---

## Driver's own experience — My Trips module

This is a separate module (`routes/my_trips.py`) to be built later. Brief spec here so Anand knows what's coming.

```
GET  /my-trips              → driver sees their assigned trips (status: dispatched only)
POST /my-trips/<id>/start   → driver marks trip as started (within time window)
POST /my-trips/<id>/complete → driver enters final odometer + fuel, marks done
POST /my-trips/go-offline   → driver marks themselves as off duty
```

**How "my trips" works:**

When a driver logs in, the backend does:
```python
# Get the Driver record linked to this logged-in user
driver_profile = Driver.query.filter_by(user_id=current_user.id).first()

# Get their active trip
my_trips = Trip.query.filter_by(
    driver_id=driver_profile.id,
    status=TripStatus.DISPATCHED
).all()
```

**Trip detail the driver sees:**
- Source and destination
- Cargo weight
- Planned distance
- Vehicle registration number and name
- Dispatcher name (who created the trip)

**What driver enters on completion:**
- Final odometer reading (`odometer_end`)
- Fuel consumed in litres (`fuel_consumed_l`)

The backend then:
1. Sets `trip.status = completed`
2. Sets `trip.completed_at = now`
3. Sets `trip.odometer_end = value entered`
4. Updates `vehicle.odometer_km = odometer_end`
5. Sets `vehicle.status = available`
6. Sets `driver.status = available`
7. Calculates `actual_distance_km = odometer_end - odometer_start`
8. Calculates `fuel_efficiency = actual_distance_km / fuel_consumed_l`

---

## Seed data

```python
from app import create_app
from models import db, Driver, DriverStatus
from datetime import date

app = create_app()
with app.app_context():
    drivers = [
        Driver(name="Alex Kumar", license_number="GJ0120230001",
               license_category="LMV", license_expiry=date(2027, 6, 30),
               contact_number="9876543210", safety_score=100.0,
               status=DriverStatus.AVAILABLE),

        Driver(name="Ravi Shah", license_number="GJ0120220045",
               license_category="HMV", license_expiry=date(2026, 9, 15),
               contact_number="9876500001", safety_score=88.0,
               status=DriverStatus.ON_TRIP),

        Driver(name="Suresh Patel", license_number="GJ0120210099",
               license_category="HMV", license_expiry=date(2025, 3, 10),
               contact_number="9876500002", safety_score=72.0,
               status=DriverStatus.AVAILABLE),
               # license_expiry is in the past — is_dispatchable = False

        Driver(name="Kiran Mehta", license_number="GJ0120230088",
               license_category="LMV", license_expiry=date(2028, 1, 1),
               contact_number="9876500003", safety_score=95.0,
               status=DriverStatus.SUSPENDED),
    ]
    db.session.add_all(drivers)
    db.session.commit()
    print("Seeded 4 drivers.")
```

---

## Checklist for Anand

- [ ] Add `user_id` FK to `Driver` model in `models.py`
- [ ] Add `user` relationship and `days_until_license_expiry`, `license_expiry_warning` properties
- [ ] Create `routes/drivers.py` with all 5 routes
- [ ] `POST /drivers/create` must create BOTH `User` + `Driver` in one `db.session.commit()`
- [ ] Register blueprint in `app.py`
- [ ] Create `templates/drivers/` folder (empty HTMLs, Blossom fills)
- [ ] Run seed script, confirm 4 drivers in DB
- [ ] Test `GET /drivers` returns list
- [ ] Test `POST /drivers/create` — confirm both User and Driver records created in DB
- [ ] Test `POST /drivers/create` with duplicate email → error on email field
- [ ] Test `POST /drivers/create` with duplicate license number → error on license field
- [ ] Test `POST /drivers/<id>/suspend` on `on_trip` driver → blocked
- [ ] Test `GET /drivers/<id>/detail` → returns partial
- [ ] Confirm `is_dispatchable` returns `False` for Suresh (expired license)
- [ ] Confirm created driver can log in with the temp password
