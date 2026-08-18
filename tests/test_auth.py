import unittest

from app import create_app
from app.extensions import db
from app.models import User
from app.seed import DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD, create_default_admin


class AuthenticationTests(unittest.TestCase):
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
            create_default_admin()
            self.add_user("Student User", "student@example.com", "student")
            self.add_user("Lecturer User", "lecturer@example.com", "lecturer")

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def add_user(self, full_name, email, role):
        user = User(full_name=full_name, email=email, role=role)
        user.set_password("Password123!")
        db.session.add(user)
        db.session.commit()

    def login(self, email, password):
        return self.client.post("/login", data={"email": email, "password": password})

    def test_valid_login_works(self):
        response = self.login(DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/account")

    def test_invalid_password_fails(self):
        response = self.login(DEFAULT_ADMIN_EMAIL, "wrong-password")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Invalid email or password.", response.data)

    def test_logout_works(self):
        self.login("student@example.com", "Password123!")
        response = self.client.post("/logout")
        self.assertEqual(response.status_code, 302)
        protected_response = self.client.get("/account")
        self.assertEqual(protected_response.status_code, 302)
        self.assertIn("/login", protected_response.headers["Location"])

    def test_unauthenticated_users_cannot_access_protected_pages(self):
        response = self.client.get("/account")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_student_cannot_access_lecturer_or_admin_routes(self):
        self.login("student@example.com", "Password123!")
        self.assertEqual(self.client.get("/lecturer/area").status_code, 403)
        self.assertEqual(self.client.get("/admin/area").status_code, 403)

    def test_lecturer_cannot_access_admin_routes(self):
        self.login("lecturer@example.com", "Password123!")
        self.assertEqual(self.client.get("/admin/area").status_code, 403)

    def test_admin_can_create_user_with_hashed_password(self):
        self.login(DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD)
        response = self.client.post(
            "/admin/users/new",
            data={
                "full_name": "New Student",
                "email": "new.student@example.com",
                "password": "NewPassword123!",
                "role": "student",
            },
        )
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            user = db.session.scalar(
                db.select(User).where(User.email == "new.student@example.com")
            )
            self.assertIsNotNone(user)
            self.assertNotEqual(user.password_hash, "NewPassword123!")
            self.assertTrue(user.check_password("NewPassword123!"))


if __name__ == "__main__":
    unittest.main()
