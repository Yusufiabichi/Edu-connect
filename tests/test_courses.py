import unittest

from app import create_app
from app.extensions import db
from app.models import Course, User


class CourseModuleTests(unittest.TestCase):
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
            self.admin = self.add_user("Admin User", "admin@example.com", "admin")
            self.lecturer = self.add_user("First Lecturer", "first@example.com", "lecturer")
            self.other_lecturer = self.add_user("Second Lecturer", "second@example.com", "lecturer")
            self.student = self.add_user("Student User", "student@example.com", "student")
            self.lecturer_id = self.lecturer.id
            self.other_lecturer_id = self.other_lecturer.id
            first_course = Course(code="CSC701", name="Research Methods", lecturer_id=self.lecturer.id)
            second_course = Course(code="CSC702", name="Distributed Systems", lecturer_id=self.other_lecturer.id)
            db.session.add_all([first_course, second_course])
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

    def test_admin_can_create_edit_assign_and_delete_course(self):
        self.login("admin@example.com")
        create_response = self.client.post(
            "/admin/courses/new",
            data={"name": "Computer Graphics", "code": "csc703", "lecturer_id": self.lecturer_id},
        )
        self.assertEqual(create_response.status_code, 302)

        with self.app.app_context():
            course = db.session.scalar(db.select(Course).where(Course.code == "CSC703"))
            course_id = course.id
            self.assertEqual(course.name, "Computer Graphics")
            self.assertEqual(course.lecturer_id, self.lecturer_id)

        edit_response = self.client.post(
            f"/admin/courses/{course_id}/edit",
            data={"name": "Advanced Graphics", "code": "CSC703", "lecturer_id": self.other_lecturer_id},
        )
        self.assertEqual(edit_response.status_code, 302)
        with self.app.app_context():
            course = db.session.get(Course, course_id)
            self.assertEqual(course.name, "Advanced Graphics")
            self.assertEqual(course.lecturer_id, self.other_lecturer_id)

        self.client.post(f"/admin/courses/{course_id}/delete")
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Course, course_id))

        delete_response = self.client.post(
            f"/admin/courses/{course_id}/delete", data={"confirm": "yes"}
        )
        self.assertEqual(delete_response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Course, course_id))

    def test_students_see_available_courses_and_lecturers_see_only_theirs(self):
        self.login("student@example.com")
        student_response = self.client.get("/courses")
        self.assertIn(b"CSC701", student_response.data)
        self.assertIn(b"CSC702", student_response.data)

        self.client.post("/logout")
        self.login("first@example.com")
        lecturer_response = self.client.get("/courses")
        self.assertIn(b"CSC701", lecturer_response.data)
        self.assertNotIn(b"CSC702", lecturer_response.data)

    def test_non_admins_cannot_manage_courses(self):
        self.login("student@example.com")
        self.assertEqual(self.client.get("/admin/courses").status_code, 403)
        self.assertEqual(self.client.post("/admin/courses/new", data={}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
