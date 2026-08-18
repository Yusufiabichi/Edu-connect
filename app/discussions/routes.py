from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from app.extensions import db
from app.models import Comment, Course, Discussion, Enrollment


discussions_bp = Blueprint("discussions", __name__, url_prefix="/discussions")


@discussions_bp.get("/")
@login_required
def list_discussions():
    statement = select(Discussion).order_by(Discussion.created_at.desc())
    if current_user.role == "student":
        statement = statement.where(Discussion.course_id.in_(enrolled_course_ids()))
    elif current_user.role == "lecturer":
        statement = statement.join(Course).where(Course.lecturer_id == current_user.id)
    discussions = db.session.scalars(statement).all()
    return render_template("discussions/list.html", discussions=discussions)


@discussions_bp.route("/new", methods=["GET", "POST"])
@login_required
def create_discussion():
    courses = available_courses()
    if request.method == "POST":
        values, error = read_discussion_form()
        if error:
            flash(error, "danger")
        else:
            db.session.add(Discussion(**values, author_id=current_user.id))
            db.session.commit()
            flash("Discussion created successfully.", "success")
            return redirect(url_for("discussions.list_discussions"))
    return render_template("discussions/form.html", courses=courses)


@discussions_bp.get("/<int:discussion_id>")
@login_required
def discussion_detail(discussion_id):
    discussion = viewable_discussion_or_404(discussion_id)
    comments = db.session.scalars(
        select(Comment)
        .where(Comment.discussion_id == discussion.id)
        .order_by(Comment.created_at.asc())
    ).all()
    return render_template("discussions/detail.html", discussion=discussion, comments=comments)


@discussions_bp.post("/<int:discussion_id>/comments")
@login_required
def add_comment(discussion_id):
    discussion = viewable_discussion_or_404(discussion_id)
    body = request.form.get("content", "").strip()
    if not body:
        flash("Enter a comment before posting.", "danger")
    else:
        db.session.add(Comment(body=body, discussion_id=discussion.id, author_id=current_user.id))
        db.session.commit()
        flash("Comment added successfully.", "success")
    return redirect(url_for("discussions.discussion_detail", discussion_id=discussion.id))


@discussions_bp.post("/<int:discussion_id>/delete")
@login_required
def delete_discussion(discussion_id):
    discussion = viewable_discussion_or_404(discussion_id)
    if not can_moderate(discussion.author_id):
        abort(403)
    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing a discussion.", "warning")
    else:
        for comment in discussion.comments:
            db.session.delete(comment)
        db.session.delete(discussion)
        db.session.commit()
        flash("Discussion deleted successfully.", "success")
    return redirect(url_for("discussions.list_discussions"))


@discussions_bp.post("/comments/<int:comment_id>/delete")
@login_required
def delete_comment(comment_id):
    comment = db.session.get(Comment, comment_id)
    if comment is None:
        abort(404)
    discussion = viewable_discussion_or_404(comment.discussion_id)
    if not can_moderate(comment.author_id):
        abort(403)
    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing a comment.", "warning")
    else:
        db.session.delete(comment)
        db.session.commit()
        flash("Comment deleted successfully.", "success")
    return redirect(url_for("discussions.discussion_detail", discussion_id=discussion.id))


def enrolled_course_ids():
    return select(Enrollment.course_id).where(Enrollment.student_id == current_user.id)


def available_courses():
    statement = select(Course).order_by(Course.code)
    if current_user.role == "student":
        statement = statement.where(Course.id.in_(enrolled_course_ids()))
    elif current_user.role == "lecturer":
        statement = statement.where(Course.lecturer_id == current_user.id)
    return db.session.scalars(statement).all()


def read_discussion_form():
    title = request.form.get("title", "").strip()
    body = request.form.get("content", "").strip()
    course_id = request.form.get("course_id", type=int)
    course = db.session.get(Course, course_id) if course_id else None
    if not title or not body or course is None:
        return None, "Enter a title, content, and valid course."
    if not user_can_access_course(course):
        return None, "You can only create discussions in courses available to you."
    return {"title": title, "body": body, "course_id": course.id}, None


def viewable_discussion_or_404(discussion_id):
    statement = select(Discussion).where(Discussion.id == discussion_id)
    if current_user.role == "student":
        statement = statement.where(Discussion.course_id.in_(enrolled_course_ids()))
    elif current_user.role == "lecturer":
        statement = statement.join(Course).where(Course.lecturer_id == current_user.id)
    discussion = db.session.scalar(statement)
    if discussion is None:
        abort(404)
    return discussion


def user_can_access_course(course):
    if current_user.role == "admin":
        return True
    if current_user.role == "lecturer":
        return course.lecturer_id == current_user.id
    return db.session.scalar(
        select(Enrollment.id).where(
            Enrollment.student_id == current_user.id, Enrollment.course_id == course.id
        )
    ) is not None


def can_moderate(author_id):
    return current_user.role == "admin" or author_id == current_user.id
