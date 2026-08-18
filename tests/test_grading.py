import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import Assignment, Course, Enrollment, Submission, User


class GradingTests(unittest.TestCase):
    def setUp(self):
        self.submission_directory = tempfile.TemporaryDirectory()
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SUBMISSION_UPLOAD_FOLDER": self.submission_directory.name,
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
            course = Course(code="CSC601", name="Programming", lecturer_id=self.lecturer.id)
            other_course = Course(
                code="CSC602", name="Databases", lecturer_id=self.other_lecturer.id
            )
            db.session.add_all([course, other_course])
            db.session.flush()
            db.session.add(Enrollment(student_id=self.student.id, course_id=course.id))
            assignment = Assignment(
                title="Testing task",
                instructions="Test the application.",
                due_date=datetime.utcnow() + timedelta(days=7),
                course_id=course.id,
                created_by_id=self.lecturer.id,
            )
            other_assignment = Assignment(
                title="Private task",
                instructions="Not yours.",
                due_date=datetime.utcnow() + timedelta(days=7),
                course_id=other_course.id,
                created_by_id=self.other_lecturer.id,
            )
            db.session.add_all([assignment, other_assignment])
            db.session.flush()
            submission = Submission(
                assignment_id=assignment.id,
                student_id=self.student.id,
                content="My completed work.",
                submitted_file="solution.txt",
            )
            other_submission = Submission(
                assignment_id=other_assignment.id,
                student_id=self.student.id,
                content="Other work.",
            )
            db.session.add_all([submission, other_submission])
            db.session.commit()
            self.assignment_id = assignment.id
            self.submission_id = submission.id
            self.other_submission_id = other_submission.id
            (Path(self.submission_directory.name) / "solution.txt").write_text("solution")

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.submission_directory.cleanup()

    def add_user(self, full_name, email, role):
        user = User(full_name=full_name, email=email, role=role)
        user.set_password("Password123!")
        db.session.add(user)
        db.session.flush()
        return user

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": "Password123!"})

    def test_lecturer_can_review_download_and_grade_own_submission(self):
        self.login("first@example.com")
        response = self.client.get(f"/lecturer/assignments/{self.assignment_id}/submissions")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Student User", response.data)
        download_response = self.client.get(f"/lecturer/submissions/{self.submission_id}/file")
        self.assertEqual(download_response.status_code, 200)
        download_response.close()

        response = self.client.post(
            f"/lecturer/submissions/{self.submission_id}/grade",
            data={"score": "82.5", "feedback": "Good test coverage."},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Assignment graded successfully.", response.data)
        with self.app.app_context():
            submission = db.session.get(Submission, self.submission_id)
            self.assertEqual(submission.score, 82.5)
            self.assertEqual(submission.feedback, "Good test coverage.")
            self.assertIsNotNone(submission.graded_at)
            self.assertEqual(submission.graded_by_id, self.lecturer_id)

    def test_grade_score_is_validated_and_other_lecturer_submissions_are_hidden(self):
        self.login("first@example.com")
        invalid = self.client.post(
            f"/lecturer/submissions/{self.submission_id}/grade", data={"score": "101"}
        )
        self.assertEqual(invalid.status_code, 200)
        self.assertIn(b"Score must be between 0 and 100", invalid.data)
        self.assertEqual(
            self.client.get(f"/lecturer/submissions/{self.other_submission_id}/grade").status_code, 404
        )

    def test_student_can_view_grade_and_feedback_on_assignment_detail(self):
        with self.app.app_context():
            submission = db.session.get(Submission, self.submission_id)
            submission.score = 75
            submission.feedback = "Clear solution."
            db.session.commit()

        self.login("student@example.com")
        response = self.client.get(f"/assignments/{self.assignment_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"75.0", response.data)
        self.assertIn(b"Clear solution.", response.data)


if __name__ == "__main__":
    unittest.main()
