"""
TransitOps — Flask App Factory
"""

from flask import Flask
from models import db, User


def create_app(config=None):
    app = Flask(__name__)

    # ── Config ──────────────────────────────────────────────────────────────
    app.config["SQLALCHEMY_DATABASE_URI"]        = "sqlite:///transitops.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"]                     = "dev-secret-change-in-prod"
    app.config["JWT_SECRET"]                     = "jwt-secret-change-in-prod"

    if config:
        app.config.update(config)

    # ── Extensions ──────────────────────────────────────────────────────────
    db.init_app(app)

    # ── Permissions (role-based access control) ──────────────────────────────
    from permissions import register_permission_helpers
    register_permission_helpers(app)

    # ── Blueprints (register here as you build them) ────────────────────────
    from routes.auth        import auth_bp
    app.register_blueprint(auth_bp, url_prefix="")
    from routes.vehicles    import vehicles_bp
    app.register_blueprint(vehicles_bp, url_prefix="")
    from routes.drivers     import drivers_bp
    app.register_blueprint(drivers_bp, url_prefix="")
    # from routes.trips       import trips_bp
    # from routes.maintenance import maintenance_bp
    # from routes.fuel        import fuel_bp
    # app.register_blueprint(trips_bp,       url_prefix="/api/trips")
    # app.register_blueprint(maintenance_bp, url_prefix="/api/maintenance")
    # app.register_blueprint(fuel_bp,        url_prefix="/api/fuel")

    return app


def seed_test_users():
    """
    Dev convenience only — creates the 5 test accounts (one per role) if
    they don't already exist, so login.html's test credentials keep working
    now that auth is DB-backed instead of a hardcoded dict.
    Safe to call every startup: it's a no-op once the accounts exist.
    """
    seed_data = [
        ("Riya Mehta",     "fleet@test.com",    "password123", "fleet_manager"),
        ("Dev Kapoor",     "dispatch@test.com", "password123", "dispatcher"),
        ("Sana Iyer",      "safety@test.com",   "password123", "safety_officer"),
        ("Finn Acharya",   "finance@test.com",  "password123", "financial_analyst"),
        ("Alex D'Souza",   "driver@test.com",   "password123", "driver"),
    ]
    for full_name, email, password, role in seed_data:
        if not User.query.filter_by(email=email).first():
            u = User(full_name=full_name, email=email, role=role, status="active")
            u.set_password(password)
            db.session.add(u)
    db.session.commit()


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db.create_all()
        seed_test_users()
        print("✅ Tables created & test users seeded.")
    app.run(debug=True, port=5000)