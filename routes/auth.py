from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/')
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        email    = data.get('email', '').strip()
        password = data.get('password', '')
        role     = data.get('role', '')

        if email and password and role:
            session['user_id'] = 1
            session['role'] = role
            return jsonify({'success': True, 'redirect': '/dashboard'})

        return jsonify({'success': False, 'message': 'Invalid credentials.'})

    return render_template('login.html')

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