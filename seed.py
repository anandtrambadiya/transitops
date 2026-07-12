"""
MoveSync — Seed Script
Run: python seed.py
Populates DB with test users, vehicles, drivers, trips, maintenance, fuel, expenses.
Default password for all users: password123
"""

from datetime import datetime, date, timedelta
from app import create_app
from models import (
    db, User, Vehicle, Driver, Trip, MaintenanceLog, FuelLog, Expense,
    UserRole, VehicleStatus, VehicleType, DriverStatus, TripStatus,
    MaintenanceStatus, MaintenanceType,
)


def seed():
    app = create_app()
    with app.app_context():
        db.drop_all()
        db.create_all()
        print("🗑  Dropped and recreated all tables.")

        # ── Users ──────────────────────────────────────────────────────────────
        users = [
            User(name="Priya Sharma",  email="fleet@test.com",    role=UserRole.FLEET_MANAGER),
            User(name="Ravi Dispatch", email="dispatch@test.com", role=UserRole.DISPATCHER),
            User(name="Sana Safety",   email="safety@test.com",   role=UserRole.SAFETY_OFFICER),
            User(name="Meera Finance", email="finance@test.com",  role=UserRole.FINANCIAL_ANALYST),
            User(name="Alex Kumar",    email="alex@test.com",     role=UserRole.DRIVER),
        ]
        for u in users:
            u.set_password("password123")
        db.session.add_all(users)
        db.session.flush()
        print(f"✅ {len(users)} users seeded.")

        # get driver user for FK
        alex_user = next(u for u in users if u.role == UserRole.DRIVER)

        # ── Vehicles ───────────────────────────────────────────────────────────
        vehicles = [
            Vehicle(
                registration_number="VAN-05",
                name="Van-05",
                model="Tata Ace Gold",
                vehicle_type=VehicleType.VAN,
                max_load_kg=500.0,
                odometer_km=12400.0,
                acquisition_cost=650000.0,
                status=VehicleStatus.AVAILABLE,
                region="North",
            ),
            Vehicle(
                registration_number="TRK-12",
                name="Truck-12",
                model="Ashok Leyland Dost",
                vehicle_type=VehicleType.TRUCK,
                max_load_kg=2000.0,
                odometer_km=34200.0,
                acquisition_cost=1200000.0,
                status=VehicleStatus.ON_TRIP,
                region="South",
            ),
            Vehicle(
                registration_number="MT-08",
                name="MiniTruck-08",
                model="Mahindra Jeeto",
                vehicle_type=VehicleType.MINI_TRUCK,
                max_load_kg=750.0,
                odometer_km=8900.0,
                acquisition_cost=520000.0,
                status=VehicleStatus.IN_SHOP,
                region="East",
            ),
            Vehicle(
                registration_number="VAN-02",
                name="Van-02",
                model="Maruti Super Carry",
                vehicle_type=VehicleType.VAN,
                max_load_kg=600.0,
                odometer_km=22100.0,
                acquisition_cost=580000.0,
                status=VehicleStatus.ON_TRIP,
                region="West",
            ),
            Vehicle(
                registration_number="TMP-03",
                name="Tempo-03",
                model="Force Traveller",
                vehicle_type=VehicleType.TEMPO,
                max_load_kg=1200.0,
                odometer_km=45000.0,
                acquisition_cost=900000.0,
                status=VehicleStatus.RETIRED,
                region="North",
            ),
            Vehicle(
                registration_number="TRK-07",
                name="Truck-07",
                model="Eicher Pro 2049",
                vehicle_type=VehicleType.TRUCK,
                max_load_kg=3500.0,
                odometer_km=67800.0,
                acquisition_cost=1800000.0,
                status=VehicleStatus.AVAILABLE,
                region="South",
            ),
        ]
        db.session.add_all(vehicles)
        db.session.flush()
        v = {veh.name: veh for veh in vehicles}
        print(f"✅ {len(vehicles)} vehicles seeded.")

        # ── Drivers ────────────────────────────────────────────────────────────
        today = date.today()
        drivers = [
            Driver(
                user_id=alex_user.id,
                name="Alex Kumar",
                license_number="DL-MH-20250101",
                license_category="LMV",
                license_expiry=today + timedelta(days=365),
                contact_number="9876543210",
                safety_score=97.0,
                status=DriverStatus.ON_TRIP,
            ),
            Driver(
                name="Suresh Pillai",
                license_number="DL-KA-20231512",
                license_category="HMV",
                license_expiry=today + timedelta(days=200),
                contact_number="9123456780",
                safety_score=88.5,
                status=DriverStatus.ON_TRIP,
            ),
            Driver(
                name="Renu Joshi",
                license_number="DL-GJ-20220801",
                license_category="LMV",
                license_expiry=today - timedelta(days=3),   # expired
                contact_number="9988776655",
                safety_score=75.0,
                status=DriverStatus.AVAILABLE,
            ),
            Driver(
                name="Manish Tiwari",
                license_number="DL-UP-20240610",
                license_category="HMV",
                license_expiry=today + timedelta(days=45),  # expiring soon
                contact_number="9001122334",
                safety_score=82.0,
                status=DriverStatus.OFF_DUTY,
            ),
            Driver(
                name="Fatima Shaikh",
                license_number="DL-MH-20241201",
                license_category="LMV",
                license_expiry=today + timedelta(days=500),
                contact_number="9876001234",
                safety_score=55.0,
                status=DriverStatus.SUSPENDED,
            ),
        ]
        db.session.add_all(drivers)
        db.session.flush()
        d = {drv.name: drv for drv in drivers}
        print(f"✅ {len(drivers)} drivers seeded.")

        # ── Trips ──────────────────────────────────────────────────────────────
        trips = [
            # Alex's completed trip (shows in past deliveries)
            Trip(
                vehicle_id=v["Van-05"].id,
                driver_id=d["Alex Kumar"].id,
                source="Mumbai Warehouse",
                destination="Pune Distribution Centre",
                cargo_weight_kg=450.0,
                planned_distance_km=148.0,
                status=TripStatus.COMPLETED,
                dispatched_at=datetime.utcnow() - timedelta(hours=5),
                completed_at=datetime.utcnow() - timedelta(hours=1),
                odometer_start=12400.0,
                odometer_end=12548.0,
                fuel_consumed_l=18.5,
                revenue=12000.0,
            ),
            # Suresh's active trip
            Trip(
                vehicle_id=v["Truck-12"].id,
                driver_id=d["Suresh Pillai"].id,
                source="Chennai Port",
                destination="Bangalore Depot",
                cargo_weight_kg=1800.0,
                planned_distance_km=346.0,
                status=TripStatus.DISPATCHED,
                dispatched_at=datetime.utcnow() - timedelta(hours=2),
                odometer_start=34200.0,
                revenue=28000.0,
            ),
            # Alex's ACTIVE (dispatched) trip — this is what the driver portal shows
            Trip(
                vehicle_id=v["Van-02"].id,
                driver_id=d["Alex Kumar"].id,
                source="Delhi NCR Hub",
                destination="Agra Warehouse",
                cargo_weight_kg=300.0,
                planned_distance_km=200.0,
                status=TripStatus.DISPATCHED,
                dispatched_at=datetime.utcnow() - timedelta(minutes=30),
                odometer_start=v["Van-02"].odometer_km,
                revenue=8500.0,
            ),
            Trip(
                vehicle_id=v["Truck-07"].id,
                driver_id=d["Manish Tiwari"].id,
                source="Surat Textile Park",
                destination="Ahmedabad Hub",
                cargo_weight_kg=2000.0,
                planned_distance_km=265.0,
                status=TripStatus.CANCELLED,
                dispatched_at=datetime.utcnow() - timedelta(days=1),
            ),
        ]
        db.session.add_all(trips)
        db.session.flush()
        print(f"✅ {len(trips)} trips seeded.")

        # ── Maintenance Logs ───────────────────────────────────────────────────
        maint = [
            MaintenanceLog(
                vehicle_id=v["Van-05"].id,
                maintenance_type=MaintenanceType.OIL_CHANGE,
                description="Routine oil change after Mumbai-Pune trip",
                cost=3500.0,
                status=MaintenanceStatus.OPEN,
                opened_at=datetime.utcnow() - timedelta(hours=30),
            ),
            MaintenanceLog(
                vehicle_id=v["MiniTruck-08"].id,
                maintenance_type=MaintenanceType.BRAKE,
                description="Brake pad replacement",
                cost=6200.0,
                status=MaintenanceStatus.OPEN,
                opened_at=datetime.utcnow() - timedelta(days=2),
            ),
            MaintenanceLog(
                vehicle_id=v["Truck-07"].id,
                maintenance_type=MaintenanceType.ENGINE,
                description="Engine tune-up",
                cost=15000.0,
                status=MaintenanceStatus.CLOSED,
                opened_at=datetime.utcnow() - timedelta(days=10),
                closed_at=datetime.utcnow() - timedelta(days=8),
            ),
        ]
        db.session.add_all(maint)
        db.session.flush()
        print(f"✅ {len(maint)} maintenance logs seeded.")

        # ── Fuel Logs ──────────────────────────────────────────────────────────
        fuel = [
            FuelLog(vehicle_id=v["Van-05"].id,   trip_id=trips[0].id, liters=18.5, cost=2590.0, log_date=today - timedelta(days=1)),
            FuelLog(vehicle_id=v["Truck-12"].id,                       liters=60.0, cost=8400.0, log_date=today),
            FuelLog(vehicle_id=v["Van-02"].id,                         liters=22.0, cost=3080.0, log_date=today - timedelta(days=3)),
            FuelLog(vehicle_id=v["Truck-07"].id,                       liters=45.0, cost=6300.0, log_date=today - timedelta(days=5)),
        ]
        db.session.add_all(fuel)
        db.session.flush()
        print(f"✅ {len(fuel)} fuel logs seeded.")

        # ── Expenses ───────────────────────────────────────────────────────────
        expenses = [
            Expense(vehicle_id=v["Van-05"].id,   trip_id=trips[0].id, category="toll",    amount=280.0,  description="Mumbai-Pune Expressway toll",  expense_date=today - timedelta(days=1)),
            Expense(vehicle_id=v["Truck-12"].id, trip_id=trips[1].id, category="toll",    amount=450.0,  description="NH-44 toll charges",            expense_date=today),
            Expense(vehicle_id=v["Truck-07"].id,                       category="parking", amount=1200.0, description="Parking charges at depot",      expense_date=today - timedelta(days=2)),
        ]
        db.session.add_all(expenses)
        db.session.commit()
        print(f"✅ {len(expenses)} expenses seeded.")

        print("\n🎉 Seed complete!")
        print(f"   Users:            {User.query.count()}")
        print(f"   Vehicles:         {Vehicle.query.count()}")
        print(f"   Drivers:          {Driver.query.count()}")
        print(f"   Trips:            {Trip.query.count()}")
        print(f"   Maintenance logs: {MaintenanceLog.query.count()}")
        print(f"   Fuel logs:        {FuelLog.query.count()}")
        print(f"   Expenses:         {Expense.query.count()}")
        print("\n   Login credentials:")
        print("   fleet@test.com    / password123  → Fleet Manager")
        print("   dispatch@test.com / password123  → Dispatcher")
        print("   safety@test.com   / password123  → Safety Officer")
        print("   finance@test.com  / password123  → Financial Analyst")
        print("   alex@test.com     / password123  → Driver")


if __name__ == "__main__":
    seed()