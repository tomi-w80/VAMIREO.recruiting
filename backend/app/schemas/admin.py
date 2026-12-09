import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.models.org import MEMBER_FUNCTIONS, ORG_UNIT_TYPES
from app.schemas.common import ORM

OrgUnitType = Literal[ORG_UNIT_TYPES]  # type: ignore[valid-type]
MemberFunction = Literal[MEMBER_FUNCTIONS]  # type: ignore[valid-type]


class RoleAssignmentOut(ORM):
    id: uuid.UUID
    role_id: uuid.UUID
    role_name: str
    role_key: str
    scope_type: str
    scope_org_unit_id: uuid.UUID | None
    reason: str | None
    granted_by: uuid.UUID | None
    granted_at: datetime
    valid_until: date | None
    revoked_at: datetime | None


class UserListItem(ORM):
    id: uuid.UUID
    username: str
    first_name: str
    last_name: str
    email: str | None
    account_type: str
    is_active: bool
    mfa_enabled: bool
    last_login_at: datetime | None
    role_names: list[str] = []


class UserDetail(UserListItem):
    directory_dn: str | None
    ldap_last_sync_at: datetime | None
    must_change_password: bool
    locked_until: datetime | None
    created_at: datetime
    version: int
    assignments: list[RoleAssignmentOut] = []
    deputies: list["DeputyOut"] = []
    memberships: list["MembershipOut"] = []


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=100, pattern=r"^[A-Za-z0-9._@-]+$")
    first_name: str = Field(min_length=1, max_length=200)
    last_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    password: str = Field(min_length=1, max_length=256)


class UserUpdate(BaseModel):
    version: int
    first_name: str | None = Field(default=None, min_length=1, max_length=200)
    last_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    is_active: bool | None = None


class PasswordReset(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class RoleAssign(BaseModel):
    role_id: uuid.UUID
    scope_type: Literal["global", "org_unit", "assigned", "participation"]
    org_unit_id: uuid.UUID | None = None
    valid_until: date | None = None
    reason: str | None = Field(default=None, max_length=1000)


class DeputyIn(BaseModel):
    deputy_user_id: uuid.UUID
    valid_from: date
    valid_to: date


class DeputyOut(ORM):
    id: uuid.UUID
    user_id: uuid.UUID
    deputy_user_id: uuid.UUID
    deputy_name: str = ""
    valid_from: date
    valid_to: date


class MembershipOut(BaseModel):
    id: uuid.UUID
    org_unit_id: uuid.UUID
    org_unit_name: str
    function: str


class PermissionOut(ORM):
    key: str
    category: str
    description: str
    kind: str


class RoleOut(ORM):
    id: uuid.UUID
    key: str
    name: str
    description: str
    is_system: bool
    version: int
    permissions: list[str]
    active_assignments: int = 0


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    permissions: list[str] = []


class RoleUpdate(BaseModel):
    version: int
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    permissions: list[str] | None = None


class OrgUnitOut(ORM):
    id: uuid.UUID
    type: str
    name: str
    code: str | None
    parent_id: uuid.UUID | None
    escalation_target_user_id: uuid.UUID | None
    active: bool
    version: int
    members: list["OrgMemberOut"] = []
    missing_responsible: bool = False


class OrgMemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    function: str
    note: str | None


class OrgUnitCreate(BaseModel):
    type: OrgUnitType
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    parent_id: uuid.UUID | None = None
    escalation_target_user_id: uuid.UUID | None = None


class OrgUnitUpdate(BaseModel):
    version: int
    type: OrgUnitType | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    active: bool | None = None
    parent_id: uuid.UUID | None = None
    escalation_target_user_id: uuid.UUID | None = None


class OrgMemberIn(BaseModel):
    user_id: uuid.UUID
    function: MemberFunction
    note: str | None = Field(default=None, max_length=500)


class LdapConfigOut(BaseModel):
    enabled: bool
    mode: Literal["active_directory", "generic"]
    server_hosts: list[str]
    port: int
    security: Literal["ldaps", "starttls"]
    base_dn: str
    bind_dn: str
    bind_password_set: bool
    user_filter: str
    access_group_dn: str
    nested_groups: bool
    active_filter: str | None
    attr_username: str
    attr_directory_id: str
    attr_first_name: str
    attr_last_name: str
    attr_email: str
    ca_certificates_pem: str
    ca_certificates: list[dict]
    revalidate_interval_seconds: int
    timeout_seconds: int
    version: int
    updated_at: datetime | None


class LdapConfigIn(BaseModel):
    version: int
    enabled: bool
    mode: Literal["active_directory", "generic"]
    server_hosts: list[str] = Field(max_length=10)
    port: int = Field(ge=1, le=65535)
    security: Literal["ldaps", "starttls"]
    base_dn: str = Field(max_length=1000)
    bind_dn: str = Field(max_length=1000)
    # None = unverändert lassen, "" = löschen
    bind_password: str | None = Field(default=None, max_length=512)
    user_filter: str = Field(max_length=2000)
    access_group_dn: str = Field(max_length=1000)
    nested_groups: bool = False
    active_filter: str | None = Field(default=None, max_length=2000)
    attr_username: str = Field(min_length=1, max_length=100)
    attr_directory_id: str = Field(min_length=1, max_length=100)
    attr_first_name: str = Field(min_length=1, max_length=100)
    attr_last_name: str = Field(min_length=1, max_length=100)
    attr_email: str = Field(min_length=1, max_length=100)
    ca_certificates_pem: str = Field(default="", max_length=200_000)
    revalidate_interval_seconds: int = Field(ge=60, le=3600)
    timeout_seconds: int = Field(ge=1, le=30)


class LdapTestUser(BaseModel):
    username: str = Field(min_length=1, max_length=256)
    password: str | None = Field(default=None, max_length=512)


class LdapTestResult(BaseModel):
    success: bool
    message: str
    details: dict = {}


class AuditEntryOut(ORM):
    id: int
    occurred_at: datetime
    actor_type: str
    actor_user_id: uuid.UUID | None
    actor_name: str | None = None
    action: str
    object_type: str | None
    object_id: str | None
    details: dict


class AuditPage(BaseModel):
    items: list[AuditEntryOut]
    total: int


class SystemSettingsOut(BaseModel):
    version: int
    session_idle_minutes: int
    session_absolute_hours: int
    mfa_required_for_admins: bool
    local_lockout_threshold: int
    local_lockout_minutes: int
    login_rate_limit_per_ip: int
    branding_primary_color: str
    logo_custom: bool


class SystemSettingsIn(BaseModel):
    version: int
    session_idle_minutes: int = Field(ge=5, le=480)
    session_absolute_hours: int = Field(ge=1, le=24)
    mfa_required_for_admins: bool
    local_lockout_threshold: int = Field(ge=3, le=20)
    local_lockout_minutes: int = Field(ge=1, le=1440)
    login_rate_limit_per_ip: int = Field(ge=5, le=1000)
    branding_primary_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")


UserDetail.model_rebuild()
OrgUnitOut.model_rebuild()
