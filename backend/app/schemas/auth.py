import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class LoginRequest(BaseModel):
    account_type: Literal["ldap", "local"]
    username: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=1, max_length=512)


class GrantOut(BaseModel):
    role_key: str
    role_name: str
    scope_type: str
    org_unit_id: uuid.UUID | None


class MeUser(ORM):
    id: uuid.UUID
    username: str
    first_name: str
    last_name: str
    display_name: str
    email: str | None
    account_type: str
    mfa_enabled: bool
    must_change_password: bool


class MeOut(BaseModel):
    user: MeUser
    csrf_token: str
    session_stage: Literal["full", "mfa_required", "mfa_setup_required", "password_change_required"]
    permissions: list[str]
    grants: list[GrantOut]
    has_business_role: bool


class MfaCode(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=1, max_length=512)
