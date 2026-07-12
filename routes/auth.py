from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, flash
from models import db, User, Vehicle, Driver, Trip, MaintenanceLog, VehicleStatus, DriverStatus, TripStatus
from permissions import login_required, current_role, current_user_id, current_user_name
from datetime import date, timedelta

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("auth.dashboard"))

    if request.method == "POST":
        data     = request.get_json(silent=True) or {}
        email    = data.get("email", "").strip().lower()
        password = data.get("password", "")

        user = User.query.filter_by(email=email).first()

        if not user:
            return jsonify({"success": False, "message": "Invalid email or password."})
        if not user.is_active:
            return jsonify({"success": False, "message": "Your account is inactive. Contact an administrator."})
        if not user.check_password(password):
            return jsonify({"success": False, "message": "Invalid email or password."})

        session["user_id"]   = user.id
        session["role"]      = user.role
        session["user_name"] = user.name
        session["user_email"] = user.email

        # Driver goes to their own page
        if user.role == "driver":
            return jsonify({"success": True, "redirect": url_for("my_trips.my_trips")})

        return jsonify({"success": True, "redirect": url_for("auth.dashboard")})

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/dashboard")
@login_required
def dashboard():
    role = current_role()

    # KPI counts
    total_vehicles   = Vehicle.query.count()
    available_v      = Vehicle.query.filter_by(status=VehicleStatus.AVAILABLE).count()
    on_trip_v        = Vehicle.query.filter_by(status=VehicleStatus.ON_TRIP).count()
    in_shop_v        = Vehicle.query.filter_by(status=VehicleStatus.IN_SHOP).count()
    retired_v        = Vehicle.query.filter_by(status=VehicleStatus.RETIRED).count()

    total_drivers    = Driver.query.count()
    available_d      = Driver.query.filter_by(status=DriverStatus.AVAILABLE).count()
    on_trip_d        = Driver.query.filter_by(status=DriverStatus.ON_TRIP).count()
    suspended_d      = Driver.query.filter_by(status=DriverStatus.SUSPENDED).count()

    active_trips     = Trip.query.filter_by(status=TripStatus.DISPATCHED).count()
    pending_trips    = Trip.query.filter_by(status=TripStatus.DRAFT).count()
    completed_trips  = Trip.query.filter_by(status=TripStatus.COMPLETED).count()
    total_trips      = Trip.query.count()

    fleet_utilization = round((on_trip_v / total_vehicles * 100) if total_vehicles > 0 else 0, 1)

    # Expiring licenses (within 90 days)
    expiring_licenses = Driver.query.filter(
        Driver.license_expiry >= date.today(),
        Driver.license_expiry <= date.today() + timedelta(days=90)
    ).count()
    expired_licenses = Driver.query.filter(Driver.license_expiry < date.today()).count()

    # Open maintenance
    open_maintenance = MaintenanceLog.query.filter_by(status="open").count()

    # Recent trips
    recent_trips = Trip.query.order_by(Trip.created_at.desc()).limit(6).all()

    # Recent vehicles for at-a-glance
    recent_vehicles = Vehicle.query.order_by(Vehicle.created_at.desc()).limit(5).all()

    return render_template("dashboard.html",
        active_page="dashboard",
        role=role,
        user_name=current_user_name(),
        total_vehicles=total_vehicles,
        available_vehicles=available_v,
        on_trip_vehicles=on_trip_v,
        in_shop_vehicles=in_shop_v,
        retired_vehicles=retired_v,
        total_drivers=total_drivers,
        available_drivers=available_d,
        on_trip_drivers=on_trip_d,
        suspended_drivers=suspended_d,
        active_trips=active_trips,
        pending_trips=pending_trips,
        completed_trips=completed_trips,
        total_trips=total_trips,
        fleet_utilization=fleet_utilization,
        expiring_licenses=expiring_licenses,
        expired_licenses=expired_licenses,
        open_maintenance=open_maintenance,
        recent_trips=recent_trips,
        recent_vehicles=recent_vehicles,
    )


# Lock/request-access stubs kept for JS compatibility
@auth_bp.route("/lock-account", methods=["POST"])
def lock_account():
    return jsonify({"success": True})

@auth_bp.route("/request-access", methods=["POST"])
def request_access():
    return jsonify({"success": False, "message": "Self-registration is disabled. Contact your fleet manager."})