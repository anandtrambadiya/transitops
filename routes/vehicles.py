from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from models import db, Vehicle, VehicleStatus, VehicleType
from permissions import login_required, require_role, current_role, current_user_name
from datetime import datetime

vehicles_bp = Blueprint("vehicles", __name__)


@vehicles_bp.route("/")
@require_role("vehicles")
def list_vehicles():
    q      = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    vtype  = request.args.get("type", "").strip()
    region = request.args.get("region", "").strip()

    query = Vehicle.query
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

    # Get distinct regions for filter dropdown
    all_regions = [r[0] for r in db.session.query(Vehicle.region).distinct().all() if r[0]]

    return render_template("vehicles/list.html",
        active_page="vehicles",
        role=current_role(),
        user_name=current_user_name(),
        vehicles=vehicles,
        filters={"q": q, "status": status, "type": vtype, "region": region},
        errors={},
        form_data={},
        show_modal=False,
        edit_vehicle=None,
        all_regions=all_regions,
        VehicleStatus=VehicleStatus,
        VehicleType=VehicleType,
    )


@vehicles_bp.route("/create", methods=["POST"])
@require_role("fleet_manager")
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
        flash("Please fix the errors below.", "error")
        vehicles = Vehicle.query.order_by(Vehicle.created_at.desc()).all()
        all_regions = [r[0] for r in db.session.query(Vehicle.region).distinct().all() if r[0]]
        return render_template("vehicles/list.html",
            active_page="vehicles", role=current_role(), user_name=current_user_name(),
            vehicles=vehicles, errors=errors, form_data=request.form,
            show_modal=True, edit_vehicle=None, filters={},
            all_regions=all_regions, VehicleStatus=VehicleStatus, VehicleType=VehicleType)

    vehicle = Vehicle(
        registration_number=reg_no, name=name, model=model or None,
        vehicle_type=vtype, max_load_kg=max_load, odometer_km=odometer,
        acquisition_cost=acq_cost, region=region or None,
        status=VehicleStatus.AVAILABLE,
    )
    db.session.add(vehicle)
    db.session.commit()

    flash(f"Vehicle '{vehicle.name}' added successfully.", "success")
    return redirect(url_for("vehicles.list_vehicles"))


@vehicles_bp.route("/<int:vehicle_id>/edit", methods=["GET", "POST"])
@require_role("fleet_manager")
def edit_vehicle(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    vehicles_all = Vehicle.query.order_by(Vehicle.created_at.desc()).all()
    all_regions = [r[0] for r in db.session.query(Vehicle.region).distinct().all() if r[0]]

    if request.method == "GET":
        return render_template("vehicles/list.html",
            active_page="vehicles", role=current_role(), user_name=current_user_name(),
            vehicles=vehicles_all, edit_vehicle=vehicle,
            show_modal=True, errors={}, form_data={}, filters={},
            all_regions=all_regions, VehicleStatus=VehicleStatus, VehicleType=VehicleType)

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
            active_page="vehicles", role=current_role(), user_name=current_user_name(),
            vehicles=vehicles_all, edit_vehicle=vehicle, errors=errors,
            form_data=request.form, show_modal=True, filters={},
            all_regions=all_regions, VehicleStatus=VehicleStatus, VehicleType=VehicleType)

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


@vehicles_bp.route("/<int:vehicle_id>/retire", methods=["POST"])
@require_role("fleet_manager")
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


@vehicles_bp.route("/<int:vehicle_id>/detail")
@require_role("vehicles")
def vehicle_detail(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    recent_maintenance = vehicle.maintenance_logs.order_by(
        db.desc("created_at")).limit(5).all()
    recent_trips = vehicle.trips.order_by(db.desc("created_at")).limit(5).all()
    return render_template("vehicles/_detail.html",
        vehicle=vehicle,
        recent_maintenance=recent_maintenance,
        recent_trips=recent_trips)