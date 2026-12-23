"""Request and response bodies for authentication."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        return value.strip() or None
    return value


Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Phone = Annotated[str, StringConstraints(max_length=20, pattern=r"^\+?[0-9 -]*[0-9][0-9 -]*$")]
OptionalPhone = Annotated[Phone | None, BeforeValidator(_blank_to_none)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
GivenPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class StrictRequest(BaseModel):
    """Unknown fields, such as `role`, are rejected."""

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictRequest):
    full_name: FullName
    email: Email
    password: NewPassword
    phone: OptionalPhone = None


class LoginRequest(StrictRequest):
    email: Email
    password: GivenPassword
    remember: bool = False


class ProfileUpdate(StrictRequest):
    """Only the fields that are sent are changed."""

    full_name: FullName = ""  # the default is never used: see `model_fields_set`
    phone: OptionalPhone = None


class ChangePasswordRequest(StrictRequest):
    current_password: GivenPassword
    new_password: NewPassword


class UserOut(BaseModel):
    """What a user may see about their own account. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str | None
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: UserOut
