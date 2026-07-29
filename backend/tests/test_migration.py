from sqlalchemy import inspect

from testcontainers.postgres import PostgresContainer

from alembic import command
from alembic.config import Config


def test_migration_creates_expected_tables():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql+psycopg2://", "postgresql+psycopg://")

        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(alembic_cfg, "head")

        from sqlalchemy import create_engine

        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())

        assert "departments" in tables
        assert "users" in tables
        assert "audit_logs" in tables

        user_columns = {col["name"] for col in inspector.get_columns("users")}
        assert user_columns == {
            "user_id", "email", "hashed_password", "full_name",
            "role", "department_id", "is_active", "created_at",
        }
