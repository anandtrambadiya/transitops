from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db, Driver, Trip, Vehicle, TripStatus, VehicleStatus, DriverStatus
from permissions import require_role, current_role, current_user_id, current_user_name
from datetime import datetime

my_trips_bp = Blueprint("my_trips", __name__)


@my_trips_bp.route("/")
@require_role("my_trips")
def my_trips():
    driver = Driver.query.filter_by(user_id=current_user_id()).first()

    if not driver:
        flash("No driver profile found for your account. Contact your fleet manager.", "error")
        return redirect(url_for("auth.login"))

    active_trip = Trip.query.filter_by(
        driver_id=driver.id, status=TripStatus.DISPATCHED
    ).first()

    past_trips = Trip.query.filter(
        Trip.driver_id == driver.id,
        Trip.status.in_([TripStatus.COMPLETED, TripStatus.CANCELLED])
    ).order_by(Trip.completed_at.desc()).limit(10).all()

    draft_trips = Trip.query.filter_by(
        driver_id=driver.id, status=TripStatus.DRAFT
    ).all()

    return render_template("my_trips/dashboard.html",
        active_page="my_trips",
        role=current_role(),
        user_name=current_user_name(),
        driver=driver,
        active_trip=active_trip,
        past_trips=past_trips,
        draft_trips=draft_trips,
        errors={},
        show_complete_modal=False,
        TripStatus=TripStatus,
    )


@my_trips_bp.route("/<int:trip_id>/complete", methods=["POST"])
@require_role("my_trips")
def complete_my_trip(trip_id):
    driver = Driver.query.filter_by(user_id=current_user_id()).first_or_404()
    trip   = Trip.query.filter_by(id=trip_id, driver_id=driver.id).first_or_404()
    vehicle = trip.vehicle

    if trip.status != TripStatus.DISPATCHED:
        flash("This trip cannot be completed.", "error")
        return redirect(url_for("my_trips.my_trips"))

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
        active_trip  = trip
        past_trips   = Trip.query.filter(
            Trip.driver_id == driver.id,
            Trip.status.in_([TripStatus.COMPLETED, TripStatus.CANCELLED])
        ).order_by(Trip.completed_at.desc()).limit(10).all()
        return render_template("my_trips/dashboard.html",
            active_page="my_trips", role=current_role(), user_name=current_user_name(),
            driver=driver, active_trip=active_trip, past_trips=past_trips, draft_trips=[],
            errors=errors, show_complete_modal=True, TripStatus=TripStatus)

    trip.status          = TripStatus.COMPLETED
    trip.completed_at    = datetime.utcnow()
    trip.odometer_end    = odometer_end
    trip.fuel_consumed_l = fuel_consumed

    vehicle.odometer_km = odometer_end
    vehicle.status      = VehicleStatus.AVAILABLE
    driver.status       = DriverStatus.AVAILABLE

    db.session.commit()

    flash(f"Trip #{trip.id} completed. Great job!", "success")
    return redirect(url_for("my_trips.my_trips"))