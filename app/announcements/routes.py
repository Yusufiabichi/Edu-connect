from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from app.decorators import role_required
from app.extensions import db
from app.models import Announcement, Course, Enrollment


announcements_bp = Blueprint("announcements", __name__, url_prefix="/announcements")


@announcements_bp.get("/")
@login_required
def list_announcements():
    statement = select(Announcement).order_by(Announcement.created_at.desc())
    if current_user.role == "student":
        enrolled_course_ids = select(Enrollment.course_id).where(
            Enrollment.student_id == current_user.id
        )
        statement = statement.where(Announcement.course_id.in_(enrolled_course_ids))
    elif current_user.role in ("admin", "lecturer"):
        statement = statement.where(Announcement.author_id == current_user.id)

    announcements = db.session.scalars(statement).all()
    return render_template("announcements/list.html", announcements=announcements)


@announcements_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "lecturer")
def create_announcement():
    courses = available_courses()
    if request.method == "POST":
        values, error = read_announcement_form()
        if error:
            flash(error, "danger")
        else:
            db.session.add(Announcement(**values, author_id=current_user.id))
            db.session.commit()
            flash("Announcement created successfully.", "success")
            return redirect(url_for("announcements.list_announcements"))
    return render_template("announcements/form.html", announcement=None, courses=courses)


@announcements_bp.route("/<int:announcement_id>/edit", methods=["GET", "POST"])
@role_required("admin", "lecturer")
def edit_announcement(announcement_id):
    announcement = authored_announcement_or_404(announcement_id)
    courses = available_courses()
    if request.method == "POST":
        values, error = read_announcement_form()
        if error:
            flash(error, "danger")
        else:
            announcement.title = values["title"]
            announcement.body = values["body"]
            announcement.course_id = values["course_id"]
            db.session.commit()
            flash("Announcement updated successfully.", "success")
            return redirect(url_for("announcements.list_announcements"))
    return render_template("announcements/form.html", announcement=announcement, courses=courses)


@announcements_bp.post("/<int:announcement_id>/delete")
@role_required("admin", "lecturer")
def delete_announcement(announcement_id):
    announcement = authored_announcement_or_404(announcement_id)
    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing an announcement.", "warning")
    else:
        db.session.delete(announcement)
        db.session.commit()
        flash("Announcement deleted successfully.", "success")
    return redirect(url_for("announcements.list_announcements"))


def available_courses():
    statement = select(Course).order_by(Course.code)
    if current_user.role == "lecturer":
        statement = statement.where(Course.lecturer_id == current_user.id)
    return db.session.scalars(statement).all()


def read_announcement_form():
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    course_id = request.form.get("course_id", type=int)
    course = db.session.get(Course, course_id) if course_id else None

    if not title or not body or course is None:
        return None, "Enter a title, content, and valid course."
    if current_user.role == "lecturer" and course.lecturer_id != current_user.id:
        return None, "You can only post announcements in your assigned courses."
    return {"title": title, "body": body, "course_id": course.id}, None


def authored_announcement_or_404(announcement_id):
    announcement = db.session.scalar(
        select(Announcement).where(
            Announcement.id == announcement_id,
            Announcement.author_id == current_user.id,
        )
    )
    if announcement is None:
        abort(404)
    return announcement
