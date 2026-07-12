"""
permissions.py — single source of truth for role-based access in MoveSync.

Anand: drop this file at the project root (next to app.py) and register it
in the app factory (see bottom of this file for the one line needed).
"""
from functools import wraps
from flask import session, redirect, url_for, render_template

# Same 4 roles as the login test credentials: fleet_manager, dispatcher,
# safety_officer, financial_analyst. Edit this dict and BOTH the sidebar
# and the route guards update automatically — there's only one list per page.
ROLE_PERMISSIONS = {
    'dashboard':   ['fleet_manager', 'dispatcher', 'safety_officer', 'financial_analyst'],
    'fleet':       ['fleet_manager', 'dispatcher'],
    'drivers':     ['fleet_manager', 'dispatcher', 'safety_officer'],
    'trips':       ['fleet_manager', 'dispatcher'],
    'maintenance': ['fleet_manager', 'safety_officer'],
    'fuel':        ['fleet_manager', 'financial_analyst'],
    'map':         ['fleet_manager', 'dispatcher'],
    'reports':     ['fleet_manager', 'safety_officer', 'financial_analyst'],
}


def has_access(page_key):
    """True if the logged-in user's role can see this page. Used in Jinja too."""
    role = session.get('role')
    return role in ROLE_PERMISSIONS.get(page_key, [])


def require_role(page_key):
    """
    Route decorator — put this on every view that renders a page from
    ROLE_PERMISSIONS. Blocks direct URL access regardless of what the
    sidebar shows.

    Usage:
        @app.route('/fuel')
        @require_role('fuel')
        def fuel():
            return render_template('fuel.html', active_page='fuel')
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if 'role' not in session:
                # Not logged in at all -> send to login.
                # Adjust 'auth.login' to match your actual blueprint/endpoint name.
                return redirect(url_for('auth.login'))
            if not has_access(page_key):
                return render_template('403.html'), 403
            return f(*args, **kwargs)
        return wrapped
    return decorator


def register_permission_helpers(app):
    """
    Call once in the app factory:

        from permissions import register_permission_helpers
        register_permission_helpers(app)

    This exposes has_access() to every Jinja template, so base.html's
    sidebar can call {% if has_access('fleet') %} instead of hardcoding
    role lists a second time.
    """
    app.jinja_env.globals['has_access'] = has_access