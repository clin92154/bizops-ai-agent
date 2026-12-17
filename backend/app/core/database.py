"""Separate identity and analytics pools; no migration credentials here."""
from functools import lru_cache
from typing import Literal
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase
from .config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache(maxsize=2)
def get_engine(kind: Literal["identity", "reader"]):
    settings = get_settings()
    return create_engine(settings.url(kind), pool_pre_ping=True,
                         pool_size=settings.db_pool_size,
                         max_overflow=settings.db_max_overflow,
                         pool_timeout=5, hide_parameters=True,
                         connect_args={"connect_timeout": 3,
                                       "options": "-c statement_timeout=5000 -c lock_timeout=2000"})
