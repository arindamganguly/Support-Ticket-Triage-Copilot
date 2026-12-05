from collections.abc import Generator
from functools import lru_cache

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings, normalize_database_url


@lru_cache(maxsize=4)
def get_engine(database_url: str) -> Engine:
    """Create and cache a SQLAlchemy engine for the given database URL."""
    normalized = normalize_database_url(database_url)
    connect_args = {"check_same_thread": False} if normalized.startswith("sqlite") else {}
    return create_engine(
        normalized,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def get_session_factory(database_url: str) -> sessionmaker[Session]:
    """Return a sessionmaker bound to the engine for database_url."""
    engine = get_engine(database_url)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db(settings: Settings = Depends(get_settings)) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    session_local = get_session_factory(settings.sqlalchemy_database_url)
    db = session_local()
    try:
        yield db
    finally:
        db.close()
