import io
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import Assignment, Course, Enrollment, User


class AssignmentTests(unittest.TestCase):
    def setUp(self):
        self.upload_directory = tempfile.TemporaryDirectory()
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "UPLOAD_FOLDER": self.upload_directory.name,
            }
        )
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()
            self.lecturer = self.add_user("First Lecturer", "first@example.com", "lecturer")
            self.other_lecturer = self.add_user(
                "Second Lecturer", "second@example.com", "lecturer"
            )
            self.student = self.add_user("Student User", "student@example.com", "student")
            self.lecturer_id = self.lecturer.id
            self.other_lecturer_id = self.other_lecturer.id

            self.course = Course(
                code="CSC901", name="Software Testing", lecturer_id=self.lecturer.id
            )
            self.other_course = Course(
                code="CSC902", name="Information Security", lecturer_id=self.other_lecturer.id
            )
            db.session.add_all([self.course, self.other_course])
            db.session.flush()
            self.course_id = self.course.id
            self.other_course_id = self.other_course.id
            db.session.add(Enrollment(student_id=self.student.id, course_id=self.course.id))
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.upload_directory.cleanup()

    def add_user(self, full_name, email, role):
        user = User(full_name=full_name, email=email, role=role)
        user.set_password("Password123!")
        db.session.add(user)
        db.session.flush()
        return user

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": "Password123!"})

    def assignment_data(self, **overrides):
        data = {
            "course_id": self.course_id,
            "title": "Unit testing plan",
            "description": "Write tests for the authentication module.",
            "due_date": (datetime.utcnow() + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M"),
        }
        data.update(overrides)
        return data

    def test_lecturer_can_create_edit_and_delete_assignment_with_question_file(self):
        self.login("first@example.com")
        response = self.client.post(
            "/assignments/lecturer/new",
            data=self.assignment_data(question_file=(io.BytesIO(b"Question one"), "brief.pdf")),
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            assignment = db.session.scalar(db.select(Assignment))
            assignment_id = assignment.id
            first_filename = assignment.question_file
            self.assertTrue((Path(self.upload_directory.name) / first_filename).is_file())

        response = self.client.post(
            f"/assignments/lecturer/{assignment_id}/edit",
            data=self.assignment_data(
                title="Updated testing plan",
                question_file=(io.BytesIO(b"Question two"), "updated.txt"),
            ),
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            assignment = db.session.get(Assignment, assignment_id)
            self.assertEqual(assignment.title, "Updated testing plan")
            self.assertNotEqual(assignment.question_file, first_filename)
            self.assertFalse((Path(self.upload_directory.name) / first_filename).exists())
            current_filename = assignment.question_file

        response = self.client.post(f"/assignments/lecturer/{assignment_id}/delete", data={"confirm": "yes"})
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Assignment, assignment_id))
        self.assertFalse((Path(self.upload_directory.name) / current_filename).exists())

    def test_invalid_form_or_file_does_not_create_assignment_or_save_file(self):
        self.login("first@example.com")
        invalid_form = self.client.post(
            "/assignments/lecturer/new",
            data=self.assignment_data(
                title="", question_file=(io.BytesIO(b"Question"), "brief.pdf")
            ),
            content_type="multipart/form-data",
        )
        invalid_file = self.client.post(
            "/assignments/lecturer/new",
            data=self.assignment_data(question_file=(io.BytesIO(b"Program"), "brief.exe")),
            content_type="multipart/form-data",
        )

        self.assertEqual(invalid_form.status_code, 200)
        self.assertEqual(invalid_file.status_code, 200)
        with self.app.app_context():
            self.assertEqual(len(db.session.scalars(db.select(Assignment)).all()), 0)
        self.assertEqual(list(Path(self.upload_directory.name).iterdir()), [])

    def test_students_only_see_and_download_assignments_for_enrolled_courses(self):
        with self.app.app_context():
            visible = Assignment(
                title="Visible assignment",
                instructions="Complete this task.",
                due_date=datetime.utcnow() + timedelta(days=5),
                course_id=self.course_id,
                created_by_id=self.lecturer_id,
                question_file="visible.txt",
            )
            hidden = Assignment(
                title="Hidden assignment",
                instructions="This is for another course.",
                due_date=datetime.utcnow() + timedelta(days=5),
                course_id=self.other_course_id,
                created_by_id=self.other_lecturer_id,
            )
            db.session.add_all([visible, hidden])
            db.session.flush()
            hidden_id = hidden.id
            db.session.commit()
            (Path(self.upload_directory.name) / "visible.txt").write_text("Question")

        self.login("student@example.com")
        response = self.client.get("/assignments/")
        self.assertIn(b"Visible assignment", response.data)
        self.assertNotIn(b"Hidden assignment", response.data)
        download_response = self.client.get("/assignments/1/question-file")
        self.assertEqual(download_response.status_code, 200)
        download_response.close()
        self.assertEqual(self.client.get(f"/assignments/{hidden_id}").status_code, 404)

    def test_lecturers_cannot_manage_assignments_in_other_courses(self):
        with self.app.app_context():
            assignment = Assignment(
                title="Other lecturer assignment",
                instructions="Protected assignment.",
                due_date=datetime.utcnow() + timedelta(days=5),
                course_id=self.other_course_id,
                created_by_id=self.other_lecturer_id,
            )
            db.session.add(assignment)
            db.session.commit()
            assignment_id = assignment.id

        self.login("first@example.com")
        self.assertEqual(self.client.get(f"/assignments/lecturer/{assignment_id}/edit").status_code, 404)
        self.assertEqual(
            self.client.post(
                "/assignments/lecturer/new",
                data=self.assignment_data(course_id=self.other_course_id),
            ).status_code,
            200,
        )


if __name__ == "__main__":
    unittest.main()
