import logging
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.db.tenant  # noqa: F401  (registers the after_begin hook)
from app.core.config import settings

logger = logging.getLogger(__name__)

# The app connects as a restricted role so RLS actually applies to it.
# (Superusers and roles with BYPASSRLS skip RLS entirely.)
engine = create_engine(settings.app_database_url or settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_rls_is_enforced() -> None:
    """Refuse to run in production if our DB role would silently bypass RLS."""
    if engine.dialect.name != "postgresql":
        return
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT rolsuper, rolbypassrls, current_user FROM pg_roles "
                 "WHERE rolname = current_user")
        ).one()
    if row.rolsuper or row.rolbypassrls:
        msg = (
            f"DB role '{row.current_user}' bypasses Row-Level Security. "
            "Set APP_DATABASE_URL to the restricted 'tenantly_app' role."
        )
        if settings.app_env == "production":
            raise RuntimeError(msg)
        logger.warning(msg)
