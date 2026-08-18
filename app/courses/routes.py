from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from app.decorators import role_required
from app.extensions import db
from app.models import Course, User


courses_bp = Blueprint("courses", __name__)


@courses_bp.get("/courses")
@login_required
def list_courses():
    statement = select(Course).order_by(Course.code)
    if current_user.role == "lecturer":
        statement = statement.where(Course.lecturer_id == current_user.id)
    courses = db.session.scalars(statement).all()
    return render_template("courses/list.html", courses=courses)


@courses_bp.get("/courses/<int:course_id>")
@login_required
def course_detail(course_id):
    statement = select(Course).where(Course.id == course_id)
    if current_user.role == "lecturer":
        statement = statement.where(Course.lecturer_id == current_user.id)
    course = db.session.scalar(statement)
    if course is None:
        abort(404)
    return render_template("courses/detail.html", course=course)


@courses_bp.get("/admin/courses")
@role_required("admin")
def manage_courses():
    courses = db.session.scalars(select(Course).order_by(Course.code)).all()
    return render_template("courses/manage.html", courses=courses)


@courses_bp.route("/admin/courses/new", methods=["GET", "POST"])
@role_required("admin")
def create_course():
    lecturers = get_lecturers()
    if request.method == "POST":
        values, error = read_course_form()
        if error:
            flash(error, "danger")
        elif db.session.scalar(db.select(Course).where(Course.code == values["code"])):
            flash("A course with that code already exists.", "danger")
        else:
            db.session.add(Course(**values))
            db.session.commit()
            flash("Course created successfully.", "success")
            return redirect(url_for("courses.manage_courses"))
    return render_template("courses/form.html", course=None, lecturers=lecturers)


@courses_bp.route("/admin/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    course = db.get_or_404(Course, course_id)
    lecturers = get_lecturers()
    if request.method == "POST":
        values, error = read_course_form()
        duplicate = db.session.scalar(
            db.select(Course).where(Course.code == values["code"], Course.id != course.id)
        ) if values else None
        if error:
            flash(error, "danger")
        elif duplicate:
            flash("A course with that code already exists.", "danger")
        else:
            course.name = values["name"]
            course.code = values["code"]
            course.lecturer_id = values["lecturer_id"]
            db.session.commit()
            flash("Course updated successfully.", "success")
            return redirect(url_for("courses.manage_courses"))
    return render_template("courses/form.html", course=course, lecturers=lecturers)


@courses_bp.post("/admin/courses/<int:course_id>/delete")
@role_required("admin")
def delete_course(course_id):
    course = db.get_or_404(Course, course_id)
    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing a course.", "warning")
    elif course_has_related_records(course):
        flash("This course has related records and cannot be deleted.", "warning")
    else:
        db.session.delete(course)
        db.session.commit()
        flash("Course deleted successfully.", "success")
    return redirect(url_for("courses.manage_courses"))


def get_lecturers():
    return db.session.scalars(
        select(User).where(User.role == "lecturer").order_by(User.full_name)
    ).all()


def read_course_form():
    name = request.form.get("name", "").strip()
    code = request.form.get("code", "").strip().upper()
    lecturer_id = request.form.get("lecturer_id", type=int)
    lecturer = db.session.get(User, lecturer_id) if lecturer_id else None

    if not name or not code or lecturer is None or lecturer.role != "lecturer":
        return None, "Enter a course name, unique code, and valid lecturer."
    return {"name": name, "code": code, "lecturer_id": lecturer.id}, None


def course_has_related_records(course):
    return any((course.enrollments, course.announcements, course.assignments, course.discussions))
