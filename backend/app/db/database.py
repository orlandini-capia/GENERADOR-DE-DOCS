"""Conexión SQLAlchemy + psycopg para PostgreSQL."""

from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _build_engine():
    connect_args = {}
    if settings.DATABASE_URL.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        connect_args["connect_timeout"] = 5
    return create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


class Base(DeclarativeBase):
    """Clase base declarativa de modelos ORM."""


def get_db() -> Generator[Session, None, None]:
    """Dependencia FastAPI que entrega una sesión de base de datos."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection(db: Session | None = None) -> tuple[bool, str]:
    """Verifica conectividad básica con PostgreSQL."""
    own_session = db is None
    session = db or SessionLocal()
    try:
        total_docs = session.execute(text("SELECT COUNT(*) FROM documentos")).scalar_one()
        return True, f"PostgreSQL conectado ({total_docs} documentos registrados)"
    except Exception as exc:
        return False, f"Error de conexión a PostgreSQL: {exc}"
    finally:
        if own_session:
            session.close()
