from flask import Flask
from flask_wtf.csrf import CSRFProtect
from app.config import Config
from app.auth.decorators import login_required, role_required

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    CSRFProtect(app)

    from app.auth.routes import auth
    app.register_blueprint(auth)
    from app.members import members
    from app.members import routes
    app.register_blueprint(members)

    @app.route("/")
    @login_required
    def home():
        return "City Central Library Management System - Dashboard"

    @app.route("/admin")
    @role_required("Administrator")
    def admin_dashboard():
        return "Administrator Dashboard - Access Granted"

    from app.books import books
    from app.books import routes as books_routes
    app.register_blueprint(books)

    from app.loans import loans
    from app.loans import routes as loans_routes
    app.register_blueprint(loans)

    from app.dashboard import dashboard
    app.register_blueprint(dashboard)

    from app.reports import routes as reports_routes
    from app.reports.routes import reports
    app.register_blueprint(reports)

    return app



