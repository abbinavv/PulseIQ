import uuid

from app.models.department import Department
from app.models.user import User, UserRole
from app.models.audit_log import AuditLog


def test_department_has_expected_columns():
    dept = Department(name="Emergency", type="ED")
    assert dept.name == "Emergency"
    assert dept.type == "ED"


def test_user_role_enum_values():
    assert UserRole.SYSTEM_ADMIN.value == "system_admin"
    assert UserRole.OPERATIONS_MANAGER.value == "operations_manager"
    assert UserRole.DEPARTMENT_HEAD.value == "department_head"
    assert UserRole.ED_MANAGER.value == "ed_manager"
    assert UserRole.DATA_ANALYST.value == "data_analyst"
    assert UserRole.AUDITOR.value == "auditor"


def test_user_has_expected_columns():
    user = User(
        email="ops@hospital.org",
        hashed_password="hashed",
        full_name="Ops Manager",
        role=UserRole.OPERATIONS_MANAGER,
        is_active=True,
    )
    assert user.email == "ops@hospital.org"
    assert user.role == UserRole.OPERATIONS_MANAGER


def test_audit_log_accepts_json_details():
    log = AuditLog(
        user_id=uuid.uuid4(),
        action="login",
        details={"ip": "127.0.0.1"},
    )
    assert log.action == "login"
    assert log.details == {"ip": "127.0.0.1"}
