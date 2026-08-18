import unittest
from datetime import datetime, timedelta

from app import create_app
from app.extensions import db
from app.models import Announcement, Assignment, Course, Submission, User


class LecturerDashboardTests(unittest.TestCase):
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
            self.lecturer = self.add_user("Grace Lecturer", "grace@example.com", "lecturer")
            self.other_lecturer = self.add_user("Other Lecturer", "other@example.com", "lecturer")
            self.student = self.add_user("Student User", "student@example.com", "student")
            self.admin = self.add_user("Admin User", "admin@example.com", "admin")

            self.course = Course(code="CSC501", name="Algorithms", lecturer_id=self.lecturer.id)
            self.other_course = Course(code="CSC502", name="Databases", lecturer_id=self.other_lecturer.id)
            db.session.add_all([self.course, self.other_course])
            db.session.flush()
            self.other_course_id = self.other_course.id

            assignment = Assignment(
                title="Algorithm Analysis",
                instructions="Analyse the algorithm.",
                due_date=datetime.utcnow() + timedelta(days=7),
                course_id=self.course.id,
                created_by_id=self.lecturer.id,
            )
            other_assignment = Assignment(
                title="Database Design",
                instructions="Design a schema.",
                due_date=datetime.utcnow() + timedelta(days=8),
                course_id=self.other_course.id,
                created_by_id=self.other_lecturer.id,
            )
            db.session.add_all([assignment, other_assignment])
            db.session.flush()
            db.session.add_all(
                [
                    Submission(assignment_id=assignment.id, student_id=self.student.id, content="Pending"),
                    Submission(
                        assignment_id=assignment.id,
                        student_id=self.admin.id,
                        content="Graded",
                        score=90,
                        graded_by_id=self.lecturer.id,
                    ),
                    Submission(assignment_id=other_assignment.id, student_id=self.student.id, content="Hidden"),
                    Announcement(
                        title="Algorithms update",
                        body="Read chapter two.",
                        course_id=self.course.id,
                        author_id=self.lecturer.id,
                    ),
                    Announcement(
                        title="Database update",
                        body="This is not Grace's course.",
                        course_id=self.other_course.id,
                        author_id=self.other_lecturer.id,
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

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": "Password123!"})

    def test_dashboard_and_lists_are_limited_to_lecturer_courses(self):
        self.login("grace@example.com")
        dashboard = self.client.get("/lecturer/dashboard")
        courses = self.client.get("/lecturer/courses")
        assignments = self.client.get("/lecturer/assignments")

        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Welcome, Grace Lecturer", dashboard.data)
        self.assertIn(b"Algorithms update", dashboard.data)
        self.assertNotIn(b"Database update", dashboard.data)
        self.assertIn(b"CSC501", courses.data)
        self.assertNotIn(b"CSC502", courses.data)
        self.assertIn(b"Algorithm Analysis", assignments.data)
        self.assertNotIn(b"Database Design", assignments.data)

    def test_lecturer_cannot_access_other_lecturer_course(self):
        self.login("grace@example.com")
        response = self.client.get(f"/lecturer/courses/{self.other_course_id}")
        self.assertEqual(response.status_code, 404)

    def test_non_lecturers_cannot_access_lecturer_dashboard(self):
        self.login("student@example.com")
        self.assertEqual(self.client.get("/lecturer/dashboard").status_code, 403)

    def test_lecturer_cannot_access_admin_functionality(self):
        self.login("grace@example.com")
        self.assertEqual(self.client.get("/admin/users/new").status_code, 403)


if __name__ == "__main__":
    unittest.main()
