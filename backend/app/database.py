"""SQLAlchemy engine and session configuration."""

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from sqlalchemy import inspect

from backend.app.config import PROJECT_ROOT, settings


def _database_url() -> str:
    url = make_url(settings.DATABASE_URL)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername.startswith("sqlite") and url.database not in (None, "", ":memory:"):
        database_path = url.database
        if not database_path.startswith("file:"):
            path = Path(database_path)
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            url = url.set(database=str(path.resolve()).replace("\\", "/"))
    return url.render_as_string(hide_password=False)


DATABASE_URL = _database_url()
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and always close it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def initialize_database() -> None:
    """Create missing tables without altering existing database records."""
    import backend.app.models  # Register model metadata before create_all.

    Base.metadata.create_all(bind=engine)

    # Lightweight migration for existing SQLite databases. create_all adds new
    # tables but does not add columns to already-created tables.
    if DATABASE_URL.startswith("sqlite"):
        with engine.begin() as connection:
            donation_columns = {
                row[1] for row in connection.exec_driver_sql("PRAGMA table_info(donations)").all()
            }
            if "accepted_ngo_organization_id" not in donation_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE donations ADD COLUMN accepted_ngo_organization_id INTEGER "
                    "REFERENCES organizations(id)"
                )

            organization_columns = {
                row[1]
                for row in connection.exec_driver_sql("PRAGMA table_info(organizations)").all()
            }
            organization_migrations = {
                "required_categories": "TEXT",
                "demand_quantity": "FLOAT",
                "demand_unit": "VARCHAR(20)",
                "preferred_pickup_radius_km": "FLOAT",
                "is_available": "BOOLEAN NOT NULL DEFAULT 1",
            }
            for column, column_type in organization_migrations.items():
                if column not in organization_columns:
                    connection.exec_driver_sql(
                        f"ALTER TABLE organizations ADD COLUMN {column} {column_type}"
                    )

            user_columns = {
                row[1]
                for row in connection.exec_driver_sql("PRAGMA table_info(users)").all()
            }
            if "is_verified" not in user_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE users ADD COLUMN is_verified BOOLEAN NOT NULL DEFAULT 0"
                )
    elif DATABASE_URL.startswith("postgresql"):
        with engine.begin() as connection:
            inspector = inspect(connection)

            donation_columns = {
                column["name"] for column in inspector.get_columns("donations")
            }
            if "accepted_ngo_organization_id" not in donation_columns:
                connection.exec_driver_sql(
                    'ALTER TABLE donations ADD COLUMN accepted_ngo_organization_id '
                    'INTEGER REFERENCES organizations(id)'
                )

            organization_columns = {
                column["name"] for column in inspector.get_columns("organizations")
            }
            organization_migrations = {
                "required_categories": "TEXT",
                "demand_quantity": "DOUBLE PRECISION",
                "demand_unit": "VARCHAR(20)",
                "preferred_pickup_radius_km": "DOUBLE PRECISION",
                "is_available": "BOOLEAN NOT NULL DEFAULT TRUE",
            }
            for column, column_type in organization_migrations.items():
                if column not in organization_columns:
                    connection.exec_driver_sql(
                        f'ALTER TABLE organizations ADD COLUMN "{column}" {column_type}'
                    )

            user_columns = {
                column["name"] for column in inspector.get_columns("users")
            }
            if "is_verified" not in user_columns:
                connection.exec_driver_sql(
                    'ALTER TABLE users ADD COLUMN "is_verified" '
                    "BOOLEAN NOT NULL DEFAULT FALSE"
                )
