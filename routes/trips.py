from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db, Trip, Vehicle, Driver, TripStatus, VehicleStatus, DriverStatus
from permissions import login_required, require_role, current_role, current_user_id, current_user_name
from datetime import datetime, date

trips_bp = Blueprint("trips", __name__)


@trips_bp.route("/")
@require_role("trips")
def list_trips():
    status     = request.args.get("status", "").strip()
    vehicle_id = request.args.get("vehicle_id", "").strip()
    driver_id  = request.args.get("driver_id", "").strip()
    q          = request.args.get("q", "").strip()

    query = Trip.query
    if status and status in TripStatus.ALL:
        query = query.filter(Trip.status == status)
    if vehicle_id.isdigit():
        query = query.filter(Trip.vehicle_id == int(vehicle_id))
    if driver_id.isdigit():
        query = query.filter(Trip.driver_id == int(driver_id))
    if q:
        query = query.filter(
            db.or_(Trip.source.ilike(f"%{q}%"), Trip.destination.ilike(f"%{q}%"))
        )

    trips = query.order_by(Trip.created_at.desc()).all()
    all_vehicles = Vehicle.query.order_by(Vehicle.name).all()
    all_drivers  = Driver.query.order_by(Driver.name).all()

    return render_template("trips/list.html",
        active_page="trips",
        role=current_role(),
        user_name=current_user_name(),
        trips=trips,
        filters={"status": status, "q": q, "vehicle_id": vehicle_id, "driver_id": driver_id},
        all_vehicles=all_vehicles,
        all_drivers=all_drivers,
        TripStatus=TripStatus,
    )


@trips_bp.route("/create", methods=["GET"])
@require_role("fleet_manager", "dispatcher")
def create_trip_form():
    available_vehicles = Vehicle.query.filter_by(
        status=VehicleStatus.AVAILABLE
    ).order_by(Vehicle.name).all()

    available_drivers = Driver.query.filter(
        Driver.status == DriverStatus.AVAILABLE,
        Driver.license_expiry >= date.today()
    ).order_by(Driver.name).all()

    return render_template("trips/create.html",
        active_page="trips",
        role=current_role(),
        user_name=current_user_name(),
        available_vehicles=available_vehicles,
        available_drivers=available_drivers,
        errors={},
        form_data={},
    )


@trips_bp.route("/create", methods=["POST"])
@require_role("fleet_manager", "dispatcher")
def create_trip():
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
    try:
        revenue = float(request.form.get("revenue", 0) or 0)
    except ValueError:
        revenue = 0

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

    vehicle = None
    if not vehicle_id.isdigit():
        errors["vehicle_id"] = "Select a vehicle."
    else:
        vehicle = Vehicle.query.get(int(vehicle_id))
        if not vehicle:
            errors["vehicle_id"] = "Vehicle not found."
        elif vehicle.status != VehicleStatus.AVAILABLE:
            errors["vehicle_id"] = f"{vehicle.name} is not available (status: {vehicle.status})."
        elif cargo_weight > 0 and cargo_weight > vehicle.max_load_kg:
            errors["cargo_weight_kg"] = (
                f"Cargo {cargo_weight} kg exceeds {vehicle.name}'s max load of {vehicle.max_load_kg} kg."
            )

    driver = None
    if not driver_id.isdigit():
        errors["driver_id"] = "Select a driver."
    else:
        driver = Driver.query.get(int(driver_id))
        if not driver:
            errors["driver_id"] = "Driver not found."
        elif driver.status != DriverStatus.AVAILABLE:
            errors["driver_id"] = f"{driver.name} is not available (status: {driver.status})."
        elif not driver.is_license_valid:
            errors["driver_id"] = f"{driver.name}'s license expired on {driver.license_expiry}."

    if errors:
        flash("Please fix the errors below.", "error")
        available_vehicles = Vehicle.query.filter_by(status=VehicleStatus.AVAILABLE).order_by(Vehicle.name).all()
        available_drivers  = Driver.query.filter(
            Driver.status == DriverStatus.AVAILABLE, Driver.license_expiry >= date.today()
        ).order_by(Driver.name).all()
        return render_template("trips/create.html",
            active_page="trips", role=current_role(), user_name=current_user_name(),
            available_vehicles=available_vehicles, available_drivers=available_drivers,
            errors=errors, form_data=request.form)

    trip = Trip(
        vehicle_id=vehicle.id, driver_id=driver.id,
        source=source, destination=destination,
        cargo_weight_kg=cargo_weight, planned_distance_km=planned_dist,
        revenue=revenue,
        status=TripStatus.DRAFT,
        created_by=current_user_id(),
    )
    db.session.add(trip)
    db.session.commit()

    flash(f"Trip #{trip.id} created as draft.", "success")
    return redirect(url_for("trips.trip_detail", trip_id=trip.id))


@trips_bp.route("/<int:trip_id>")
@require_role("trips")
def trip_detail(trip_id):
    trip = Trip.query.get_or_404(trip_id)
    return render_template("trips/_detail.html",
        active_page="trips",
        role=current_role(),
        user_name=current_user_name(),
        trip=trip,
        errors={},
        show_complete_modal=False,
        TripStatus=TripStatus,
    )


@trips_bp.route("/<int:trip_id>/dispatch", methods=["POST"])
@require_role("fleet_manager", "dispatcher")
def dispatch_trip(trip_id):
    trip    = Trip.query.get_or_404(trip_id)
    vehicle = trip.vehicle
    driver  = trip.driver

    if trip.status != TripStatus.DRAFT:
        flash(f"Trip #{trip.id} cannot be dispatched — status is '{trip.status}'.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    # Re-validate everything at dispatch time
    if vehicle.status != VehicleStatus.AVAILABLE:
        flash(f"Vehicle '{vehicle.name}' is no longer available (status: {vehicle.status}).", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    if not driver.is_dispatchable:
        if driver.status != DriverStatus.AVAILABLE:
            flash(f"Driver '{driver.name}' is no longer available (status: {driver.status}).", "error")
        else:
            flash(f"Driver '{driver.name}'s license expired on {driver.license_expiry}.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    if trip.cargo_weight_kg > vehicle.max_load_kg:
        flash(f"Cargo {trip.cargo_weight_kg} kg exceeds {vehicle.name}'s capacity {vehicle.max_load_kg} kg.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    # Dispatch
    trip.status        = TripStatus.DISPATCHED
    trip.dispatched_at = datetime.utcnow()
    trip.odometer_start = vehicle.odometer_km

    vehicle.status = VehicleStatus.ON_TRIP
    driver.status  = DriverStatus.ON_TRIP

    db.session.commit()

    flash(f"Trip #{trip.id} dispatched. {vehicle.name} and {driver.name} are now on trip.", "success")
    return redirect(url_for("trips.trip_detail", trip_id=trip_id))


@trips_bp.route("/<int:trip_id>/complete", methods=["POST"])
@require_role("fleet_manager", "dispatcher")
def complete_trip(trip_id):
    trip    = Trip.query.get_or_404(trip_id)
    vehicle = trip.vehicle
    driver  = trip.driver

    if trip.status != TripStatus.DISPATCHED:
        flash(f"Trip #{trip.id} cannot be completed — status is '{trip.status}'.", "error")
        return redirect(url_for("trips.trip_detail", trip_id=trip_id))

    errors = {}
    try:
        odometer_end = float(request.form.get("odometer_end", 0))
    except ValueError:
        odometer_end = 0
    try:
        fuel_consumed = float(request.form.get("fuel_consumed_l", 0))
    except ValueError:
        fuel_consumed = 0

    if odometer_end <= 0:
        errors["odometer_end"] = "Final odometer reading is required."
    elif trip.odometer_start and odometer_end < trip.odometer_start:
        errors["odometer_end"] = f"Final odometer ({odometer_end}) cannot be less than start ({trip.odometer_start})."
    if fuel_consumed <= 0:
        errors["fuel_consumed_l"] = "Fuel consumed must be greater than 0."

    if errors:
        flash("Please fix the errors below.", "error")
        return render_template("trips/_detail.html",
            active_page="trips", role=current_role(), user_name=current_user_name(),
            trip=trip, errors=errors, show_complete_modal=True, TripStatus=TripStatus)

    trip.status          = TripStatus.COMPLETED
    trip.completed_at    = datetime.utcnow()
    trip.odometer_end    = odometer_end
    trip.fuel_consumed_l = fuel_consumed

    vehicle.odometer_km = odometer_end
    vehicle.status      = VehicleStatus.AVAILABLE
    driver.status       = DriverStatus.AVAILABLE

    db.session.commit()

    flash(f"Trip #{trip.id} completed. {vehicle.name} and {driver.name} are now available.", "success")
    return redirect(url_for("trips.trip_detail", trip_id=trip_id))


@trips_bp.route("/<int:trip_id>/cancel", methods=["POST"])
@require_role("fleet_manager", "dispatcher")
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
    trip.status    = TripStatus.CANCELLED

    if was_dispatched:
        vehicle.status       = VehicleStatus.AVAILABLE
        driver.status        = DriverStatus.AVAILABLE
        driver.safety_score  = max(0, driver.safety_score - 5)

    db.session.commit()

    msg = f"Trip #{trip.id} cancelled."
    if was_dispatched:
        msg += f" {driver.name}'s safety score: {driver.safety_score:.0f}/100."
    flash(msg, "success")
    return redirect(url_for("trips.list_trips"))