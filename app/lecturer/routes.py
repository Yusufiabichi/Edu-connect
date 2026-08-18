from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user
from sqlalchemy import func, select

from app.decorators import role_required
from app.extensions import db
from app.models import Announcement, Assignment, Course, Submission


lecturer_bp = Blueprint("lecturer", __name__, url_prefix="/lecturer")


def lecturer_course_ids():
    return select(Course.id).where(Course.lecturer_id == current_user.id)


@lecturer_bp.get("/dashboard")
@role_required("lecturer")
def dashboard():
    """Show a lecturer summary limited to courses they own."""
    course_ids = lecturer_course_ids()
    course_count = db.session.scalar(
        select(func.count()).select_from(Course).where(Course.lecturer_id == current_user.id)
    )
    assignment_count = db.session.scalar(
        select(func.count()).select_from(Assignment).where(Assignment.course_id.in_(course_ids))
    )
    pending_submission_count = db.session.scalar(
        select(func.count())
        .select_from(Submission)
        .join(Assignment)
        .where(
            Assignment.course_id.in_(course_ids),
            Submission.score.is_(None),
        )
    )
    announcements = db.session.scalars(
        select(Announcement)
        .where(Announcement.course_id.in_(course_ids))
        .order_by(Announcement.created_at.desc())
        .limit(5)
    ).all()

    return render_template(
        "lecturer/dashboard.html",
        course_count=course_count or 0,
        assignment_count=assignment_count or 0,
        pending_submission_count=pending_submission_count or 0,
        announcements=announcements,
    )


@lecturer_bp.get("/courses")
@role_required("lecturer")
def courses():
    courses = db.session.scalars(
        select(Course)
        .where(Course.lecturer_id == current_user.id)
        .order_by(Course.code)
    ).all()
    return render_template("lecturer/courses.html", courses=courses)


@lecturer_bp.get("/courses/<int:course_id>")
@role_required("lecturer")
def course_detail(course_id):
    course = db.session.scalar(
        select(Course).where(Course.id == course_id, Course.lecturer_id == current_user.id)
    )
    if course is None:
        abort(404)
    return render_template("lecturer/course_detail.html", course=course)


@lecturer_bp.get("/assignments")
@role_required("lecturer")
def assignments():
    assignments = db.session.scalars(
        select(Assignment)
        .where(Assignment.course_id.in_(lecturer_course_ids()))
        .order_by(Assignment.due_date)
    ).all()
    return render_template("lecturer/assignments.html", assignments=assignments)


@lecturer_bp.get("/assignments/<int:assignment_id>/submissions")
@role_required("lecturer")
def assignment_submissions(assignment_id):
    assignment = lecturer_assignment_or_404(assignment_id)
    submissions = db.session.scalars(
        select(Submission)
        .where(Submission.assignment_id == assignment.id)
        .order_by(Submission.submitted_at.desc())
    ).all()
    return render_template(
        "lecturer/submissions.html", assignment=assignment, submissions=submissions
    )


@lecturer_bp.get("/submissions/<int:submission_id>/file")
@role_required("lecturer")
def download_submission_file(submission_id):
    submission = lecturer_submission_or_404(submission_id)
    if not submission.submitted_file:
        abort(404)
    return send_from_directory(
        current_app.config["SUBMISSION_UPLOAD_FOLDER"],
        submission.submitted_file,
        as_attachment=True,
    )


@lecturer_bp.route("/submissions/<int:submission_id>/grade", methods=["GET", "POST"])
@role_required("lecturer")
def grade_submission(submission_id):
    submission = lecturer_submission_or_404(submission_id)
    if request.method == "POST":
        score, feedback, error = read_grade_form()
        if error:
            flash(error, "danger")
        else:
            submission.score = score
            submission.feedback = feedback
            submission.graded_at = datetime.utcnow()
            submission.graded_by_id = current_user.id
            db.session.commit()
            flash("Assignment graded successfully.", "success")
            return redirect(
                url_for("lecturer.assignment_submissions", assignment_id=submission.assignment_id)
            )
    return render_template("lecturer/grade_submission.html", submission=submission)


def lecturer_assignment_or_404(assignment_id):
    assignment = db.session.scalar(
        select(Assignment)
        .join(Course)
        .where(Assignment.id == assignment_id, Course.lecturer_id == current_user.id)
    )
    if assignment is None:
        abort(404)
    return assignment


def lecturer_submission_or_404(submission_id):
    submission = db.session.scalar(
        select(Submission)
        .join(Assignment)
        .join(Course)
        .where(Submission.id == submission_id, Course.lecturer_id == current_user.id)
    )
    if submission is None:
        abort(404)
    return submission


def read_grade_form():
    score_text = request.form.get("score", "").strip()
    feedback = request.form.get("feedback", "").strip()
    try:
        score = float(score_text)
    except ValueError:
        return None, None, "Enter a valid numeric score."
    if not 0 <= score <= 100:
        return None, None, "Score must be between 0 and 100."
    return score, feedback or None, None
