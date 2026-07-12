from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, Driver, DriverStatus, User, UserRole
from permissions import login_required, require_role, current_role, current_user_name
from datetime import datetime, date, timedelta

drivers_bp = Blueprint("drivers", __name__)


@drivers_bp.route("/")
@require_role("drivers")
def list_drivers():
    q      = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    expiry = request.args.get("expiry", "").strip()

    query = Driver.query
    if q:
        query = query.filter(
            db.or_(
                Driver.name.ilike(f"%{q}%"),
                Driver.license_number.ilike(f"%{q}%")
            )
        )
    if status and status in DriverStatus.ALL:
        query = query.filter(Driver.status == status)
    if expiry == "expired":
        query = query.filter(Driver.license_expiry < date.today())
    elif expiry == "expiring":
        query = query.filter(
            Driver.license_expiry >= date.today(),
            Driver.license_expiry <= date.today() + timedelta(days=90)
        )

    drivers = query.order_by(Driver.created_at.desc()).all()

    add_mode = request.args.get('add') == '1'
    return render_template("drivers/list.html",
        active_page="drivers",
        role=current_role(),
        user_name=current_user_name(),
        drivers=drivers,
        filters={"q": q, "status": status, "expiry": expiry},
        errors={},
        form_data={},
        show_modal=add_mode,
        edit_driver=None,
        DriverStatus=DriverStatus,
        today=date.today(),
    )


@drivers_bp.route("/create", methods=["POST"])
@require_role("fleet_manager")
def create_driver():
    errors = {}

    name             = request.form.get("name", "").strip()
    license_number   = request.form.get("license_number", "").strip().upper()
    license_category = request.form.get("license_category", "").strip().upper()
    license_expiry_s = request.form.get("license_expiry", "").strip()
    contact_number   = request.form.get("contact_number", "").strip()
    email            = request.form.get("email", "").strip().lower()
    temp_password    = request.form.get("temp_password", "")

    # Validate
    if not name:
        errors["name"] = "Name is required."
    if not license_number:
        errors["license_number"] = "License number is required."
    elif Driver.query.filter_by(license_number=license_number).first():
        errors["license_number"] = f"License number '{license_number}' is already registered."

    license_expiry = None
    if not license_expiry_s:
        errors["license_expiry"] = "License expiry date is required."
    else:
        try:
            license_expiry = date.fromisoformat(license_expiry_s)
        except ValueError:
            errors["license_expiry"] = "Invalid date format. Use YYYY-MM-DD."

    if not email:
        errors["email"] = "Email is required for driver login."
    elif User.query.filter_by(email=email).first():
        errors["email"] = f"Email '{email}' is already registered."

    if not temp_password:
        errors["temp_password"] = "Temporary password is required."
    elif len(temp_password) < 8:
        errors["temp_password"] = "Password must be at least 8 characters."

    if errors:
        flash("Please fix the errors below.", "error")
        drivers = Driver.query.order_by(Driver.created_at.desc()).all()
        return render_template("drivers/list.html",
            active_page="drivers", role=current_role(), user_name=current_user_name(),
            drivers=drivers, errors=errors, form_data=request.form,
            show_modal=True, edit_driver=None,
            filters={}, DriverStatus=DriverStatus, today=date.today())

    # Create User + Driver atomically
    user = User(name=name, email=email, role=UserRole.DRIVER, is_active=True)
    user.set_password(temp_password)
    db.session.add(user)
    db.session.flush()  # get user.id

    driver = Driver(
        user_id          = user.id,
        name             = name,
        license_number   = license_number,
        license_category = license_category or None,
        license_expiry   = license_expiry,
        contact_number   = contact_number or None,
        safety_score     = 100.0,
        status           = DriverStatus.AVAILABLE,
    )
    db.session.add(driver)
    db.session.commit()

    flash(f"Driver '{driver.name}' added. Login: {email} / {temp_password}", "success")
    return redirect(url_for("drivers.list_drivers"))


@drivers_bp.route("/<int:driver_id>/edit", methods=["GET", "POST"])
@require_role("fleet_manager")
def edit_driver(driver_id):
    driver = Driver.query.get_or_404(driver_id)
    drivers_all = Driver.query.order_by(Driver.created_at.desc()).all()

    if request.method == "GET":
        return render_template("drivers/list.html",
            active_page="drivers", role=current_role(), user_name=current_user_name(),
            drivers=drivers_all, edit_driver=driver,
            show_modal=True, errors={}, form_data={},
            filters={}, DriverStatus=DriverStatus, today=date.today())

    errors = {}
    name             = request.form.get("name", "").strip()
    license_category = request.form.get("license_category", "").strip().upper()
    license_expiry_s = request.form.get("license_expiry", "").strip()
    contact_number   = request.form.get("contact_number", "").strip()

    if not name:
        errors["name"] = "Name is required."

    license_expiry = None
    if not license_expiry_s:
        errors["license_expiry"] = "License expiry date is required."
    else:
        try:
            license_expiry = date.fromisoformat(license_expiry_s)
        except ValueError:
            errors["license_expiry"] = "Invalid date format."

    if errors:
        flash("Please fix the errors below.", "error")
        return render_template("drivers/list.html",
            active_page="drivers", role=current_role(), user_name=current_user_name(),
            drivers=drivers_all, edit_driver=driver, errors=errors,
            form_data=request.form, show_modal=True,
            filters={}, DriverStatus=DriverStatus, today=date.today())

    driver.name             = name
    driver.license_category = license_category or None
    driver.license_expiry   = license_expiry
    driver.contact_number   = contact_number or None
    driver.updated_at       = datetime.utcnow()
    db.session.commit()

    flash(f"Driver '{driver.name}' updated.", "success")
    return redirect(url_for("drivers.list_drivers"))


@drivers_bp.route("/<int:driver_id>/suspend", methods=["POST"])
@require_role("fleet_manager")
def suspend_driver(driver_id):
    driver = Driver.query.get_or_404(driver_id)

    if driver.status == DriverStatus.ON_TRIP:
        flash(f"Cannot suspend '{driver.name}' — they are currently on a trip.", "error")
        return redirect(url_for("drivers.list_drivers"))
    if driver.status == DriverStatus.SUSPENDED:
        flash(f"'{driver.name}' is already suspended.", "warning")
        return redirect(url_for("drivers.list_drivers"))

    driver.status     = DriverStatus.SUSPENDED
    driver.updated_at = datetime.utcnow()
    db.session.commit()

    flash(f"Driver '{driver.name}' has been suspended.", "success")
    return redirect(url_for("drivers.list_drivers"))


@drivers_bp.route("/<int:driver_id>/unsuspend", methods=["POST"])
@require_role("fleet_manager")
def unsuspend_driver(driver_id):
    driver = Driver.query.get_or_404(driver_id)

    if driver.status != DriverStatus.SUSPENDED:
        flash(f"'{driver.name}' is not suspended.", "warning")
        return redirect(url_for("drivers.list_drivers"))

    driver.status     = DriverStatus.AVAILABLE
    driver.updated_at = datetime.utcnow()
    db.session.commit()

    flash(f"Driver '{driver.name}' is now active.", "success")
    return redirect(url_for("drivers.list_drivers"))


@drivers_bp.route("/<int:driver_id>/detail")
@require_role("drivers")
def driver_detail(driver_id):
    driver = Driver.query.get_or_404(driver_id)
    recent_trips = driver.trips.order_by(db.desc("created_at")).limit(5).all()
    return render_template("drivers/_detail.html",
        driver=driver, recent_trips=recent_trips)