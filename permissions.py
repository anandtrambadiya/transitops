"""
permissions.py — single source of truth for role-based access in MoveSync.
"""
from functools import wraps
from flask import session, redirect, url_for, render_template

ROLE_PERMISSIONS = {
    'dashboard':   ['fleet_manager', 'dispatcher', 'safety_officer', 'financial_analyst', 'driver'],
    'fleet':       ['fleet_manager', 'dispatcher'],
    'drivers':     ['fleet_manager', 'dispatcher', 'safety_officer'],
    'trips':       ['fleet_manager', 'dispatcher'],
    'maintenance': ['fleet_manager', 'safety_officer'],
    'fuel':        ['fleet_manager', 'financial_analyst'],
    'map':         ['fleet_manager', 'dispatcher'],
    'reports':     ['fleet_manager', 'safety_officer', 'financial_analyst'],
}


def has_access(page_key):
    role = session.get('role')
    return role in ROLE_PERMISSIONS.get(page_key, [])


def require_role(page_key):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if 'role' not in session:
                return redirect(url_for('auth.login'))
            if not has_access(page_key):
                return render_template('403.html'), 403
            return f(*args, **kwargs)
        return wrapped
    return decorator


def register_permission_helpers(app):
    app.jinja_env.globals['has_access'] = has_access