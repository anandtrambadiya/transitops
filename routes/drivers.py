from flask import Blueprint, render_template, request, jsonify
from permissions import require_role
from models import db, Driver, Vehicle, VALID_DRIVER_STATUSES
from validators import is_nonempty, is_valid_phone, as_date

drivers_bp = Blueprint("drivers", __name__)


def validate_driver_payload(data, driver_id=None):
    errors = {}

    name = (data.get("name") or "").strip()
    license_no = (data.get("license") or "").strip()
    expiry_raw = data.get("expiry") or ""
    phone = (data.get("phone") or "").strip()
    status = data.get("status") or ""
    vehicle_id = (data.get("vehicle") or "").strip() or None

    if not is_nonempty(name):
        errors["name"] = "Full name is required."

    if not is_nonempty(license_no):
        errors["license"] = "License number is required."
    else:
        dupe = Driver.query.filter_by(license_no=license_no).first()
        if dupe and dupe.id != driver_id:
            errors["license"] = "This license number is already registered."

    expiry = as_date(expiry_raw)
    if expiry is None:
        errors["expiry"] = "Enter a valid license expiry date."

    if not is_valid_phone(phone):
        errors["phone"] = "Enter a valid phone number."

    if status not in VALID_DRIVER_STATUSES:
        errors["status"] = f"Status must be one of: {', '.join(VALID_DRIVER_STATUSES)}."

    if vehicle_id and not Vehicle.query.get(vehicle_id):
        errors["vehicle"] = "Selected vehicle does not exist."

    clean = {
        "name": name, "license_no": license_no, "license_expiry": expiry,
        "phone": phone, "status": status, "vehicle_id": vehicle_id,
    }
    return errors, clean


# ── Page route ────────────────────────────────────────────────────────────
@drivers_bp.route("/drivers")
@require_role("drivers")
def drivers_page():
    return render_template("drivers.html", active_page="drivers")


# ── JSON API ─────────────────────────────────────────────────────────────
@drivers_bp.route("/api/drivers", methods=["GET"])
@require_role("drivers")
def list_drivers():
    drivers = Driver.query.order_by(Driver.name).all()
    return jsonify([d.to_dict() for d in drivers])


@drivers_bp.route("/api/drivers", methods=["POST"])
@require_role("drivers")
def create_driver():
    data = request.get_json(silent=True) or {}
    errors, clean = validate_driver_payload(data)
    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    d = Driver(
        name=clean["name"], license_no=clean["license_no"],
        license_expiry=clean["license_expiry"], phone=clean["phone"],
        status=clean["status"], vehicle_id=clean["vehicle_id"],
    )
    db.session.add(d)
    db.session.commit()
    return jsonify({"success": True, "driver": d.to_dict()}), 201


@drivers_bp.route("/api/drivers/<driver_id>", methods=["PUT"])
@require_role("drivers")
def update_driver(driver_id):
    d = Driver.query.get(driver_id)
    if not d:
        return jsonify({"success": False, "message": "Driver not found."}), 404

    data = request.get_json(silent=True) or {}
    errors, clean = validate_driver_payload(data, driver_id=driver_id)
    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    d.name = clean["name"]
    d.license_no = clean["license_no"]
    d.license_expiry = clean["license_expiry"]
    d.phone = clean["phone"]
    d.status = clean["status"]
    d.vehicle_id = clean["vehicle_id"]
    db.session.commit()
    return jsonify({"success": True, "driver": d.to_dict()})


@drivers_bp.route("/api/drivers/<driver_id>", methods=["DELETE"])
@require_role("drivers")
def delete_driver(driver_id):
    d = Driver.query.get(driver_id)
    if not d:
        return jsonify({"success": False, "message": "Driver not found."}), 404
    db.session.delete(d)
    db.session.commit()
    return jsonify({"success": True})