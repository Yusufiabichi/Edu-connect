from flask import Blueprint, render_template
from flask_login import current_user
from sqlalchemy import func, select

from app.decorators import role_required
from app.extensions import db
from app.models import Announcement, Assignment, Enrollment, Submission


student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.get("/dashboard")
@role_required("student")
def dashboard():
    """Show progress information for courses in which the student is enrolled."""
    enrolled_course_ids = select(Enrollment.course_id).where(
        Enrollment.student_id == current_user.id
    )
    assignments = select(Assignment.id).where(Assignment.course_id.in_(enrolled_course_ids))

    assignment_count = db.session.scalar(
        select(func.count()).select_from(Assignment).where(Assignment.course_id.in_(enrolled_course_ids))
    )
    submitted_count = db.session.scalar(
        select(func.count()).select_from(Submission).where(
            Submission.student_id == current_user.id,
            Submission.assignment_id.in_(assignments),
        )
    )
    graded_assignment_count = db.session.scalar(
        select(func.count()).select_from(Submission).where(
            Submission.student_id == current_user.id,
            Submission.assignment_id.in_(assignments),
            Submission.score.is_not(None),
        )
    )
    average_score = db.session.scalar(
        select(func.avg(Submission.score)).where(
            Submission.student_id == current_user.id,
            Submission.assignment_id.in_(assignments),
            Submission.score.is_not(None),
        )
    )
    announcements = db.session.scalars(
        select(Announcement)
        .where(Announcement.course_id.in_(enrolled_course_ids))
        .order_by(Announcement.created_at.desc())
        .limit(5)
    ).all()

    return render_template(
        "student/dashboard.html",
        assignment_count=assignment_count or 0,
        submitted_count=submitted_count or 0,
        pending_count=max((assignment_count or 0) - (submitted_count or 0), 0),
        graded_assignment_count=graded_assignment_count or 0,
        average_score=average_score,
        announcements=announcements,
    )
