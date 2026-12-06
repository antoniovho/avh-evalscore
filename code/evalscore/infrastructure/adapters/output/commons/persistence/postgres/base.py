"""Shared SQLAlchemy declarative base for Evalscore PostgreSQL DTOs."""

from sqlalchemy.orm import DeclarativeBase

DATABASE_SCHEMA = "avh_evalscore_v1"


class Base(DeclarativeBase):
    """Base type for Evalscore database mappings."""
