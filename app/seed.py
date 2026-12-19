from app import db
from app.models import User


def create_default_admin():
    admin_email = "admin@emp.local"
    existing_admin = User.query.filter_by(email=admin_email).first()

    if not existing_admin:
        admin = User(
            name="System Admin",
            email=admin_email,
            role="Admin",
            is_active=True,
        )
        admin.set_password("Admin@123")
        db.session.add(admin)
        db.session.commit()