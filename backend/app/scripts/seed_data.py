"""Seed the minimum accounts needed to sign in for the first time.

Creates (only when missing):
  - an administrator: admin@drvisionai.local
  - screening staff:  operator@drvisionai.local

Both use Config.DEFAULT_STAFF_PASSWORD (default "ChangeMe-2026"). Change the
passwords after the first login. No patients or screenings are created.

Run via:  python -m app.scripts.seed_data
"""
from app.config import Config
from app.db import db
from app.models import RoleEnum, User
from app.utils.security import hash_password


def seed(app):
    with app.app_context():
        password = Config.DEFAULT_STAFF_PASSWORD or "ChangeMe-2026"
        created = []

        if not User.query.filter_by(role=RoleEnum.ADMIN.value).first():
            db.session.add(User(
                name="Clinic Admin",
                email="admin@drvisionai.local",
                role=RoleEnum.ADMIN.value,
                password_hash=hash_password(password),
                is_active=True,
            ))
            created.append("admin@drvisionai.local")

        if not User.query.filter_by(email="operator@drvisionai.local").first():
            db.session.add(User(
                name="Screening Operator",
                email="operator@drvisionai.local",
                role=RoleEnum.STAFF.value,
                password_hash=hash_password(password),
                is_active=True,
            ))
            created.append("operator@drvisionai.local")

        db.session.commit()
        if created:
            print("Seed complete: " + ", ".join(created))
        else:
            print("Seed skipped: accounts already exist.")
        print("Initial password: see DEFAULT_STAFF_PASSWORD in backend/.env")
        print("Change it after first login (docs/USER_MANAGEMENT.md).")


def main():
    from app import create_app
    app = create_app()
    seed(app)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
