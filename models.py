"""
models.py — MoveSync database models.

Replaces the hardcoded TEST_USERS dict with a real Users table. Run
`python app.py` once to create tables + seed the 5 test accounts
(see seed_test_users() in app.py).
"""
import uuid
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

VALID_ROLES = ['fleet_manager', 'dispatcher', 'safety_officer', 'financial_analyst', 'driver']
VALID_VEHICLE_TYPES = ['Van', 'Truck', 'Mini']
VALID_VEHICLE_STATUSES = ['Available', 'On Trip', 'In Shop', 'Retired']
VALID_DRIVER_STATUSES = ['Active', 'On Leave', 'Suspended']


def gen_id():
    return uuid.uuid4().hex[:8]


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.String(8), primary_key=True, default=gen_id)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False)
    # active | pending (awaiting admin approval) | locked (5 failed logins)
    status = db.Column(db.String(20), nullable=False, default="active")
    failed_attempts = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "id": self.id, "full_name": self.full_name, "email": self.email,
            "role": self.role, "status": self.status,
        }


class Vehicle(db.Model):
    __tablename__ = "vehicles"

    id = db.Column(db.String(8), primary_key=True, default=gen_id)
    reg_no = db.Column(db.String(30), unique=True, nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    capacity = db.Column(db.String(30), nullable=False)
    odometer = db.Column(db.Integer, nullable=False, default=0)
    acquisition_cost = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="Available")

    def to_dict(self):
        return {
            "id": self.id, "regNo": self.reg_no, "name": self.name, "type": self.type,
            "capacity": self.capacity, "odometer": self.odometer,
            "cost": self.acquisition_cost, "status": self.status,
        }


class Driver(db.Model):
    __tablename__ = "drivers"

    id = db.Column(db.String(8), primary_key=True, default=gen_id)
    name = db.Column(db.String(120), nullable=False)
    license_no = db.Column(db.String(40), unique=True, nullable=False, index=True)
    license_expiry = db.Column(db.Date, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    vehicle_id = db.Column(db.String(8), db.ForeignKey("vehicles.id"), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="Active")

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "license": self.license_no,
            "expiry": self.license_expiry.isoformat() if self.license_expiry else None,
            "phone": self.phone, "vehicle": self.vehicle_id, "status": self.status,
        }