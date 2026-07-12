"""
TransitOps — Flask App Factory
"""

from flask import Flask
from models import db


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
    # from routes.drivers     import drivers_bp
    # from routes.trips       import trips_bp
    # from routes.maintenance import maintenance_bp
    # from routes.fuel        import fuel_bp
    # from routes.dashboard   import dashboard_bp
    # app.register_blueprint(drivers_bp,     url_prefix="/api/drivers")
    # app.register_blueprint(trips_bp,       url_prefix="/api/trips")
    # app.register_blueprint(maintenance_bp, url_prefix="/api/maintenance")
    # app.register_blueprint(fuel_bp,        url_prefix="/api/fuel")
    # app.register_blueprint(dashboard_bp,   url_prefix="/api/dashboard")

    return app


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db.create_all()
        print("✅ Tables created.")
    app.run(debug=True, port=5000)