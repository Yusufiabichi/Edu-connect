from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select

from app.decorators import role_required
from app.extensions import db
from app.models import Assignment, Course, User


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
VALID_ROLES = ("admin", "lecturer", "student")


@admin_bp.get("/dashboard")
@role_required("admin")
def dashboard():
    return render_template(
        "admin/dashboard.html",
        student_count=db.session.scalar(
            select(func.count()).select_from(User).where(User.role == "student")
        )
        or 0,
        lecturer_count=db.session.scalar(
            select(func.count()).select_from(User).where(User.role == "lecturer")
        )
        or 0,
        course_count=db.session.scalar(select(func.count()).select_from(Course)) or 0,
        assignment_count=db.session.scalar(select(func.count()).select_from(Assignment)) or 0,
    )


@admin_bp.get("/users")
@role_required("admin")
def users():
    users = db.session.scalars(select(User).order_by(User.full_name)).all()
    return render_template("admin/users.html", users=users)


@admin_bp.route("/users/new", methods=["GET", "POST"])
@role_required("admin")
def create_user():
    if request.method == "POST":
        values, password = read_user_form()
        error = validate_user_form(values, password)

        if error:
            flash(error, "danger")
        elif db.session.scalar(db.select(User).where(User.email == values["email"])):
            flash("A user with that email already exists.", "danger")
        else:
            user = User(**values)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("User created successfully.", "success")
            return redirect(url_for("admin.users"))

    return render_template("admin/user_form.html", roles=VALID_ROLES, user=None)


@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_user(user_id):
    user = db.get_or_404(User, user_id)

    if request.method == "POST":
        values, password = read_user_form()
        error = validate_user_form(values, password, password_required=False)
        email_in_use = db.session.scalar(
            db.select(User).where(User.email == values["email"], User.id != user.id)
        )

        if error:
            flash(error, "danger")
        elif email_in_use:
            flash("A user with that email already exists.", "danger")
        else:
            user.full_name = values["full_name"]
            user.email = values["email"]
            user.role = values["role"]
            if password:
                user.set_password(password)
            db.session.commit()
            flash("User updated successfully.", "success")
            return redirect(url_for("admin.users"))

    return render_template("admin/user_form.html", roles=VALID_ROLES, user=user)


@admin_bp.post("/users/<int:user_id>/delete")
@role_required("admin")
def delete_user(user_id):
    user = db.get_or_404(User, user_id)

    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing a user.", "warning")
    elif user.id == current_user.id:
        flash("You cannot delete your own account.", "warning")
    elif user_has_academic_records(user):
        flash("This user has related academic records and cannot be deleted.", "warning")
    else:
        db.session.delete(user)
        db.session.commit()
        flash("User deleted successfully.", "success")

    return redirect(url_for("admin.users"))


def read_user_form():
    return (
        {
            "full_name": request.form.get("full_name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "role": request.form.get("role", ""),
        },
        request.form.get("password", ""),
    )


def validate_user_form(values, password, password_required=True):
    if not values["full_name"] or not values["email"] or values["role"] not in VALID_ROLES:
        return "Complete all fields with a valid role."
    if password_required and not password:
        return "A password is required for a new user."
    if password and len(password) < 8:
        return "Password must be at least 8 characters long."
    return None


def user_has_academic_records(user):
    return any(
        (
            user.courses,
            user.enrollments,
            user.announcements,
            user.assignments_created,
            user.submissions,
            user.graded_submissions,
            user.discussions,
            user.comments,
            user.sent_messages,
            user.received_messages,
        )
    )
