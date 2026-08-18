import unittest

from app import create_app
from app.extensions import db
from app.models import Message, User


class MessageTests(unittest.TestCase):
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
            self.first_user = self.add_user("Ada Student", "ada@example.com", "student")
            self.second_user = self.add_user("Lin Lecturer", "lin@example.com", "lecturer")
            self.inactive_user = self.add_user("Inactive User", "inactive@example.com", "student")
            self.inactive_user.is_active = False
            db.session.commit()
            self.first_user_id = self.first_user.id
            self.second_user_id = self.second_user.id
            self.inactive_user_id = self.inactive_user.id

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

    def test_user_can_select_recipient_send_and_view_conversation(self):
        self.login("ada@example.com")
        inbox = self.client.get("/messages/")
        self.assertIn(b"Lin Lecturer", inbox.data)
        self.assertNotIn(b"Inactive User", inbox.data)

        response = self.client.post(
            f"/messages/conversation/{self.second_user_id}",
            data={"subject": "Course question", "content": "Can you clarify the deadline?"},
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            message = db.session.scalar(db.select(Message))
            self.assertEqual(message.sender_id, self.first_user_id)
            self.assertEqual(message.recipient_id, self.second_user_id)
            self.assertEqual(message.subject, "Course question")
            self.assertIsNone(message.read_at)

        conversation = self.client.get(f"/messages/conversation/{self.second_user_id}")
        self.assertEqual(conversation.status_code, 200)
        self.assertIn(b"Ada Student", conversation.data)
        self.assertIn(b"Can you clarify the deadline?", conversation.data)

    def test_opening_conversation_marks_received_messages_as_read(self):
        with self.app.app_context():
            message = Message(
                sender_id=self.first_user_id,
                recipient_id=self.second_user_id,
                subject="Message",
                body="Please review this.",
            )
            db.session.add(message)
            db.session.commit()
            message_id = message.id

        self.login("lin@example.com")
        response = self.client.get(f"/messages/conversation/{self.first_user_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Please review this.", response.data)
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Message, message_id).read_at)

    def test_users_cannot_message_themselves_or_inactive_users(self):
        self.login("ada@example.com")
        self.assertEqual(self.client.get(f"/messages/conversation/{self.first_user_id}").status_code, 404)
        self.assertEqual(
            self.client.post(
                f"/messages/conversation/{self.inactive_user_id}", data={"content": "Hello"}
            ).status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
