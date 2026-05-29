from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .. import config

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(config.PG_DSN, future=True, pool_pre_ping=True)
    return _engine


def get_session() -> Session:
    return sessionmaker(bind=get_engine(), future=True, expire_on_commit=False)()
