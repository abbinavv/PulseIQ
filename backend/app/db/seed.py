from app.db.session import SessionLocal
from app.core.security import hash_password
from app.models.department import Department
from app.models.user import User, UserRole


def seed() -> None:
    db = SessionLocal()
    try:
        dept = db.query(Department).filter(Department.name == "Emergency").first()
        if dept is None:
            dept = Department(name="Emergency", type="ED")
            db.add(dept)
            db.commit()
            db.refresh(dept)

        existing = db.query(User).filter(User.email == "admin@pulseiq.dev").first()
        if existing is None:
            admin = User(
                email="admin@pulseiq.dev",
                hashed_password=hash_password("changeme123"),
                full_name="PulseIQ Admin",
                role=UserRole.SYSTEM_ADMIN,
                department_id=None,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            print("Seeded admin@pulseiq.dev / changeme123")
        else:
            print("Admin user already exists, skipping")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
