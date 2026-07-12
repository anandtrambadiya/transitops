"""
TransitOps — Permissions / RBAC
"""
from functools import wraps
from flask import session, redirect, url_for, flash, abort

# Which roles can access which pages
ROLE_ACCESS = {
    "dashboard":    ["fleet_manager", "dispatcher", "driver", "safety_officer", "financial_analyst"],
    "vehicles":     ["fleet_manager", "dispatcher"],
    "drivers":      ["fleet_manager", "dispatcher", "safety_officer"],
    "trips":        ["fleet_manager", "dispatcher", "safety_officer", "financial_analyst"],
    "maintenance":  ["fleet_manager", "dispatcher"],
    "driver_dashboard": ["driver"],
    "fuel":         ["fleet_manager", "financial_analyst"],
    "reports":      ["fleet_manager", "financial_analyst", "safety_officer"],
    "my_trips":     ["driver"],
    "admin":        ["fleet_manager"],
}

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated

def require_role(*allowed_roles):
    """Can pass either a list of roles or a page key from ROLE_ACCESS."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login"))
            user_role = session.get("role", "")
            # resolve page key
            roles = []
            for r in allowed_roles:
                if r in ROLE_ACCESS:
                    roles.extend(ROLE_ACCESS[r])
                else:
                    roles.append(r)
            if user_role not in roles:
                flash("You do not have permission to access that page.", "error")
                return redirect(url_for("auth.dashboard"))
            return f(*args, **kwargs)
        return decorated
    return decorator

def current_role():
    return session.get("role", "")

def current_user_id():
    return session.get("user_id")

def current_user_name():
    return session.get("user_name", "User")