import unittest
from datetime import datetime, timedelta

from app import create_app
from app.extensions import db
from app.models import Announcement, Assignment, Course, Enrollment, Submission, User


class StudentDashboardTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()
            self.student = self.add_user("Ada Student", "ada@example.com", "student")
            self.other_student = self.add_user("Other Student", "other@example.com", "student")
            self.lecturer = self.add_user("Lin Lecturer", "lin@example.com", "lecturer")

            course = Course(code="CSC401", name="Software Engineering", lecturer_id=self.lecturer.id)
            other_course = Course(code="CSC402", name="Networks", lecturer_id=self.lecturer.id)
            db.session.add_all([course, other_course])
            db.session.flush()
            db.session.add(Enrollment(student_id=self.student.id, course_id=course.id))

            first_assignment = Assignment(
                title="Design Document",
                instructions="Submit a design document.",
                due_date=datetime.utcnow() + timedelta(days=7),
                course_id=course.id,
                created_by_id=self.lecturer.id,
            )
            second_assignment = Assignment(
                title="Test Plan",
                instructions="Submit a test plan.",
                due_date=datetime.utcnow() + timedelta(days=14),
                course_id=course.id,
                created_by_id=self.lecturer.id,
            )
            hidden_assignment = Assignment(
                title="Private Assignment",
                instructions="Not for Ada.",
                due_date=datetime.utcnow() + timedelta(days=7),
                course_id=other_course.id,
                created_by_id=self.lecturer.id,
            )
            db.session.add_all([first_assignment, second_assignment, hidden_assignment])
            db.session.flush()
            db.session.add(
                Submission(
                    assignment_id=first_assignment.id,
                    student_id=self.student.id,
                    content="My design.",
                    score=80,
                    graded_by_id=self.lecturer.id,
                    graded_at=datetime.utcnow(),
                )
            )
            db.session.add_all(
                [
                    Announcement(
                        title="Course update",
                        body="Read chapter one.",
                        course_id=course.id,
                        author_id=self.lecturer.id,
                    ),
                    Announcement(
                        title="Private update",
                        body="This must not be shown.",
                        course_id=other_course.id,
                        author_id=self.lecturer.id,
                    ),
                ]
            )
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def add_user(self, full_name, email, role):
        user = User(full_name=full_name, email=email, role=role)
        user.set_password("Password123!")
        db.session.add(user)
        db.session.flush()
        return user

    def login(self, email, password="Password123!"):
        return self.client.post("/login", data={"email": email, "password": password})

    def test_dashboard_uses_enrolled_course_data_only(self):
        self.login("ada@example.com")
        response = self.client.get("/student/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Welcome, Ada Student", response.data)
        self.assertIn(b">2</p>", response.data)
        self.assertIn(b">1</p>", response.data)
        self.assertIn(b"Academic Progress", response.data)
        self.assertIn(b"Graded", response.data)
        self.assertIn(b"80.0", response.data)
        self.assertIn(b"Course update", response.data)
        self.assertNotIn(b"Private Assignment", response.data)
        self.assertNotIn(b"Private update", response.data)

    def test_empty_dashboard_has_zeroes_and_empty_state(self):
        self.login("other@example.com")
        response = self.client.get("/student/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No announcements are available", response.data)
        self.assertIn(b"Average Score", response.data)

    def test_non_students_cannot_access_dashboard(self):
        self.login("lin@example.com")
        response = self.client.get("/student/dashboard")
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
