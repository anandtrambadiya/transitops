"""
TransitOps — SQLAlchemy Models
DB: SQLite (dev) | ORM: Flask-SQLAlchemy
Tables: User, Vehicle, Driver, Trip, MaintenanceLog, FuelLog, Expense
"""

from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# ─── Enums (stored as plain strings — SQLite has no native ENUM) ───────────

class UserRole:
    FLEET_MANAGER     = "fleet_manager"
    DISPATCHER        = "dispatcher"
    DRIVER            = "driver"
    SAFETY_OFFICER    = "safety_officer"
    FINANCIAL_ANALYST = "financial_analyst"
    ALL = [FLEET_MANAGER, DISPATCHER, DRIVER, SAFETY_OFFICER, FINANCIAL_ANALYST]

class VehicleStatus:
    AVAILABLE = "available"
    ON_TRIP   = "on_trip"
    IN_SHOP   = "in_shop"
    RETIRED   = "retired"
    ALL = [AVAILABLE, ON_TRIP, IN_SHOP, RETIRED]
    DISPATCHABLE = [AVAILABLE]

class VehicleType:
    VAN        = "van"
    TRUCK      = "truck"
    MINI_TRUCK = "mini_truck"
    TEMPO      = "tempo"
    ALL = [VAN, TRUCK, MINI_TRUCK, TEMPO]
    LABELS = {VAN: "Van", TRUCK: "Truck", MINI_TRUCK: "Mini Truck", TEMPO: "Tempo"}

class DriverStatus:
    AVAILABLE = "available"
    ON_TRIP   = "on_trip"
    OFF_DUTY  = "off_duty"
    SUSPENDED = "suspended"
    ALL = [AVAILABLE, ON_TRIP, OFF_DUTY, SUSPENDED]
    DISPATCHABLE = [AVAILABLE]

class TripStatus:
    DRAFT      = "draft"
    DISPATCHED = "dispatched"
    COMPLETED  = "completed"
    CANCELLED  = "cancelled"
    ALL = [DRAFT, DISPATCHED, COMPLETED, CANCELLED]

class MaintenanceStatus:
    OPEN   = "open"
    CLOSED = "closed"
    ALL = [OPEN, CLOSED]

class MaintenanceType:
    OIL_CHANGE = "oil_change"
    TYRE       = "tyre"
    BRAKE      = "brake"
    ENGINE     = "engine"
    AC         = "ac"
    ELECTRICAL = "electrical"
    OTHER      = "other"
    ALL = [OIL_CHANGE, TYRE, BRAKE, ENGINE, AC, ELECTRICAL, OTHER]
    LABELS = {
        OIL_CHANGE: "Oil Change", TYRE: "Tyre", BRAKE: "Brake",
        ENGINE: "Engine", AC: "AC", ELECTRICAL: "Electrical", OTHER: "Other"
    }


# ─── Models ────────────────────────────────────────────────────────────────

class User(db.Model):
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    name          = db.Column(db.String(120), nullable=False)
    email         = db.Column(db.String(200), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role          = db.Column(db.String(30), nullable=False, default=UserRole.DRIVER)
    is_active     = db.Column(db.Boolean, default=True)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id":         self.id,
            "name":       self.name,
            "email":      self.email,
            "role":       self.role,
            "is_active":  self.is_active,
            "created_at": self.created_at.isoformat(),
        }


class Vehicle(db.Model):
    __tablename__ = "vehicles"

    id                  = db.Column(db.Integer, primary_key=True)
    registration_number = db.Column(db.String(30), unique=True, nullable=False)
    name                = db.Column(db.String(120), nullable=False)
    model               = db.Column(db.String(120))
    vehicle_type        = db.Column(db.String(30), nullable=False)
    max_load_kg         = db.Column(db.Float, nullable=False)
    odometer_km         = db.Column(db.Float, default=0.0)
    acquisition_cost    = db.Column(db.Float, default=0.0)
    status              = db.Column(db.String(20), nullable=False, default=VehicleStatus.AVAILABLE)
    region              = db.Column(db.String(60))
    created_at          = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at          = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    trips            = db.relationship("Trip",           back_populates="vehicle", lazy="dynamic")
    maintenance_logs = db.relationship("MaintenanceLog", back_populates="vehicle", lazy="dynamic")
    fuel_logs        = db.relationship("FuelLog",        back_populates="vehicle", lazy="dynamic")
    expenses         = db.relationship("Expense",        back_populates="vehicle", lazy="dynamic")

    @property
    def is_dispatchable(self) -> bool:
        return self.status in VehicleStatus.DISPATCHABLE

    @property
    def total_fuel_cost(self) -> float:
        return sum(f.cost for f in self.fuel_logs)

    @property
    def total_maintenance_cost(self) -> float:
        return sum(m.cost for m in self.maintenance_logs if m.cost)

    @property
    def total_expense_cost(self) -> float:
        return sum(e.amount for e in self.expenses)

    @property
    def total_operational_cost(self) -> float:
        return self.total_fuel_cost + self.total_maintenance_cost + self.total_expense_cost

    @property
    def total_revenue(self) -> float:
        return sum(t.revenue or 0 for t in self.trips if t.status == TripStatus.COMPLETED)

    @property
    def roi(self) -> float:
        if self.acquisition_cost and self.acquisition_cost > 0:
            return round((self.total_revenue - self.total_operational_cost) / self.acquisition_cost * 100, 2)
        return 0.0

    @property
    def total_distance_km(self) -> float:
        return sum(
            t.actual_distance_km for t in self.trips
            if t.status == TripStatus.COMPLETED and t.actual_distance_km
        )

    @property
    def total_fuel_liters(self) -> float:
        return sum(f.liters for f in self.fuel_logs)

    @property
    def fuel_efficiency(self) -> float:
        if self.total_fuel_liters > 0:
            return round(self.total_distance_km / self.total_fuel_liters, 2)
        return 0.0

    def to_dict(self, include_costs=False):
        d = {
            "id":                  self.id,
            "registration_number": self.registration_number,
            "name":                self.name,
            "model":               self.model,
            "vehicle_type":        self.vehicle_type,
            "max_load_kg":         self.max_load_kg,
            "odometer_km":         self.odometer_km,
            "acquisition_cost":    self.acquisition_cost,
            "status":              self.status,
            "region":              self.region,
            "created_at":          self.created_at.isoformat(),
            "updated_at":          self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_costs:
            d["total_fuel_cost"]        = self.total_fuel_cost
            d["total_maintenance_cost"] = self.total_maintenance_cost
            d["total_operational_cost"] = self.total_operational_cost
            d["total_revenue"]          = self.total_revenue
            d["roi"]                    = self.roi
        return d


class Driver(db.Model):
    __tablename__ = "drivers"

    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, unique=True)
    name             = db.Column(db.String(120), nullable=False)
    license_number   = db.Column(db.String(60), unique=True, nullable=False)
    license_category = db.Column(db.String(10))
    license_expiry   = db.Column(db.Date, nullable=False)
    contact_number   = db.Column(db.String(20))
    safety_score     = db.Column(db.Float, default=100.0)
    status           = db.Column(db.String(20), nullable=False, default=DriverStatus.AVAILABLE)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at       = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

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
        days = self.days_until_license_expiry
        if days < 0:   return "expired"
        if days <= 30: return "critical"
        if days <= 90: return "warning"
        return "ok"

    @property
    def safety_badge(self) -> str:
        s = self.safety_score
        if s >= 90: return "excellent"
        if s >= 75: return "good"
        if s >= 60: return "needs_attention"
        if s >= 40: return "high_risk"
        return "unsafe"

    def to_dict(self):
        return {
            "id":                  self.id,
            "user_id":             self.user_id,
            "name":                self.name,
            "license_number":      self.license_number,
            "license_category":    self.license_category,
            "license_expiry":      self.license_expiry.isoformat(),
            "contact_number":      self.contact_number,
            "safety_score":        self.safety_score,
            "status":              self.status,
            "is_dispatchable":     self.is_dispatchable,
            "license_expiry_warning": self.license_expiry_warning,
            "days_until_expiry":   self.days_until_license_expiry,
            "created_at":          self.created_at.isoformat(),
            "updated_at":          self.updated_at.isoformat() if self.updated_at else None,
        }


class Trip(db.Model):
    __tablename__ = "trips"

    id             = db.Column(db.Integer, primary_key=True)
    vehicle_id     = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    driver_id      = db.Column(db.Integer, db.ForeignKey("drivers.id"), nullable=False)
    created_by     = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    source         = db.Column(db.String(200), nullable=False)
    destination    = db.Column(db.String(200), nullable=False)
    cargo_weight_kg     = db.Column(db.Float, nullable=False)
    planned_distance_km = db.Column(db.Float, nullable=False)
    status         = db.Column(db.String(20), nullable=False, default=TripStatus.DRAFT)

    dispatched_at  = db.Column(db.DateTime)
    completed_at   = db.Column(db.DateTime)
    odometer_start = db.Column(db.Float)
    odometer_end   = db.Column(db.Float)
    fuel_consumed_l = db.Column(db.Float)
    revenue        = db.Column(db.Float, default=0.0)

    created_at     = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at     = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    vehicle    = db.relationship("Vehicle", back_populates="trips")
    driver     = db.relationship("Driver",  back_populates="trips")
    creator    = db.relationship("User", foreign_keys=[created_by])
    fuel_logs  = db.relationship("FuelLog",  backref="trip", lazy="dynamic")
    trip_expenses = db.relationship("Expense", backref="trip", lazy="dynamic")

    @property
    def actual_distance_km(self):
        if self.odometer_end is not None and self.odometer_start is not None:
            return round(self.odometer_end - self.odometer_start, 2)
        return None

    @property
    def fuel_efficiency(self):
        if self.actual_distance_km and self.fuel_consumed_l and self.fuel_consumed_l > 0:
            return round(self.actual_distance_km / self.fuel_consumed_l, 2)
        return None

    def to_dict(self):
        return {
            "id":                  self.id,
            "vehicle_id":          self.vehicle_id,
            "driver_id":           self.driver_id,
            "vehicle_name":        self.vehicle.name if self.vehicle else None,
            "driver_name":         self.driver.name if self.driver else None,
            "source":              self.source,
            "destination":         self.destination,
            "cargo_weight_kg":     self.cargo_weight_kg,
            "planned_distance_km": self.planned_distance_km,
            "status":              self.status,
            "dispatched_at":       self.dispatched_at.isoformat() if self.dispatched_at else None,
            "completed_at":        self.completed_at.isoformat() if self.completed_at else None,
            "odometer_start":      self.odometer_start,
            "odometer_end":        self.odometer_end,
            "actual_distance_km":  self.actual_distance_km,
            "fuel_consumed_l":     self.fuel_consumed_l,
            "revenue":             self.revenue,
            "fuel_efficiency":     self.fuel_efficiency,
            "created_at":          self.created_at.isoformat(),
        }


class MaintenanceLog(db.Model):
    __tablename__ = "maintenance_logs"

    id               = db.Column(db.Integer, primary_key=True)
    vehicle_id       = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    maintenance_type = db.Column(db.String(30), nullable=False)
    description      = db.Column(db.Text)
    cost             = db.Column(db.Float, default=0.0)
    status           = db.Column(db.String(20), nullable=False, default=MaintenanceStatus.OPEN)
    opened_at        = db.Column(db.DateTime, default=datetime.utcnow)
    closed_at        = db.Column(db.DateTime)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    vehicle = db.relationship("Vehicle", back_populates="maintenance_logs")

    def to_dict(self):
        return {
            "id":               self.id,
            "vehicle_id":       self.vehicle_id,
            "vehicle_name":     self.vehicle.name if self.vehicle else None,
            "maintenance_type": self.maintenance_type,
            "description":      self.description,
            "cost":             self.cost,
            "status":           self.status,
            "opened_at":        self.opened_at.isoformat(),
            "closed_at":        self.closed_at.isoformat() if self.closed_at else None,
        }


class FuelLog(db.Model):
    __tablename__ = "fuel_logs"

    id         = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    trip_id    = db.Column(db.Integer, db.ForeignKey("trips.id"), nullable=True)
    liters     = db.Column(db.Float, nullable=False)
    cost       = db.Column(db.Float, nullable=False)
    log_date   = db.Column(db.Date, default=date.today)
    notes      = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    vehicle = db.relationship("Vehicle", back_populates="fuel_logs")

    def to_dict(self):
        return {
            "id":         self.id,
            "vehicle_id": self.vehicle_id,
            "trip_id":    self.trip_id,
            "liters":     self.liters,
            "cost":       self.cost,
            "log_date":   self.log_date.isoformat(),
            "notes":      self.notes,
            "created_at": self.created_at.isoformat(),
        }


class Expense(db.Model):
    __tablename__ = "expenses"

    id           = db.Column(db.Integer, primary_key=True)
    vehicle_id   = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    trip_id      = db.Column(db.Integer, db.ForeignKey("trips.id"), nullable=True)
    category     = db.Column(db.String(60), nullable=False)
    amount       = db.Column(db.Float, nullable=False)
    description  = db.Column(db.Text)
    expense_date = db.Column(db.Date, default=date.today)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    vehicle = db.relationship("Vehicle", back_populates="expenses")

    def to_dict(self):
        return {
            "id":           self.id,
            "vehicle_id":   self.vehicle_id,
            "trip_id":      self.trip_id,
            "category":     self.category,
            "amount":       self.amount,
            "description":  self.description,
            "expense_date": self.expense_date.isoformat(),
            "created_at":   self.created_at.isoformat(),
        }