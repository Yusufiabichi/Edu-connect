import unittest

from app import create_app
from app.extensions import db
from app.models import Announcement, Course, Enrollment, User


class AnnouncementTests(unittest.TestCase):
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
            self.admin_id = self.admin.id
            self.lecturer_id = self.lecturer.id
            self.other_lecturer_id = self.other_lecturer.id
            self.student_id = self.student.id

            first_course = Course(code="CSC801", name="Artificial Intelligence", lecturer_id=self.lecturer_id)
            second_course = Course(code="CSC802", name="Cyber Security", lecturer_id=self.other_lecturer_id)
            db.session.add_all([first_course, second_course])
            db.session.flush()
            self.first_course_id = first_course.id
            self.second_course_id = second_course.id
            db.session.add(Enrollment(student_id=self.student_id, course_id=self.first_course_id))
            visible = Announcement(
                title="AI Update",
                body="Bring your project proposal.",
                course_id=self.first_course_id,
                author_id=self.lecturer_id,
            )
            hidden = Announcement(
                title="Security Update",
                body="This is not for the enrolled student.",
                course_id=self.second_course_id,
                author_id=self.other_lecturer_id,
            )
            db.session.add_all([visible, hidden])
            db.session.flush()
            self.hidden_announcement_id = hidden.id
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

    def test_student_sees_announcements_for_enrolled_courses_only(self):
        self.login("student@example.com")
        response = self.client.get("/announcements/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"AI Update", response.data)
        self.assertIn(b"First Lecturer", response.data)
        self.assertNotIn(b"Security Update", response.data)

    def test_lecturer_can_create_edit_and_delete_own_announcement(self):
        self.login("first@example.com")
        create_response = self.client.post(
            "/announcements/new",
            data={
                "course_id": self.first_course_id,
                "title": "New AI Notice",
                "body": "Read the assignment brief.",
            },
        )
        self.assertEqual(create_response.status_code, 302)

        with self.app.app_context():
            announcement = db.session.scalar(
                db.select(Announcement).where(Announcement.title == "New AI Notice")
            )
            announcement_id = announcement.id

        edit_response = self.client.post(
            f"/announcements/{announcement_id}/edit",
            data={
                "course_id": self.first_course_id,
                "title": "Updated AI Notice",
                "body": "Read the updated assignment brief.",
            },
        )
        self.assertEqual(edit_response.status_code, 302)

        self.client.post(f"/announcements/{announcement_id}/delete")
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Announcement, announcement_id))

        delete_response = self.client.post(
            f"/announcements/{announcement_id}/delete", data={"confirm": "yes"}
        )
        self.assertEqual(delete_response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Announcement, announcement_id))

    def test_admin_can_create_and_non_authors_cannot_edit_other_announcements(self):
        self.login("admin@example.com")
        create_response = self.client.post(
            "/announcements/new",
            data={
                "course_id": self.second_course_id,
                "title": "Department Notice",
                "body": "The lab opens at 8am.",
            },
        )
        self.assertEqual(create_response.status_code, 302)

        self.client.post("/logout")
        self.login("first@example.com")
        self.assertEqual(
            self.client.get(f"/announcements/{self.hidden_announcement_id}/edit").status_code, 404
        )

    def test_students_cannot_create_announcements(self):
        self.login("student@example.com")
        response = self.client.post("/announcements/new", data={})
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
