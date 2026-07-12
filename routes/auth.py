from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from permissions import require_role

auth_bp = Blueprint('auth', __name__)

# ── Test credentials (remove once Anand wires DB) ──
TEST_USERS = {
    'fleet@test.com':    ('password123', 'fleet_manager'),
    'dispatch@test.com': ('password123', 'dispatcher'),
    'safety@test.com':   ('password123', 'safety_officer'),
    'finance@test.com':  ('password123', 'financial_analyst'),
}

@auth_bp.route('/')
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data     = request.get_json()
        email    = data.get('email', '').strip().lower()
        password = data.get('password', '')
        role     = data.get('role', '')

        if email in TEST_USERS:
            correct_pass, correct_role = TEST_USERS[email]
            if password == correct_pass and role == correct_role:
                session['user_id'] = 1
                session['role']    = role
                return jsonify({'success': True, 'redirect': '/dashboard'})

        return jsonify({'success': False, 'message': 'Invalid credentials.'})

    return render_template('login.html')


@auth_bp.route('/dashboard')
@require_role('dashboard')
def dashboard():
    return render_template('dashboard.html', active_page='dashboard')


@auth_bp.route('/lock-account', methods=['POST'])
def lock_account():
    return jsonify({'success': True})


@auth_bp.route('/request-access', methods=['POST'])
def request_access():
    data = request.get_json()
    if not all([data.get('name'), data.get('email'), data.get('password'), data.get('role')]):
        return jsonify({'success': False, 'message': 'All fields are required.'})
    return jsonify({'success': True})


@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))