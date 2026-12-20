"""Declarative base and column helpers shared by all models."""

# Import UTC timezone and datetime functionality.
from datetime import UTC, datetime

# StrEnum: Creates enumerations whose values are also strings.
# Any: Represents any Python data type.
# ClassVar: Marks a variable as belonging to the class, not an instance.
from enum import StrEnum
from typing import Any, ClassVar

# SQLAlchemy database column types and utilities.
from sqlalchemy import (
    BigInteger,  # 64-bit integer (large numbers)
    DateTime,  # Date and time database column
    Integer,  # Normal integer column (32-bit generally)
    MetaData,  # Stores metadata about database tables
    func,  # Allows calling SQL database functions
)

# Dialect represents the database backend, such as MariaDB or SQLite.
from sqlalchemy.engine import Dialect

# Main SQLAlchemy ORM tools.
from sqlalchemy.orm import (
    DeclarativeBase,  # Parent class for all ORM models
    Mapped,  # Type annotation for mapped database attributes
    mapped_column,  # Defines a database column
)

# TypeDecorator allows us to customize how Python values
# are converted into database values and back.
from sqlalchemy.types import TypeDecorator

# --------------------------------------------------
# 1. NAMING CONVENTION
# --------------------------------------------------

# Defines consistent names for database constraints and indexes.
# This helps Alembic generate stable migration files.
NAMING_CONVENTION = {
    # Index naming convention.
    # Example: ix_users_email
    "ix": "ix_%(column_0_label)s",
    # Unique constraint naming convention.
    # Example: uq_users_email
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    # Check constraint naming convention.
    # Example: ck_users_age_positive
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    # Foreign key naming convention.
    # Example: fk_orders_user_id_users
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    # Primary key naming convention.
    # Example: pk_users
    "pk": "pk_%(table_name)s",
}


# --------------------------------------------------
# 2. BIGINT PRIMARY KEY HELPER
# --------------------------------------------------

# MariaDB uses BIGINT.
# SQLite uses INTEGER because SQLite only automatically
# increments primary keys declared as INTEGER PRIMARY KEY.
#
# This allows the same model to work with both databases.
BigIntId = BigInteger().with_variant(Integer, "sqlite")


# --------------------------------------------------
# 3. BASE CLASS
# --------------------------------------------------


# Every SQLAlchemy model will inherit from this class.
# DeclarativeBase provides SQLAlchemy ORM functionality.
class Base(DeclarativeBase):
    # Metadata stores information about all database tables,
    # columns, constraints, indexes and relationships.
    #
    # Our naming convention is applied to these database objects.
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# --------------------------------------------------
# 4. ENUM CHECK CONSTRAINT HELPER
# --------------------------------------------------


# column: Name of the database column.
# values: A StrEnum class containing allowed values.
# -> str: Function returns a string.
def sql_in(column: str, values: type[StrEnum]) -> str:

    # Extract enum values and join them with commas.
    # Example: 'PENDING', 'COMPLETED', 'CANCELLED'
    allowed = ", ".join(f"'{member.value}'" for member in values)

    # Build SQL CHECK constraint text.
    # Example: status IN ('PENDING', 'COMPLETED')
    return f"{column} IN ({allowed})"


# --------------------------------------------------
# 5. CURRENT UTC TIME HELPER
# --------------------------------------------------


# Returns the current date and time in UTC timezone.
def utcnow() -> datetime:

    # datetime.now(UTC) returns a timezone-aware datetime.
    return datetime.now(UTC)


# --------------------------------------------------
# 6. CUSTOM UTC DATETIME TYPE
# --------------------------------------------------


# TypeDecorator lets us customize SQLAlchemy's
# database input and output conversion.
#
# [datetime] means this custom type works with datetime values.
class UTCDateTime(TypeDecorator[datetime]):
    # Underlying database type is DateTime.
    # timezone=True requests timezone support where available.
    impl = DateTime(timezone=True)

    # Tells SQLAlchemy that this type's configuration is
    # safe to reuse in SQL compilation caching.
    cache_ok = True

    # ------------------------------------------------
    # Before saving data into the database
    # ------------------------------------------------

    # value: Python datetime or None.
    # dialect: Current database backend.
    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:

        # If value is None, save NULL.
        if value is None:
            return None

        # Reject datetime values without timezone information.
        if value.tzinfo is None:
            raise ValueError("Naive datetimes are not allowed; use timezone-aware values")

        # Convert the datetime into UTC before saving.
        return value.astimezone(UTC)

    # ------------------------------------------------
    # After retrieving data from the database
    # ------------------------------------------------

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:

        # If database returns NULL, return None.
        if value is None:
            return None

        # SQLite may return a datetime without timezone.
        # Attach UTC timezone if missing.
        #
        # Otherwise, convert the existing timezone to UTC.
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# --------------------------------------------------
# 7. CREATED AT MIXIN
# --------------------------------------------------


# A Mixin is a reusable class containing common attributes.
# Models inheriting this class automatically get created_at.
class CreatedAtMixin:
    # SQLAlchemy should fetch database-generated default values
    # immediately after INSERT/UPDATE where supported.
    #
    # This is useful in asynchronous applications because
    # we want to avoid unexpected lazy database loading.
    __mapper_args__: ClassVar[dict[str, Any]] = {"eager_defaults": True}

    # Define created_at database column.
    created_at: Mapped[datetime] = mapped_column(
        # Use our custom UTC datetime type.
        UTCDateTime,
        # Database automatically sets the current timestamp
        # when a new record is inserted.
        server_default=func.current_timestamp(),
    )


# --------------------------------------------------
# 8. TIMESTAMP MIXIN
# --------------------------------------------------


# Inherits CreatedAtMixin.
# Therefore, it automatically gets created_at.
class TimestampMixin(CreatedAtMixin):
    # Define updated_at database column.
    updated_at: Mapped[datetime] = mapped_column(
        # Use custom UTC datetime type.
        UTCDateTime,
        # Set current database timestamp when inserting a row.
        server_default=func.current_timestamp(),
        # Automatically update the timestamp when SQLAlchemy
        # updates this record through ORM operations.
        onupdate=func.current_timestamp(),
    )
