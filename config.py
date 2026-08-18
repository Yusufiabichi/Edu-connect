import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Application settings for local development."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-this-secret-key")
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{BASE_DIR / 'instance' / 'educonnect.db'}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = BASE_DIR / "instance" / "question_files"
    SUBMISSION_UPLOAD_FOLDER = BASE_DIR / "instance" / "submission_files"
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    ALLOWED_QUESTION_FILE_EXTENSIONS = {"pdf", "doc", "docx", "txt"}
