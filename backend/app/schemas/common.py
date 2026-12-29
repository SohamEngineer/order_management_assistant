"""Building blocks shared by the request and response bodies."""

from pydantic import BaseModel, ConfigDict


def blank_to_none(value: object) -> object:
    if isinstance(value, str):
        return value.strip() or None
    return value


class StrictRequest(BaseModel):
    """Unknown fields, such as `role`, are rejected."""

    model_config = ConfigDict(extra="forbid")


class Page[T](BaseModel):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int
