from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.decorators import role_required
from app.extensions import db
from app.models import User


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("auth.account"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.account"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.session.scalar(db.select(User).where(User.email == email))

        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif not user.is_active:
            flash("This account is inactive.", "danger")
        else:
            login_user(user)
            return redirect(url_for("auth.account"))

    return render_template("auth/login.html")


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.get("/account")
@login_required
def account():
    """Minimal authenticated endpoint until role dashboards are implemented."""
    return f"Authenticated as {current_user.full_name} ({current_user.role})."


@auth_bp.get("/student/area")
@role_required("student")
def student_area():
    return "Student access confirmed."


@auth_bp.get("/lecturer/area")
@role_required("lecturer")
def lecturer_area():
    return "Lecturer access confirmed."


@auth_bp.get("/admin/area")
@role_required("admin")
def admin_area():
    return "Admin access confirmed."

