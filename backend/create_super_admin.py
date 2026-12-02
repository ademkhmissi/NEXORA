"""Create the first super_admin account (idempotent).

The app has no sign-up path for the platform owner, so on a brand-new
database nobody could log in to approve school registrations. Run once:

    cd backend
    python create_super_admin.py

Reads SUPER_ADMIN_EMAIL (required), SUPER_ADMIN_PASSWORD (asked
interactively if missing) and SUPER_ADMIN_NAME (optional) from the
environment / .env. DATABASE_URL must point at the target database.
"""
import os
import sys
from getpass import getpass

from app.database import SessionLocal, engine, Base
from app import models
from app.security import get_password_hash

PLATFORM_NAME = "NEXORA Platform"


def main() -> int:
    email = (os.getenv("SUPER_ADMIN_EMAIL") or "").strip().lower()
    if not email:
        print("SUPER_ADMIN_EMAIL is not set.")
        return 1

    password = os.getenv("SUPER_ADMIN_PASSWORD") or getpass("Password (min 8 chars): ")
    if len(password) < 8:
        print("Password must contain at least 8 characters.")
        return 1
    full_name = os.getenv("SUPER_ADMIN_NAME", "Super Admin")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(models.User).filter(models.User.email == email).first():
            print(f"A user with email {email} already exists. Nothing to do.")
            return 0

        # users.establishment_id is NOT NULL, so the super_admin needs a home.
        platform = (
            db.query(models.Establishment)
            .filter(models.Establishment.name == PLATFORM_NAME)
            .first()
        )
        if platform is None:
            platform = models.Establishment(name=PLATFORM_NAME)
            db.add(platform)
            db.flush()

        db.add(
            models.User(
                establishment_id=platform.id,
                full_name=full_name,
                email=email,
                password_hash=get_password_hash(password),
                role="super_admin",
                is_active=True,
            )
        )
        db.commit()
        print(f"super_admin created: {email}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
