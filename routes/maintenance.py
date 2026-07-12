from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, MaintenanceLog, MaintenanceStatus, MaintenanceType, Vehicle, VehicleStatus
from permissions import require_role, current_role, current_user_name
from datetime import datetime

maintenance_bp = Blueprint("maintenance", __name__)


@maintenance_bp.route("/")
@require_role("maintenance")
def list_maintenance():
    status     = request.args.get("status", "").strip()
    vehicle_id = request.args.get("vehicle_id", "").strip()
    mtype      = request.args.get("type", "").strip()

    query = MaintenanceLog.query
    if status and status in MaintenanceStatus.ALL:
        query = query.filter(MaintenanceLog.status == status)
    if vehicle_id.isdigit():
        query = query.filter(MaintenanceLog.vehicle_id == int(vehicle_id))
    if mtype and mtype in MaintenanceType.ALL:
        query = query.filter(MaintenanceLog.maintenance_type == mtype)

    logs = query.order_by(MaintenanceLog.created_at.desc()).all()
    all_vehicles = Vehicle.query.order_by(Vehicle.name).all()

    return render_template("maintenance/list.html",
        active_page="maintenance",
        role=current_role(),
        user_name=current_user_name(),
        logs=logs,
        filters={"status": status, "vehicle_id": vehicle_id, "type": mtype},
        all_vehicles=all_vehicles,
        errors={},
        form_data={},
        show_modal=False,
        MaintenanceStatus=MaintenanceStatus,
        MaintenanceType=MaintenanceType,
    )


@maintenance_bp.route("/create", methods=["POST"])
@require_role("fleet_manager")
def create_maintenance():
    errors = {}

    vehicle_id = request.form.get("vehicle_id", "").strip()
    mtype      = request.form.get("maintenance_type", "").strip()
    description = request.form.get("description", "").strip()
    try:
        cost = float(request.form.get("cost", 0) or 0)
    except ValueError:
        cost = 0

    vehicle = None
    if not vehicle_id.isdigit():
        errors["vehicle_id"] = "Select a vehicle."
    else:
        vehicle = Vehicle.query.get(int(vehicle_id))
        if not vehicle:
            errors["vehicle_id"] = "Vehicle not found."
        elif vehicle.status == VehicleStatus.RETIRED:
            errors["vehicle_id"] = f"'{vehicle.name}' is retired and cannot enter maintenance."
        elif vehicle.status == VehicleStatus.ON_TRIP:
            errors["vehicle_id"] = f"'{vehicle.name}' is on a trip. Complete the trip first."

    if mtype not in MaintenanceType.ALL:
        errors["maintenance_type"] = "Select a valid maintenance type."
    if cost < 0:
        errors["cost"] = "Cost cannot be negative."

    if errors:
        flash("Please fix the errors below.", "error")
        logs = MaintenanceLog.query.order_by(MaintenanceLog.created_at.desc()).all()
        all_vehicles = Vehicle.query.order_by(Vehicle.name).all()
        return render_template("maintenance/list.html",
            active_page="maintenance", role=current_role(), user_name=current_user_name(),
            logs=logs, filters={}, all_vehicles=all_vehicles,
            errors=errors, form_data=request.form, show_modal=True,
            MaintenanceStatus=MaintenanceStatus, MaintenanceType=MaintenanceType)

    log = MaintenanceLog(
        vehicle_id=vehicle.id,
        maintenance_type=mtype,
        description=description or None,
        cost=cost,
        status=MaintenanceStatus.OPEN,
        opened_at=datetime.utcnow(),
    )
    db.session.add(log)

    # Put vehicle in shop
    if vehicle.status == VehicleStatus.AVAILABLE:
        vehicle.status = VehicleStatus.IN_SHOP

    db.session.commit()

    flash(f"Maintenance record created for '{vehicle.name}'. Vehicle is now In Shop.", "success")
    return redirect(url_for("maintenance.list_maintenance"))


@maintenance_bp.route("/<int:log_id>/close", methods=["POST"])
@require_role("fleet_manager")
def close_maintenance(log_id):
    log     = MaintenanceLog.query.get_or_404(log_id)
    vehicle = log.vehicle

    if log.status == MaintenanceStatus.CLOSED:
        flash("This maintenance record is already closed.", "warning")
        return redirect(url_for("maintenance.list_maintenance"))

    # Update cost if provided
    try:
        new_cost = float(request.form.get("cost", log.cost) or log.cost)
        log.cost = new_cost
    except ValueError:
        pass

    log.status    = MaintenanceStatus.CLOSED
    log.closed_at = datetime.utcnow()

    # Restore vehicle if it was in shop (and not retired)
    if vehicle.status == VehicleStatus.IN_SHOP:
        # Check if there are other open maintenance logs
        other_open = MaintenanceLog.query.filter(
            MaintenanceLog.vehicle_id == vehicle.id,
            MaintenanceLog.status == MaintenanceStatus.OPEN,
            MaintenanceLog.id != log_id
        ).count()
        if other_open == 0:
            vehicle.status = VehicleStatus.AVAILABLE

    db.session.commit()

    flash(f"Maintenance closed. '{vehicle.name}' is now available.", "success")
    return redirect(url_for("maintenance.list_maintenance"))