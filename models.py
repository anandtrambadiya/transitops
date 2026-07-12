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
    DRIVER            = "driver"
    SAFETY_OFFICER    = "safety_officer"
    FINANCIAL_ANALYST = "financial_analyst"
    ALL = [FLEET_MANAGER, DRIVER, SAFETY_OFFICER, FINANCIAL_ANALYST]

class VehicleStatus:
    AVAILABLE = "available"
    ON_TRIP   = "on_trip"
    IN_SHOP   = "in_shop"
    RETIRED   = "retired"
    ALL = [AVAILABLE, ON_TRIP, IN_SHOP, RETIRED]
    # Only these statuses can be dispatched
    DISPATCHABLE = [AVAILABLE]

class VehicleType:
    VAN        = "van"
    TRUCK      = "truck"
    MINI_TRUCK = "mini_truck"
    TEMPO      = "tempo"
    ALL = [VAN, TRUCK, MINI_TRUCK, TEMPO]

class DriverStatus:
    AVAILABLE = "available"
    ON_TRIP   = "on_trip"
    OFF_DUTY  = "off_duty"
    SUSPENDED = "suspended"
    ALL = [AVAILABLE, ON_TRIP, OFF_DUTY, SUSPENDED]
    DISPATCHABLE = [AVAILABLE]

class TripStatus:
    DRAFT       = "draft"
    DISPATCHED  = "dispatched"
    COMPLETED   = "completed"
    CANCELLED   = "cancelled"
    ALL = [DRAFT, DISPATCHED, COMPLETED, CANCELLED]

class MaintenanceStatus:
    OPEN   = "open"
    CLOSED = "closed"
    ALL = [OPEN, CLOSED]

class MaintenanceType:
    OIL_CHANGE   = "oil_change"
    TYRE         = "tyre"
    BRAKE        = "brake"
    ENGINE       = "engine"
    AC           = "ac"
    ELECTRICAL   = "electrical"
    OVERHEAT     = "overheat_flag"  # auto-created by simulation
    OTHER        = "other"
    ALL = [OIL_CHANGE, TYRE, BRAKE, ENGINE, AC, ELECTRICAL, OVERHEAT, OTHER]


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
    name                = db.Column(db.String(120), nullable=False)   # e.g. "Van-05"
    model               = db.Column(db.String(120))                   # e.g. "Tata Ace"
    vehicle_type        = db.Column(db.String(30), nullable=False)    # VehicleType.*
    max_load_kg         = db.Column(db.Float, nullable=False)
    odometer_km         = db.Column(db.Float, default=0.0)
    acquisition_cost    = db.Column(db.Float, default=0.0)
    status              = db.Column(db.String(20), nullable=False, default=VehicleStatus.AVAILABLE)
    engine_temp         = db.Column(db.Float, default=90.0)           # °C; normal ~90
    region              = db.Column(db.String(60))                    # for dashboard filters
    created_at          = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at          = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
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
    def total_operational_cost(self) -> float:
        return self.total_fuel_cost + self.total_maintenance_cost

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
            "engine_temp":         self.engine_temp,
            "region":              self.region,
            "created_at":          self.created_at.isoformat(),
            "updated_at":          self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_costs:
            d["total_fuel_cost"]         = self.total_fuel_cost
            d["total_maintenance_cost"]  = self.total_maintenance_cost
            d["total_operational_cost"]  = self.total_operational_cost
        return d


class Driver(db.Model):
    __tablename__ = "drivers"

    id                 = db.Column(db.Integer, primary_key=True)
    name               = db.Column(db.String(120), nullable=False)    # e.g. "Alex"
    license_number     = db.Column(db.String(60), unique=True, nullable=False)
    license_category   = db.Column(db.String(10))                     # e.g. "LMV", "HMV"
    license_expiry     = db.Column(db.Date, nullable=False)
    contact_number     = db.Column(db.String(20))
    safety_score       = db.Column(db.Float, default=100.0)           # 0–100; starts at 100
    status             = db.Column(db.String(20), nullable=False, default=DriverStatus.AVAILABLE)
    created_at         = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at         = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    trips = db.relationship("Trip", back_populates="driver", lazy="dynamic")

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
    def license_expiry_days(self) -> int:
        """Negative = already expired."""
        return (self.license_expiry - date.today()).days

    def to_dict(self):
        return {
            "id":                   self.id,
            "name":                 self.name,
            "license_number":       self.license_number,
            "license_category":     self.license_category,
            "license_expiry":       self.license_expiry.isoformat(),
            "license_expiry_days":  self.license_expiry_days,
            "contact_number":       self.contact_number,
            "safety_score":         self.safety_score,
            "status":               self.status,
            "is_license_valid":     self.is_license_valid,
            "is_dispatchable":      self.is_dispatchable,
            "created_at":           self.created_at.isoformat(),
        }


class Trip(db.Model):
    __tablename__ = "trips"

    id             = db.Column(db.Integer, primary_key=True)
    vehicle_id     = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    driver_id      = db.Column(db.Integer, db.ForeignKey("drivers.id"), nullable=False)

    source         = db.Column(db.String(200), nullable=False)
    destination    = db.Column(db.String(200), nullable=False)

    # Lat/long for live map interpolation (stored at trip creation)
    source_lat     = db.Column(db.Float)
    source_lng     = db.Column(db.Float)
    dest_lat       = db.Column(db.Float)
    dest_lng       = db.Column(db.Float)

    cargo_weight_kg   = db.Column(db.Float, nullable=False)
    planned_distance_km = db.Column(db.Float, nullable=False)

    status         = db.Column(db.String(20), nullable=False, default=TripStatus.DRAFT)

    # Set at dispatch
    dispatched_at  = db.Column(db.DateTime)

    # Set at completion
    completed_at       = db.Column(db.DateTime)
    final_odometer_km  = db.Column(db.Float)
    fuel_consumed_l    = db.Column(db.Float)

    # Revenue (optional — used for ROI calc)
    revenue        = db.Column(db.Float, default=0.0)

    created_at     = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at     = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    vehicle = db.relationship("Vehicle", back_populates="trips")
    driver  = db.relationship("Driver",  back_populates="trips")

    @property
    def fuel_efficiency(self):
        """km/L — only available after completion."""
        if self.fuel_consumed_l and self.fuel_consumed_l > 0 and self.final_odometer_km:
            actual_km = self.final_odometer_km - (self.vehicle.odometer_km if self.vehicle else 0)
            distance = self.planned_distance_km  # fallback
            return round(distance / self.fuel_consumed_l, 2)
        return None

    def to_dict(self):
        return {
            "id":                   self.id,
            "vehicle_id":           self.vehicle_id,
            "driver_id":            self.driver_id,
            "vehicle_name":         self.vehicle.name if self.vehicle else None,
            "driver_name":          self.driver.name if self.driver else None,
            "source":               self.source,
            "destination":          self.destination,
            "source_lat":           self.source_lat,
            "source_lng":           self.source_lng,
            "dest_lat":             self.dest_lat,
            "dest_lng":             self.dest_lng,
            "cargo_weight_kg":      self.cargo_weight_kg,
            "planned_distance_km":  self.planned_distance_km,
            "status":               self.status,
            "dispatched_at":        self.dispatched_at.isoformat() if self.dispatched_at else None,
            "completed_at":         self.completed_at.isoformat() if self.completed_at else None,
            "final_odometer_km":    self.final_odometer_km,
            "fuel_consumed_l":      self.fuel_consumed_l,
            "revenue":              self.revenue,
            "fuel_efficiency":      self.fuel_efficiency,
            "created_at":           self.created_at.isoformat(),
        }


class MaintenanceLog(db.Model):
    __tablename__ = "maintenance_logs"

    id               = db.Column(db.Integer, primary_key=True)
    vehicle_id       = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    maintenance_type = db.Column(db.String(30), nullable=False)      # MaintenanceType.*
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
    trip_id    = db.Column(db.Integer, db.ForeignKey("trips.id"), nullable=True)  # optional link
    liters     = db.Column(db.Float, nullable=False)
    cost       = db.Column(db.Float, nullable=False)
    log_date   = db.Column(db.Date, default=date.today)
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
            "created_at": self.created_at.isoformat(),
        }


class Expense(db.Model):
    __tablename__ = "expenses"

    id           = db.Column(db.Integer, primary_key=True)
    vehicle_id   = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    trip_id      = db.Column(db.Integer, db.ForeignKey("trips.id"), nullable=True)
    category     = db.Column(db.String(60), nullable=False)   # e.g. "toll", "misc", "fine"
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
