"""Database configuration, session lifecycle, and SQLite schema migration."""

import os
from collections.abc import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fogguard.db")

# Normalize Heroku/RDS-style postgres:// and postgresql:// URLs to use psycopg2 driver
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

is_sqlite = DATABASE_URL.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine_kwargs = {"connect_args": connect_args, "future": True, "pool_pre_ping": True}
if not is_sqlite:
    engine_kwargs["pool_size"] = int(os.getenv("DB_POOL_SIZE", "5"))
    engine_kwargs["max_overflow"] = int(os.getenv("DB_MAX_OVERFLOW", "10"))
    engine_kwargs["pool_recycle"] = int(os.getenv("DB_POOL_RECYCLE_SECONDS", "1800"))

engine = create_engine(DATABASE_URL, **engine_kwargs)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


class Base(DeclarativeBase):
    """Base declarative class for SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped database session per FastAPI request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_sqlite_columns() -> None:
    """Safely add Phase 3 columns and relax map_x/map_y nullability on existing SQLite DBs."""
    if not DATABASE_URL.startswith("sqlite"):
        return

    inspector = inspect(engine)
    if "hazards" not in inspector.get_table_names():
        return

    cols_info = inspector.get_columns("hazards")
    existing_cols = {col["name"]: col for col in cols_info}
    additive_columns = {
        "object_class": "VARCHAR(64)",
        "location_status": "VARCHAR(24) NOT NULL DEFAULT 'simulated'",
        "session_id": "VARCHAR(64)",
        "tracking_id": "INTEGER",
        "source_type": "VARCHAR(32) NOT NULL DEFAULT 'simulated_vehicle'",
        "duplicate_count": "INTEGER NOT NULL DEFAULT 0",
        "conflict_count": "INTEGER NOT NULL DEFAULT 0",
        "expires_at": "DATETIME",
    }

    with engine.begin() as conn:
        for col_name, col_type in additive_columns.items():
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE hazards ADD COLUMN {col_name} {col_type}"))

        # Phase 1 created map_x/map_y as NOT NULL; recreate table cleanly if still non-nullable
        needs_nullable_coords = (
            existing_cols.get("map_x", {}).get("nullable") is False
            or existing_cols.get("map_y", {}).get("nullable") is False
        )
        if needs_nullable_coords:
            conn.execute(
                text(
                    """
                    CREATE TABLE hazards_migrated (
                        id INTEGER PRIMARY KEY,
                        hazard_id VARCHAR(32) NOT NULL UNIQUE,
                        category VARCHAR(120) NOT NULL,
                        object_class VARCHAR(64),
                        location VARCHAR(160) NOT NULL,
                        location_status VARCHAR(24) NOT NULL DEFAULT 'simulated',
                        vehicle_id VARCHAR(32) NOT NULL,
                        session_id VARCHAR(64),
                        tracking_id INTEGER,
                        source_type VARCHAR(32) NOT NULL DEFAULT 'simulated_vehicle',
                        age_seconds INTEGER NOT NULL DEFAULT 0,
                        confidence INTEGER NOT NULL,
                        trust_score INTEGER NOT NULL,
                        trust_explanation TEXT NOT NULL,
                        trust_factors_json TEXT NOT NULL DEFAULT '[]',
                        status VARCHAR(48) NOT NULL,
                        risk_level INTEGER NOT NULL,
                        corroborating_reports INTEGER NOT NULL DEFAULT 0,
                        duplicate_count INTEGER NOT NULL DEFAULT 0,
                        conflict_count INTEGER NOT NULL DEFAULT 0,
                        map_x FLOAT,
                        map_y FLOAT,
                        is_simulated BOOLEAN NOT NULL DEFAULT 1,
                        expires_at DATETIME,
                        created_at DATETIME NOT NULL,
                        updated_at DATETIME NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO hazards_migrated (
                        id, hazard_id, category, object_class, location, location_status,
                        vehicle_id, session_id, tracking_id, source_type, age_seconds,
                        confidence, trust_score, trust_explanation, trust_factors_json,
                        status, risk_level, corroborating_reports, duplicate_count,
                        conflict_count, map_x, map_y, is_simulated, expires_at,
                        created_at, updated_at
                    )
                    SELECT
                        id, hazard_id, category, object_class, location, location_status,
                        vehicle_id, session_id, tracking_id, source_type, age_seconds,
                        confidence, trust_score, trust_explanation, trust_factors_json,
                        status, risk_level, corroborating_reports, duplicate_count,
                        conflict_count, map_x, map_y, is_simulated, expires_at,
                        created_at, updated_at
                    FROM hazards
                    """
                )
            )
            conn.execute(text("DROP TABLE hazards"))
            conn.execute(text("ALTER TABLE hazards_migrated RENAME TO hazards"))
            conn.execute(text("CREATE UNIQUE INDEX ix_hazards_hazard_id ON hazards (hazard_id)"))
            conn.execute(text("CREATE INDEX ix_hazards_vehicle_id ON hazards (vehicle_id)"))
            conn.execute(text("CREATE INDEX ix_hazards_session_id ON hazards (session_id)"))


def init_db() -> None:
    """Create all configured SQLite tables and apply additive migrations."""
    from app.models import alert, hazard, vehicle  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_columns()


def check_db_health() -> bool:
    """Execute a lightweight query to verify database connectivity."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
