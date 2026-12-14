"""Shared SQLAlchemy declarative base for Evalscore PostgreSQL DTOs."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

DATABASE_SCHEMA = "avh_evalscore_v1"

# Index names match the migrations (ix_<table>_<column>), without the schema prefix
# that SQLAlchemy's default convention would add.
_NAMING_CONVENTION = {"ix": "ix_%(table_name)s_%(column_0_name)s"}


class Base(DeclarativeBase):
    """Base type for Evalscore database mappings."""

    metadata = MetaData(naming_convention=_NAMING_CONVENTION)
