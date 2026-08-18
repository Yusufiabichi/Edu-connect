import os

from flask import Flask, render_template

from config import Config
from app.extensions import db, login_manager


def create_app(test_config=None):
    """Create the Flask application and attach database extensions."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["SUBMISSION_UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"

    # Import models so SQLAlchemy knows about every table before create_all().
    from app import models  # noqa: F401
    from app.admin.routes import admin_bp
    from app.announcements.routes import announcements_bp
    from app.assignments.routes import assignments_bp
    from app.auth.routes import auth_bp
    from app.courses.routes import courses_bp
    from app.discussions.routes import discussions_bp
    from app.lecturer.routes import lecturer_bp
    from app.messages.routes import messages_bp
    from app.student.routes import student_bp

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    app.register_blueprint(admin_bp)
    app.register_blueprint(announcements_bp)
    app.register_blueprint(assignments_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(courses_bp)
    app.register_blueprint(discussions_bp)
    app.register_blueprint(lecturer_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(student_bp)

    return app
