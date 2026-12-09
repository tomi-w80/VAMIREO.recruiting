export type SessionStage = "full" | "mfa_required" | "mfa_setup_required" | "password_change_required";

export interface MeUser {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  display_name: string;
  email: string | null;
  account_type: "local" | "ldap";
  mfa_enabled: boolean;
  must_change_password: boolean;
}
export interface Grant {
  role_key: string;
  role_name: string;
  scope_type: string;
  org_unit_id: string | null;
}
export interface Me {
  user: MeUser;
  csrf_token: string;
  session_stage: SessionStage;
  permissions: string[];
  grants: Grant[];
  has_business_role: boolean;
}
export interface Branding {
  product_name: string;
  version: string;
  primary_color: string;
  logo_url: string;
  logo_custom: boolean;
}
export interface Assignment {
  id: string;
  role_id: string;
  role_name: string;
  role_key: string;
  scope_type: string;
  scope_org_unit_id: string | null;
  reason: string | null;
  granted_by: string | null;
  granted_at: string;
  valid_until: string | null;
  revoked_at: string | null;
}
export interface UserListItem {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  email: string | null;
  account_type: "local" | "ldap";
  is_active: boolean;
  mfa_enabled: boolean;
  last_login_at: string | null;
  role_names: string[];
}
export interface Deputy {
  id: string;
  user_id: string;
  deputy_user_id: string;
  deputy_name: string;
  valid_from: string;
  valid_to: string;
}
export interface Membership {
  id: string;
  org_unit_id: string;
  org_unit_name: string;
  function: string;
}
export interface UserDetail extends UserListItem {
  directory_dn: string | null;
  ldap_last_sync_at: string | null;
  must_change_password: boolean;
  locked_until: string | null;
  created_at: string;
  version: number;
  assignments: Assignment[];
  deputies: Deputy[];
  memberships: Membership[];
}
export interface Permission {
  key: string;
  category: string;
  description: string;
  kind: "system" | "object";
}
export interface Role {
  id: string;
  key: string;
  name: string;
  description: string;
  is_system: boolean;
  version: number;
  permissions: string[];
  active_assignments: number;
}
export interface OrgMember {
  id: string;
  user_id: string;
  user_name: string;
  function: string;
  note: string | null;
}
export interface OrgUnit {
  id: string;
  type: string;
  name: string;
  code: string | null;
  parent_id: string | null;
  escalation_target_user_id: string | null;
  active: boolean;
  version: number;
  members: OrgMember[];
  missing_responsible: boolean;
}
export interface Option {
  id: string;
  label: string;
}
export interface LdapConfig {
  enabled: boolean;
  mode: "active_directory" | "generic";
  server_hosts: string[];
  port: number;
  security: "ldaps" | "starttls";
  base_dn: string;
  bind_dn: string;
  bind_password_set: boolean;
  user_filter: string;
  access_group_dn: string;
  nested_groups: boolean;
  active_filter: string | null;
  attr_username: string;
  attr_directory_id: string;
  attr_first_name: string;
  attr_last_name: string;
  attr_email: string;
  ca_certificates_pem: string;
  ca_certificates: { subject: string; not_after: string }[];
  revalidate_interval_seconds: number;
  timeout_seconds: number;
  version: number;
  updated_at: string | null;
}
export interface LdapTestResult {
  success: boolean;
  message: string;
  details: Record<string, unknown>;
}
export interface SystemSettings {
  version: number;
  session_idle_minutes: number;
  session_absolute_hours: number;
  mfa_required_for_admins: boolean;
  local_lockout_threshold: number;
  local_lockout_minutes: number;
  login_rate_limit_per_ip: number;
  branding_primary_color: string;
  logo_custom: boolean;
}
export interface AuditEntry {
  id: number;
  occurred_at: string;
  actor_type: string;
  actor_user_id: string | null;
  actor_name: string | null;
  action: string;
  object_type: string | null;
  object_id: string | null;
  details: Record<string, unknown>;
}
export interface SystemInfo {
  product: string;
  version: string;
  environment: string;
  database: { server_version: string; migration: string };
  redis: { reachable: boolean };
}
