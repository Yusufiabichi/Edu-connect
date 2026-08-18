import unittest
from datetime import datetime, timedelta

from app import create_app
from app.extensions import db
from app.models import Assignment, Course, User

class AdminDashboardTests(unittest.TestCase):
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
            lecturer = self.add_user("Lecturer User", "lecturer@example.com", "lecturer")
            self.student = self.add_user("Student User", "student@example.com", "student")
            course = Course(code="CSC601", name="Project Management", lecturer_id=lecturer.id)
            db.session.add(course)
            db.session.flush()
            db.session.add(
                Assignment(
                    title="Project Proposal",
                    instructions="Submit a proposal.",
                    due_date=datetime.utcnow() + timedelta(days=7),
                    course_id=course.id,
                    created_by_id=lecturer.id,
                )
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

    def test_admin_dashboard_displays_real_totals(self):
        self.login("admin@example.com")
        response = self.client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Total Students", response.data)
        self.assertIn(b"Total Lecturers", response.data)
        self.assertIn(b"Total Courses", response.data)
        self.assertIn(b"Total Assignments", response.data)
        self.assertIn(b">1</p>", response.data)

    def test_admin_can_list_create_edit_change_role_and_delete_a_user(self):
        self.login("admin@example.com")
        self.assertIn(b"Student User", self.client.get("/admin/users").data)

        create_response = self.client.post(
            "/admin/users/new",
            data={
                "full_name": "New User",
                "email": "new@example.com",
                "password": "NewPassword123!",
                "role": "student",
            },
        )
        self.assertEqual(create_response.status_code, 302)

        with self.app.app_context():
            new_user = db.session.scalar(db.select(User).where(User.email == "new@example.com"))
            new_user_id = new_user.id
            self.assertTrue(new_user.check_password("NewPassword123!"))

        edit_response = self.client.post(
            f"/admin/users/{new_user_id}/edit",
            data={
                "full_name": "Updated User",
                "email": "new@example.com",
                "password": "",
                "role": "lecturer",
            },
        )
        self.assertEqual(edit_response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(db.get_or_404(User, new_user_id).role, "lecturer")

        no_confirmation = self.client.post(f"/admin/users/{new_user_id}/delete")
        self.assertEqual(no_confirmation.status_code, 302)
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(User, new_user_id))

        delete_response = self.client.post(f"/admin/users/{new_user_id}/delete", data={"confirm": "yes"})
        self.assertEqual(delete_response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(User, new_user_id))

    def test_non_admins_cannot_access_admin_dashboard_or_user_management(self):
        self.login("student@example.com")
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/admin/users").status_code, 403)

if __name__ == "__main__":
    unittest.main()
