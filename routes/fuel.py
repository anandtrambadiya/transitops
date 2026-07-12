from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, FuelLog, Expense, Vehicle, Trip
from permissions import require_role, current_role, current_user_name
from datetime import date

fuel_bp = Blueprint("fuel", __name__)


@fuel_bp.route("/")
@require_role("fuel")
def list_fuel():
    vehicle_id = request.args.get("vehicle_id", "").strip()
    tab        = request.args.get("tab", "fuel")

    fuel_query = FuelLog.query
    exp_query  = Expense.query

    if vehicle_id.isdigit():
        vid = int(vehicle_id)
        fuel_query = fuel_query.filter(FuelLog.vehicle_id == vid)
        exp_query  = exp_query.filter(Expense.vehicle_id == vid)

    fuel_logs = fuel_query.order_by(FuelLog.created_at.desc()).all()
    expenses  = exp_query.order_by(Expense.created_at.desc()).all()
    all_vehicles = Vehicle.query.order_by(Vehicle.name).all()
    all_trips    = Trip.query.order_by(Trip.id.desc()).all()

    from datetime import date as date_cls
    return render_template("fuel/list.html",
        active_page="fuel",
        role=current_role(),
        user_name=current_user_name(),
        fuel_logs=fuel_logs,
        expenses=expenses,
        all_vehicles=all_vehicles,
        all_trips=all_trips,
        filters={"vehicle_id": vehicle_id},
        tab=tab,
        errors={},
        form_data={},
        show_fuel_modal=False,
        show_expense_modal=False,
        today=date_cls.today(),
    )


@fuel_bp.route("/add-fuel", methods=["POST"])
@require_role("fleet_manager", "financial_analyst")
def add_fuel():
    errors = {}

    vehicle_id = request.form.get("vehicle_id", "").strip()
    trip_id    = request.form.get("trip_id", "").strip()
    log_date_s = request.form.get("log_date", "").strip()
    notes      = request.form.get("notes", "").strip()

    try:
        liters = float(request.form.get("liters", 0))
    except ValueError:
        liters = 0
    try:
        cost = float(request.form.get("cost", 0))
    except ValueError:
        cost = 0

    if not vehicle_id.isdigit():
        errors["vehicle_id"] = "Select a vehicle."
    else:
        if not Vehicle.query.get(int(vehicle_id)):
            errors["vehicle_id"] = "Vehicle not found."

    if liters <= 0:
        errors["liters"] = "Liters must be greater than 0."
    if cost <= 0:
        errors["cost"] = "Cost must be greater than 0."

    log_date = date.today()
    if log_date_s:
        try:
            log_date = date.fromisoformat(log_date_s)
        except ValueError:
            errors["log_date"] = "Invalid date."

    if errors:
        flash("Please fix the errors below.", "error")
        fuel_logs    = FuelLog.query.order_by(FuelLog.created_at.desc()).all()
        expenses     = Expense.query.order_by(Expense.created_at.desc()).all()
        all_vehicles = Vehicle.query.order_by(Vehicle.name).all()
        all_trips    = Trip.query.order_by(Trip.id.desc()).all()
        from datetime import date as date_cls
    return render_template("fuel/list.html",
            active_page="fuel", role=current_role(), user_name=current_user_name(),
            fuel_logs=fuel_logs, expenses=expenses, all_vehicles=all_vehicles,
            all_trips=all_trips, filters={}, tab="fuel",
            errors=errors, form_data=request.form,
            show_fuel_modal=True, show_expense_modal=False, today=date.today())

    log = FuelLog(
        vehicle_id=int(vehicle_id),
        trip_id=int(trip_id) if trip_id.isdigit() else None,
        liters=liters, cost=cost, log_date=log_date,
        notes=notes or None,
    )
    db.session.add(log)
    db.session.commit()

    flash("Fuel log added successfully.", "success")
    return redirect(url_for("fuel.list_fuel", tab="fuel"))


@fuel_bp.route("/add-expense", methods=["POST"])
@require_role("fleet_manager", "financial_analyst")
def add_expense():
    errors = {}

    vehicle_id   = request.form.get("vehicle_id", "").strip()
    trip_id      = request.form.get("trip_id", "").strip()
    category     = request.form.get("category", "").strip()
    description  = request.form.get("description", "").strip()
    expense_date_s = request.form.get("expense_date", "").strip()

    try:
        amount = float(request.form.get("amount", 0))
    except ValueError:
        amount = 0

    if not vehicle_id.isdigit():
        errors["vehicle_id"] = "Select a vehicle."
    else:
        if not Vehicle.query.get(int(vehicle_id)):
            errors["vehicle_id"] = "Vehicle not found."

    if not category:
        errors["category"] = "Category is required."
    if amount <= 0:
        errors["amount"] = "Amount must be greater than 0."

    expense_date = date.today()
    if expense_date_s:
        try:
            expense_date = date.fromisoformat(expense_date_s)
        except ValueError:
            errors["expense_date"] = "Invalid date."

    if errors:
        flash("Please fix the errors below.", "error")
        fuel_logs    = FuelLog.query.order_by(FuelLog.created_at.desc()).all()
        expenses     = Expense.query.order_by(Expense.created_at.desc()).all()
        all_vehicles = Vehicle.query.order_by(Vehicle.name).all()
        all_trips    = Trip.query.order_by(Trip.id.desc()).all()
        from datetime import date as date_cls
    return render_template("fuel/list.html",
            active_page="fuel", role=current_role(), user_name=current_user_name(),
            fuel_logs=fuel_logs, expenses=expenses, all_vehicles=all_vehicles,
            all_trips=all_trips, filters={}, tab="expenses",
            errors=errors, form_data=request.form,
            show_fuel_modal=False, show_expense_modal=True)

    exp = Expense(
        vehicle_id=int(vehicle_id),
        trip_id=int(trip_id) if trip_id.isdigit() else None,
        category=category, amount=amount,
        description=description or None,
        expense_date=expense_date,
    )
    db.session.add(exp)
    db.session.commit()

    flash("Expense added successfully.", "success")
    return redirect(url_for("fuel.list_fuel", tab="expenses"))

