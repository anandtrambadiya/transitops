"""
TransitOps — Flask App Factory
"""

from flask import Flask
from models import db


def create_app(config=None):
    app = Flask(__name__)

    app.config["SQLALCHEMY_DATABASE_URI"]        = "sqlite:///transitops.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"]                     = "transitops-secret-2024"

    if config:
        app.config.update(config)

    db.init_app(app)

    # Register blueprints
    from routes.auth        import auth_bp
    from routes.vehicles    import vehicles_bp
    from routes.drivers     import drivers_bp
    from routes.trips       import trips_bp
    from routes.maintenance import maintenance_bp
    from routes.fuel        import fuel_bp
    from routes.reports     import reports_bp
    from routes.my_trips    import my_trips_bp

    app.register_blueprint(auth_bp,        url_prefix="")
    app.register_blueprint(vehicles_bp,    url_prefix="/vehicles")
    app.register_blueprint(drivers_bp,     url_prefix="/drivers")
    app.register_blueprint(trips_bp,       url_prefix="/trips")
    app.register_blueprint(maintenance_bp, url_prefix="/maintenance")
    app.register_blueprint(fuel_bp,        url_prefix="/fuel")
    app.register_blueprint(reports_bp,     url_prefix="/reports")
    app.register_blueprint(my_trips_bp,    url_prefix="/my-trips")

    return app


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db.create_all()
        print("✅ Tables created.")
    app.run(debug=True, port=5000)