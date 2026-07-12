from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from models import db, User, VALID_ROLES
from validators import is_valid_email, is_nonempty
from permissions import require_role

auth_bp = Blueprint('auth', __name__)

MAX_FAILED_ATTEMPTS = 5


@auth_bp.route('/')
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        email = (data.get('email') or '').strip().lower()
        password = data.get('password') or ''
        role = data.get('role') or ''

        # ── Server-side validation (never trust the client) ──
        errors = {}
        if not is_valid_email(email):
            errors['email'] = 'Enter a valid email address.'
        if not is_nonempty(password):
            errors['password'] = 'Password is required.'
        if role not in VALID_ROLES:
            errors['role'] = 'Select a valid role.'
        if errors:
            return jsonify({'success': False, 'errors': errors, 'message': 'Please check your email, password, and role.'}), 400

        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({'success': False, 'message': 'Invalid credentials.'}), 401

        if user.status == 'locked':
            return jsonify({'success': False, 'locked': True, 'message': 'Account locked. Contact an administrator to unlock it.'}), 403
        if user.status == 'pending':
            return jsonify({'success': False, 'pending': True, 'message': 'Your access request is still pending approval.'}), 403

        if not user.check_password(password) or user.role != role:
            user.failed_attempts += 1
            locked_now = user.failed_attempts >= MAX_FAILED_ATTEMPTS
            if locked_now:
                user.status = 'locked'
            db.session.commit()
            if locked_now:
                return jsonify({'success': False, 'locked': True, 'message': 'Too many failed attempts. Account locked.'}), 403
            remaining = MAX_FAILED_ATTEMPTS - user.failed_attempts
            return jsonify({
                'success': False,
                'message': 'Invalid credentials.',
                'attempts_remaining': remaining,
            }), 401

        # Successful login
        user.failed_attempts = 0
        db.session.commit()
        session['user_id'] = user.id
        session['role'] = user.role
        session['driver_name'] = user.full_name
        return jsonify({'success': True, 'redirect': '/dashboard'})

    return render_template('login.html')


@auth_bp.route('/dashboard')
@require_role('dashboard')
def dashboard():
    if session.get('role') == 'driver':
        # TODO (whoever builds trips.py): scope this to the logged-in
        # driver only — Trip.query.filter_by(driver_id=session['user_id']).
        # A driver must never be able to see another driver's data.
        return render_template('driver_dashboard.html', active_page='dashboard')
    return render_template('dashboard.html', active_page='dashboard')


@auth_bp.route('/request-access', methods=['POST'])
def request_access():
    data = request.get_json(silent=True) or {}
    full_name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    role = data.get('role') or ''

    errors = {}
    if not is_nonempty(full_name):
        errors['name'] = 'Full name is required.'
    if not is_valid_email(email):
        errors['email'] = 'Enter a valid email address.'
    if len(password) < 8:
        errors['password'] = 'Password must be at least 8 characters.'
    if role not in VALID_ROLES:
        errors['role'] = 'Select a valid role.'
    if errors:
        return jsonify({'success': False, 'errors': errors, 'message': 'Please check the highlighted fields and try again.'}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'errors': {'email': 'An account with this email already exists.'}, 'message': 'An account with this email already exists.'}), 400

    user = User(full_name=full_name, email=email, role=role, status='pending')
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return jsonify({'success': True, 'message': 'Request submitted. An administrator will review it shortly.'})


@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))