from app.extensions import db
from app.models import User


DEFAULT_ADMIN_EMAIL = "admin@educonnect.local"
DEFAULT_ADMIN_PASSWORD = "Admin123!"


def create_default_admin():
    """Create the development administrator once, if it does not yet exist."""
    admin = db.session.scalar(db.select(User).where(User.email == DEFAULT_ADMIN_EMAIL))
    if admin:
        return admin, False

    admin = User(
        full_name="EduConnect Administrator",
        email=DEFAULT_ADMIN_EMAIL,
        role="admin",
    )
    admin.set_password(DEFAULT_ADMIN_PASSWORD)
    db.session.add(admin)
    db.session.commit()
    return admin, True
