"""
routes/vehicles.py — Anand: wire the TODOs to models.py once the Vehicle
model exists. Structure below keeps the page route and the JSON API
routes in one blueprint, WITHOUT a shared url_prefix, so /fleet stays
/fleet instead of becoming /api/vehicles/fleet.
"""
from flask import Blueprint, render_template, request, jsonify
from permissions import require_role

vehicles_bp = Blueprint("vehicles", __name__)


# ── Page route (rendered HTML, hit by the sidebar link) ─────────────────────
@vehicles_bp.route("/fleet")
@require_role("fleet")
def fleet_page():
    # TODO: replace mock list with real query, e.g. Vehicle.query.all()
    # vehicles = Vehicle.query.all()
    return render_template("vehicles.html", active_page="fleet")


# ── JSON API routes (called by vehicles.js instead of the mock array) ───────
@vehicles_bp.route("/api/vehicles", methods=["GET"])
@require_role("fleet")
def list_vehicles():
    # TODO: return real rows, e.g.:
    # vehicles = Vehicle.query.all()
    # return jsonify([v.to_dict() for v in vehicles])
    return jsonify([])


@vehicles_bp.route("/api/vehicles", methods=["POST"])
@require_role("fleet")
def create_vehicle():
    data = request.get_json()
    # TODO: validate + save, e.g.:
    # v = Vehicle(reg_no=data["regNo"], name=data["name"], ...)
    # db.session.add(v)
    # db.session.commit()
    # return jsonify(v.to_dict()), 201
    return jsonify(data), 201


@vehicles_bp.route("/api/vehicles/<vehicle_id>", methods=["PUT"])
@require_role("fleet")
def update_vehicle(vehicle_id):
    data = request.get_json()
    # TODO: fetch + update, e.g.:
    # v = Vehicle.query.get_or_404(vehicle_id)
    # for key, value in data.items(): setattr(v, key, value)
    # db.session.commit()
    # return jsonify(v.to_dict())
    return jsonify(data)