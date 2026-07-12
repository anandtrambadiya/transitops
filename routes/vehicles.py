from flask import Blueprint, render_template, request, jsonify
from permissions import require_role
from models import db, Vehicle, VALID_VEHICLE_TYPES, VALID_VEHICLE_STATUSES
from validators import is_nonempty, as_positive_int

vehicles_bp = Blueprint("vehicles", __name__)


def validate_vehicle_payload(data, vehicle_id=None):
    """Returns (errors_dict, clean_dict). errors_dict is empty if valid."""
    errors = {}

    reg_no = (data.get("regNo") or "").strip()
    name = (data.get("name") or "").strip()
    vtype = data.get("type") or ""
    capacity = (data.get("capacity") or "").strip()
    status = data.get("status") or ""

    if not is_nonempty(reg_no):
        errors["regNo"] = "Registration number is required."
    else:
        dupe = Vehicle.query.filter_by(reg_no=reg_no).first()
        if dupe and dupe.id != vehicle_id:
            errors["regNo"] = "This registration number is already in use."

    if not is_nonempty(name):
        errors["name"] = "Name / model is required."

    if vtype not in VALID_VEHICLE_TYPES:
        errors["type"] = f"Type must be one of: {', '.join(VALID_VEHICLE_TYPES)}."

    if not is_nonempty(capacity):
        errors["capacity"] = "Capacity is required."

    odometer = as_positive_int(data.get("odometer"))
    if odometer is None:
        errors["odometer"] = "Enter a valid odometer reading (0 or greater)."

    cost = as_positive_int(data.get("cost"))
    if cost is None or cost <= 0:
        errors["cost"] = "Enter a valid acquisition cost greater than 0."

    if status not in VALID_VEHICLE_STATUSES:
        errors["status"] = f"Status must be one of: {', '.join(VALID_VEHICLE_STATUSES)}."

    clean = {
        "reg_no": reg_no, "name": name, "type": vtype, "capacity": capacity,
        "odometer": odometer, "acquisition_cost": cost, "status": status,
    }
    return errors, clean


# ── Page route ────────────────────────────────────────────────────────────
@vehicles_bp.route("/fleet")
@require_role("fleet")
def fleet_page():
    return render_template("vehicles.html", active_page="fleet")


# ── JSON API ─────────────────────────────────────────────────────────────
@vehicles_bp.route("/api/vehicles", methods=["GET"])
@require_role("fleet")
def list_vehicles():
    vehicles = Vehicle.query.order_by(Vehicle.reg_no).all()
    return jsonify([v.to_dict() for v in vehicles])


@vehicles_bp.route("/api/vehicles", methods=["POST"])
@require_role("fleet")
def create_vehicle():
    data = request.get_json(silent=True) or {}
    errors, clean = validate_vehicle_payload(data)
    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    v = Vehicle(
        reg_no=clean["reg_no"], name=clean["name"], type=clean["type"],
        capacity=clean["capacity"], odometer=clean["odometer"],
        acquisition_cost=clean["acquisition_cost"], status=clean["status"],
    )
    db.session.add(v)
    db.session.commit()
    return jsonify({"success": True, "vehicle": v.to_dict()}), 201


@vehicles_bp.route("/api/vehicles/<vehicle_id>", methods=["PUT"])
@require_role("fleet")
def update_vehicle(vehicle_id):
    v = Vehicle.query.get(vehicle_id)
    if not v:
        return jsonify({"success": False, "message": "Vehicle not found."}), 404

    data = request.get_json(silent=True) or {}
    errors, clean = validate_vehicle_payload(data, vehicle_id=vehicle_id)
    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    v.reg_no = clean["reg_no"]
    v.name = clean["name"]
    v.type = clean["type"]
    v.capacity = clean["capacity"]
    v.odometer = clean["odometer"]
    v.acquisition_cost = clean["acquisition_cost"]
    v.status = clean["status"]
    db.session.commit()
    return jsonify({"success": True, "vehicle": v.to_dict()})


@vehicles_bp.route("/api/vehicles/<vehicle_id>", methods=["DELETE"])
@require_role("fleet")
def delete_vehicle(vehicle_id):
    v = Vehicle.query.get(vehicle_id)
    if not v:
        return jsonify({"success": False, "message": "Vehicle not found."}), 404
    db.session.delete(v)
    db.session.commit()
    return jsonify({"success": True})