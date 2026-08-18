"""Create the EduConnect SQLite database tables."""

from app import create_app
from app.extensions import db
from app.seed import DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD, create_default_admin
from sqlalchemy import inspect, text


app = create_app()

with app.app_context():
    inspector = inspect(db.engine)
    if "courses" in inspector.get_table_names():
        column_names = {column["name"] for column in inspector.get_columns("courses")}
        if "title" in column_names and "name" not in column_names:
            db.session.execute(text("ALTER TABLE courses RENAME COLUMN title TO name"))
            db.session.commit()
    if "assignments" in inspector.get_table_names():
        assignment_columns = {column["name"] for column in inspector.get_columns("assignments")}
        if "question_file" not in assignment_columns:
            db.session.execute(text("ALTER TABLE assignments ADD COLUMN question_file VARCHAR(255)"))
            db.session.commit()
    if "submissions" in inspector.get_table_names():
        submission_columns = {column["name"] for column in inspector.get_columns("submissions")}
        if "submitted_file" not in submission_columns:
            db.session.execute(text("ALTER TABLE submissions ADD COLUMN submitted_file VARCHAR(255)"))
            db.session.commit()
    db.create_all()
    _, created = create_default_admin()
    print("Database tables created successfully.")
    if created:
        print(f"Development admin created: {DEFAULT_ADMIN_EMAIL} / {DEFAULT_ADMIN_PASSWORD}")
    else:
        print(f"Development admin already exists: {DEFAULT_ADMIN_EMAIL}")
