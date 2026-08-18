from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import select
from werkzeug.utils import secure_filename

from app.decorators import role_required
from app.extensions import db
from app.models import Assignment, Course, Enrollment, Submission


assignments_bp = Blueprint("assignments", __name__, url_prefix="/assignments")


@assignments_bp.get("/")
@login_required
def list_assignments():
    statement = select(Assignment).order_by(Assignment.due_date)
    if current_user.role == "student":
        enrolled_course_ids = select(Enrollment.course_id).where(
            Enrollment.student_id == current_user.id
        )
        statement = statement.where(Assignment.course_id.in_(enrolled_course_ids))
    elif current_user.role == "lecturer":
        statement = statement.join(Course).where(Course.lecturer_id == current_user.id)
    assignments = db.session.scalars(statement).all()
    return render_template("assignments/list.html", assignments=assignments)


@assignments_bp.get("/<int:assignment_id>")
@login_required
def assignment_detail(assignment_id):
    assignment = viewable_assignment_or_404(assignment_id)
    submission = None
    if current_user.role == "student":
        submission = db.session.scalar(
            select(Submission)
            .where(
                Submission.assignment_id == assignment.id,
                Submission.student_id == current_user.id,
            )
        )
    return render_template("assignments/detail.html", assignment=assignment, submission=submission)


@assignments_bp.get("/<int:assignment_id>/question-file")
@login_required
def download_question_file(assignment_id):
    assignment = viewable_assignment_or_404(assignment_id)
    if not assignment.question_file:
        abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"], assignment.question_file, as_attachment=True
    )


@assignments_bp.route("/lecturer/new", methods=["GET", "POST"])
@role_required("lecturer")
def create_assignment():
    courses = lecturer_courses()
    if request.method == "POST":
        values, error = read_assignment_form()
        if error:
            flash(error, "danger")
        else:
            filename, file_error = save_question_file(request.files.get("question_file"))
            if file_error:
                flash(file_error, "danger")
                return render_template("assignments/form.html", assignment=None, courses=courses)
            assignment = Assignment(
                **values, created_by_id=current_user.id, question_file=filename
            )
            db.session.add(assignment)
            db.session.commit()
            flash("Assignment created successfully.", "success")
            return redirect(url_for("lecturer.assignments"))
    return render_template("assignments/form.html", assignment=None, courses=courses)


@assignments_bp.route("/lecturer/<int:assignment_id>/edit", methods=["GET", "POST"])
@role_required("lecturer")
def edit_assignment(assignment_id):
    assignment = managed_assignment_or_404(assignment_id)
    courses = lecturer_courses()
    if request.method == "POST":
        values, error = read_assignment_form()
        if error:
            flash(error, "danger")
        else:
            filename, file_error = save_question_file(request.files.get("question_file"))
            if file_error:
                flash(file_error, "danger")
            else:
                old_filename = assignment.question_file
                assignment.title = values["title"]
                assignment.instructions = values["instructions"]
                assignment.due_date = values["due_date"]
                assignment.course_id = values["course_id"]
                if filename:
                    assignment.question_file = filename
                db.session.commit()
                if filename and old_filename:
                    remove_question_file(old_filename)
                flash("Assignment updated successfully.", "success")
                return redirect(url_for("lecturer.assignments"))
    return render_template("assignments/form.html", assignment=assignment, courses=courses)


@assignments_bp.post("/lecturer/<int:assignment_id>/delete")
@role_required("lecturer")
def delete_assignment(assignment_id):
    assignment = managed_assignment_or_404(assignment_id)
    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing an assignment.", "warning")
    elif assignment.submissions:
        flash("This assignment has submissions and cannot be deleted.", "warning")
    else:
        filename = assignment.question_file
        db.session.delete(assignment)
        db.session.commit()
        if filename:
            remove_question_file(filename)
        flash("Assignment deleted successfully.", "success")
    return redirect(url_for("lecturer.assignments"))


def lecturer_courses():
    return db.session.scalars(
        select(Course).where(Course.lecturer_id == current_user.id).order_by(Course.code)
    ).all()


def read_assignment_form():
    title = request.form.get("title", "").strip()
    instructions = request.form.get("description", "").strip()
    course_id = request.form.get("course_id", type=int)
    deadline_text = request.form.get("due_date", "").strip()
    course = db.session.get(Course, course_id) if course_id else None

    try:
        due_date = datetime.fromisoformat(deadline_text)
    except ValueError:
        due_date = None

    if not title or not instructions or course is None or due_date is None:
        return None, "Enter a title, description, valid deadline, and assigned course."
    if course.lecturer_id != current_user.id:
        return None, "You can only manage assignments in your assigned courses."
    if due_date <= datetime.utcnow():
        return None, "The deadline must be in the future."
    return {
        "title": title,
        "instructions": instructions,
        "due_date": due_date,
        "course_id": course.id,
    }, None


def save_question_file(file):
    if file is None or not file.filename:
        return None, None

    original_name = secure_filename(file.filename)
    extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if not original_name or extension not in current_app.config["ALLOWED_QUESTION_FILE_EXTENSIONS"]:
        return None, "Question files must be PDF, DOC, DOCX, or TXT files."

    filename = f"{uuid4().hex}_{original_name}"
    file.save(Path(current_app.config["UPLOAD_FOLDER"]) / filename)
    return filename, None


def remove_question_file(filename):
    upload_folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    file_path = (upload_folder / filename).resolve()
    if file_path.parent == upload_folder and file_path.is_file():
        file_path.unlink()


def managed_assignment_or_404(assignment_id):
    assignment = db.session.scalar(
        select(Assignment)
        .join(Course)
        .where(Assignment.id == assignment_id, Course.lecturer_id == current_user.id)
    )
    if assignment is None:
        abort(404)
    return assignment


def viewable_assignment_or_404(assignment_id):
    statement = select(Assignment).where(Assignment.id == assignment_id)
    if current_user.role == "student":
        enrolled_course_ids = select(Enrollment.course_id).where(
            Enrollment.student_id == current_user.id
        )
        statement = statement.where(Assignment.course_id.in_(enrolled_course_ids))
    elif current_user.role == "lecturer":
        statement = statement.join(Course).where(Course.lecturer_id == current_user.id)
    assignment = db.session.scalar(statement)
    if assignment is None:
        abort(404)
    return assignment
