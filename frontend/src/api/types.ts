import type { PortalLink } from "./portalLinks";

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
export interface AppLink {
  key: "doku" | "erp" | "project";
  label: string;
  url: string;
}
export interface Workspace {
  organization_name: string;
  app_links: AppLink[];
  avatar_url: string | null;
}
export interface Me {
  user: MeUser;
  csrf_token: string;
  session_stage: SessionStage;
  permissions: string[];
  grants: Grant[];
  has_business_role: boolean;
  workspace: Workspace | null;
}
export interface Branding {
  product_name: string;
  version: string;
  primary_color: string;
  logo_url: string;
  logo_custom: boolean;
  windows_login?: boolean;
  windows_login_auto?: boolean;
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
  admin_rights_ineffective?: boolean;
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
  street: string | null;
  postal_code: string | null;
  city: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  active: boolean;
  version: number;
  members: OrgMember[];
  missing_responsible: boolean;
}
export interface Option {
  id: string;
  label: string;
}
/** Ansprechpartner einer Stelle mit Signatur (0.5.6), vorbelegt den öffentlich angezeigten Kontakt. */
export interface ContactOption extends Option {
  signature: string | null;
}
export interface ContactSignature {
  user_id: string;
  name: string;
  signature: string | null;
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
  local_lockout_threshold: number;
  local_lockout_minutes: number;
  login_rate_limit_per_ip: number;
  branding_primary_color: string;
  app_base_url: string;
  organization_name: string;
  upload_max_file_mb: number;
  upload_max_total_mb: number;
  upload_max_files: number;
  form_min_fill_seconds: number;
  initiative_enabled: boolean;
  initiative_org_unit_id: string | null;
  portal_company_id: string | null;
  portal_heading: string;
  portal_intro_html: string;
  portal_accent_color: string;
  /** Rahmen wie auf der Website (0.5.7) */
  portal_home_url: string;
  portal_band_links: PortalLink[];
  portal_sidebar_heading: string;
  portal_sidebar_links: PortalLink[];
  portal_sidebar_box_links: PortalLink[];
  portal_footer_links: PortalLink[];
  portal_header_contact: boolean;
  intake_due_business_days: number;
  rejection_without_email_enabled: boolean;
  rating_criteria: string[];
  link_doku_url: string;
  link_erp_url: string;
  link_project_url: string;
  release_mail_enabled: boolean;
  stats_min_group_size: number;
  audit_retention_months: number;
  logo_custom: boolean;
  /** Eigenes Logo nur für das Karriereportal hinterlegt (nur lesend). */
  portal_logo_custom: boolean;
  /** Bild über der Seitennavigation des Portals hinterlegt (nur lesend). */
  portal_sidebar_image_custom: boolean;
  /** Zuletzt per E-Mail gemeldete Version (nur lesend). */
  release_notification: { version: string; notified_at: string; recipients: number } | null;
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

// ---------------------------------------------------------------- Phase 2: Stellen, Bewerbungen, Aufgaben
export interface Job {
  id: string;
  posting_number: string;
  title: string;
  status: string;
  status_label: string;
  company_id: string | null;
  facility_id: string | null;
  department_id: string | null;
  responsible_department_id: string;
  responsible_department_name: string;
  work_location: string;
  description: string;
  requirements: string;
  employment_scope: string;
  contract_type: string;
  start_date: string | null;
  start_date_text: string | null;
  application_deadline: string | null;
  contact_user_id: string | null;
  contact_display: string | null;
  publish_at: string | null;
  unpublish_at: string | null;
  published_at: string | null;
  public_slug: string;
  public_url: string;
  cv_required: boolean;
  accepting: boolean;
  application_count: number;
  created_at: string;
  updated_at: string;
  version: number;
  can_manage: boolean;
  can_publish: boolean;
  can_archive: boolean;
}
export interface UnitOption {
  id: string;
  name: string;
  type: string;
  parent_id: string | null;
  path: string;
}
export interface ApplicationSummary {
  id: string;
  number: string;
  status: string;
  status_label: string;
  job_title: string | null;
  is_initiative: boolean;
  rubric: string | null;
  rubric_label: string | null;
  source: string;
  received_at: string;
  due_at: string | null;
  version: number;
  overdue: boolean;
  pending: boolean;
  applicant_name: string | null;
  responsible_name: string | null;
}
export interface ApplicationDocument {
  id: string;
  category: string;
  category_label: string;
  original_filename: string;
  size_bytes: number;
  detected_type: string;
  scan_status: "staging" | "pending" | "clean" | "infected" | "error";
  created_at: string;
}
export interface OutboxMessage {
  id: string;
  audience: string;
  template_key: string | null;
  to_address: string;
  subject: string;
  status: "ausstehend" | "wird_gesendet" | "an_smtp_uebergeben" | "fehlgeschlagen" | "abgebrochen";
  attempts: number;
  max_attempts: number;
  next_attempt_at: string | null;
  handed_over_at: string | null;
  last_error: string | null;
  created_at: string;
  body_text?: string;
  created_by?: string | null;
  has_calendar?: boolean;
  is_copy?: boolean;
}
export interface ApplicationDetail extends ApplicationSummary {
  first_name: string;
  last_name: string;
  email: string | null;
  phone: string | null;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  country: string | null;
  earliest_start_date: string | null;
  desired_weekly_hours: string | null;
  motivation_text: string | null;
  custom_fields: Record<string, unknown>;
  source_label: string;
  source_detail: string | null;
  job_posting_id: string | null;
  owning_org_unit_id: string;
  owning_org_unit_name: string;
  privacy_notice_version: number | null;
  privacy_acknowledged_at: string | null;
  version: number;
  documents: ApplicationDocument[] | null;
  history: {
    from_status: string | null;
    to_status: string;
    to_label: string;
    transition_key: string;
    actor_name: string | null;
    reason: string | null;
    created_at: string;
  }[];
  messages: OutboxMessage[] | null;
  can_requeue: boolean;
  can_send_messages: boolean;
  manual_templates: Record<string, string>;
  start_date: string | null;
  interviews: Interview[] | null;
  can_manage_interviews: boolean;
  can_record_interviews: boolean;
  workflow: Workflow;
}
export type InterviewResult = "positiv" | "negativ" | "offen";
export interface Interview {
  id: string;
  status: "geplant" | "durchgefuehrt" | "abgesagt";
  starts_at: string;
  duration_minutes: number;
  location: string;
  video_url: string | null;
  contact_name: string | null;
  participants: PersonRef[];
  invitation_pending: boolean;
  result: InterviewResult | null;
  notes: string | null;
  recorded_by: PersonRef | null;
  recorded_at: string | null;
  cancelled_at: string | null;
  cancel_reason: string | null;
  version: number;
}
export interface PersonRef {
  id: string;
  label: string;
  avatar_url: string | null;
}
export interface Decision {
  id: string;
  assignment_id: string | null;
  type: "einladung" | "ablehnung" | "vertagung";
  decided_by: PersonRef | null;
  reason_internal: string | null;
  remark: string | null;
  proposed_slots: string | null;
  location: string | null;
  participants: string | null;
  sent_directly: boolean;
  superseded_at: string | null;
  created_at: string;
}
export interface WorkAssignment {
  id: string;
  org_unit_id: string | null;
  org_unit_name: string | null;
  person: PersonRef | null;
  members: PersonRef[];
  state: string;
  due_at: string | null;
  note: string | null;
  assigned_by: string | null;
  assigned_at: string;
  revoked_at: string | null;
  is_mine: boolean;
  decision: Decision | null;
}
export interface FollowUp {
  id: string;
  due_date: string;
  reason: string;
  responsible: PersonRef | null;
  status: string;
  created_at: string;
}
export interface Note {
  id: string;
  author: PersonRef | null;
  text: string;
  visibility: "personal_hr" | "alle_beteiligten";
  created_at: string;
  edited_at: string | null;
  is_mine: boolean;
}
export interface Rating {
  user: PersonRef | null;
  criteria: Record<string, number>;
  comment: string | null;
  updated_at: string;
  is_mine: boolean;
}
export interface TransitionOption {
  key: string;
  label: string;
  targets: string[];
  kind: string;
  coupled: boolean;
  needs: string[];
}
export interface Workflow {
  restricted: boolean;
  retention_until: string | null;
  transitions: TransitionOption[];
  pending_transition: {
    key: string;
    to: string;
    to_label?: string;
    failed?: boolean;
    [k: string]: unknown;
  } | null;
  responsible_hr: PersonRef | null;
  assignments: WorkAssignment[];
  decisions: Decision[];
  follow_ups: FollowUp[];
  notes: Note[] | null;
  ratings: Rating[] | null;
  rating_criteria: string[];
  duplicates: { count: number; numbers: string[] } | null;
  can_edit: boolean;
  can_assign: boolean;
  can_write_notes: boolean;
  can_write_hr_notes: boolean;
  can_rate: boolean;
  can_upload: boolean;
  can_decide: boolean;
  can_send_direct: boolean;
  can_cancel_pending: boolean;
  rejection_without_email: boolean;
}
export interface MessagePreview {
  template_key: string;
  to_address: string | null;
  subject: string;
  body: string;
  warnings: string[];
}
export interface Dashboard {
  status_counts: { status: string; label: string; count: number }[];
  active_total: number;
  open_tasks: number;
  overdue_tasks: number;
  due_follow_ups: number;
  my_open_assignments: number;
  new_last_7_days: number;
  open_jobs: number | null;
  failed_messages: number;
  upcoming_interviews: number;
}
export interface CalendarEntry {
  date: string;
  kind: "wiedervorlage" | "aufgabe" | "gespraech";
  title: string;
  application_id: string | null;
  application_number: string | null;
}
export interface SavedFilter {
  id: string;
  name: string;
  query: Record<string, string>;
}
export interface PersonOption {
  id: string;
  label: string;
  avatar_url: string | null;
}
export interface AssignmentTargets {
  units: { id: string; name: string; type: string }[];
  people: PersonOption[];
}
export interface Holiday {
  id: string;
  date: string;
  name: string;
  region: string;
}
export interface TaskRule {
  task_type: string;
  label: string;
  deadline_business_days: number;
  level1_business_days: number;
  level2_business_days: number;
  level3_business_days: number;
  escalation_active: boolean;
}
export interface WorkTask {
  id: string;
  type: string;
  title: string;
  status: string;
  due_at: string | null;
  overdue: boolean;
  application_id: string | null;
  application_number: string | null;
  created_at: string;
  can_complete: boolean;
}
export interface AppNotification {
  id: string;
  type: string;
  text: string;
  application_id: string | null;
  read_at: string | null;
  created_at: string;
}

// --------------------------------------------------------------------------- Phase 5: Datenschutz, Pool, Beteiligung

export interface LegalHold {
  id: string;
  reason: string | null;
  review_at: string;
  created_at: string;
  created_by_name: string | null;
}
export interface ConsentInfo {
  id: string;
  state: string;
  channel: string | null;
  channel_label: string | null;
  requested_at: string | null;
  request_expires_at: string | null;
  granted_at: string | null;
  valid_until: string | null;
  withdrawn_at: string | null;
  declined_at: string | null;
  expired_at: string | null;
  notice_version: number | null;
}
export interface PoolEntryInfo {
  id: string;
  tags: string[];
  remark: string | null;
  added_at: string;
  added_by_name: string | null;
  matches: { job_posting_id: string; job_title: string; matched_at: string }[];
}
export interface ApprovalInfo {
  id: string;
  rule_name: string;
  required: boolean;
  status: string;
  role_name: string | null;
  requested_at: string;
  decided_at: string | null;
  decided_by_name: string | null;
  comment: string | null;
  can_decide: boolean;
}
export interface PrivacyInfo {
  number: string;
  status: string;
  status_label: string;
  closed: boolean;
  retention_until: string | null;
  retention_rule: string | null;
  retention_rule_label: string | null;
  blockers: string[];
  holds: LegalHold[];
  restricted_at: string | null;
  restriction_reason: string | null;
  consents: ConsentInfo[];
  pool_entry: PoolEntryInfo | null;
  pool_possible: boolean;
  approvals: ApprovalInfo[];
  can: { manage_holds: boolean; restrict: boolean; delete: boolean; export: boolean; pool_manage: boolean };
}
export interface PoolItem {
  application_id: string;
  number: string;
  name: string;
  job_title: string | null;
  tags: string[];
  remark: string | null;
  added_at: string;
  valid_until: string | null;
  matches: number;
}
export interface StatsCell {
  label: string;
  count: number | null;
}
export interface StatsData {
  k: number;
  generated_at: string;
  totals: StatsCell[];
  averages: { label: string; value: number | null; cases: number | null }[];
  by_month: StatsCell[];
  by_job: StatsCell[];
  by_facility: StatsCell[];
  by_unit: StatsCell[];
  by_source: StatsCell[];
  by_status: StatsCell[];
  includes_deleted: number | null;
}
export interface RetentionRule {
  closure_type: string;
  label: string;
  months: number;
  description: string;
  updated_at: string;
  version: number;
}
export interface UpcomingDeletion {
  application_id: string;
  number: string;
  status_label: string;
  retention_until: string;
  retention_rule_label: string | null;
  blockers: string[];
  restricted: boolean;
}
export interface DeletionLogEntry {
  id: string;
  application_number: string;
  deleted_at: string;
  kind: string;
  rule: string;
  rule_label: string | null;
  executed_by_name: string | null;
  items: Record<string, number>;
}
export interface ApprovalRuleItem {
  id: string;
  name: string;
  trigger_transition: string;
  approver_role_id: string;
  approver_role_name: string;
  org_unit_id: string | null;
  org_unit_name: string | null;
  required: boolean;
  active: boolean;
  description: string;
  version: number;
  open_requests: number;
}
export interface ApprovalRulesData {
  rules: ApprovalRuleItem[];
  roles: { id: string; name: string }[];
  units: { id: string; name: string; type: string }[];
}
