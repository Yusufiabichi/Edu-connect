import unittest

from app import create_app
from app.extensions import db
from app.models import Comment, Course, Discussion, Enrollment, User


class DiscussionTests(unittest.TestCase):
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
            self.lecturer = self.add_user("Lecturer User", "lecturer@example.com", "lecturer")
            self.student = self.add_user("Student User", "student@example.com", "student")
            self.other_student = self.add_user("Other Student", "other@example.com", "student")
            course = Course(code="CSC301", name="Databases", lecturer_id=self.lecturer.id)
            hidden_course = Course(code="CSC302", name="Networks", lecturer_id=self.lecturer.id)
            db.session.add_all([course, hidden_course])
            db.session.flush()
            self.course_id = course.id
            self.hidden_course_id = hidden_course.id
            db.session.add(Enrollment(student_id=self.student.id, course_id=course.id))
            visible_discussion = Discussion(
                title="Normal forms",
                body="How should I choose a normal form?",
                course_id=course.id,
                author_id=self.student.id,
            )
            hidden_discussion = Discussion(
                title="Private networking question",
                body="This should not be visible.",
                course_id=hidden_course.id,
                author_id=self.other_student.id,
            )
            db.session.add_all([visible_discussion, hidden_discussion])
            db.session.flush()
            self.discussion_id = visible_discussion.id
            self.hidden_discussion_id = hidden_discussion.id
            comment = Comment(
                body="Use the simplest normal form that meets the requirement.",
                discussion_id=visible_discussion.id,
                author_id=self.lecturer.id,
            )
            db.session.add(comment)
            db.session.commit()
            self.comment_id = comment.id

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

    def test_student_sees_enrolled_course_discussions_and_can_create_and_comment(self):
        self.login("student@example.com")
        response = self.client.get("/discussions/")
        self.assertIn(b"Normal forms", response.data)
        self.assertNotIn(b"Private networking question", response.data)
        self.assertEqual(self.client.get(f"/discussions/{self.hidden_discussion_id}").status_code, 404)

        create_response = self.client.post(
            "/discussions/new",
            data={
                "course_id": self.course_id,
                "title": "Indexes",
                "content": "When should an index be used?",
            },
        )
        self.assertEqual(create_response.status_code, 302)
        with self.app.app_context():
            discussion = db.session.scalar(db.select(Discussion).where(Discussion.title == "Indexes"))
            discussion_id = discussion.id

        comment_response = self.client.post(
            f"/discussions/{discussion_id}/comments", data={"content": "I have an example."}
        )
        self.assertEqual(comment_response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(len(db.session.scalars(db.select(Comment)).all()), 2)

    def test_authors_can_delete_own_content_and_admin_can_moderate_any_content(self):
        self.login("student@example.com")
        self.assertEqual(
            self.client.post(f"/discussions/comments/{self.comment_id}/delete", data={"confirm": "yes"}).status_code,
            403,
        )
        self.client.post("/logout")
        self.login("admin@example.com")
        self.assertEqual(
            self.client.post(f"/discussions/comments/{self.comment_id}/delete", data={"confirm": "yes"}).status_code,
            302,
        )
        with self.app.app_context():
            self.assertIsNone(db.session.get(Comment, self.comment_id))

        delete_response = self.client.post(
            f"/discussions/{self.discussion_id}/delete", data={"confirm": "yes"}
        )
        self.assertEqual(delete_response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Discussion, self.discussion_id))

    def test_student_cannot_create_discussions_in_courses_without_enrollment(self):
        self.login("student@example.com")
        response = self.client.post(
            "/discussions/new",
            data={
                "course_id": self.hidden_course_id,
                "title": "Unauthorized topic",
                "content": "This should fail.",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"courses available to you", response.data)


if __name__ == "__main__":
    unittest.main()
