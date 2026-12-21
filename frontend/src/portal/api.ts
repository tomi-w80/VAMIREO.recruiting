// Öffentliche Portal-Schnittstelle (ohne Anmeldung).
import { request } from "../api/client";
import type { PortalLink } from "../api/portalLinks";

export const PORTAL = "/api/public/v1/portal";

export interface JobSummary {
  slug: string;
  title: string;
  company: string | null;
  facility: string | null;
  work_location: string;
  employment_scope: string;
  contract_type: string;
  contract_type_label: string;
  start_date: string | null;
  start_date_text: string | null;
  application_deadline: string | null;
  published_at: string | null;
}
export interface JobDetail extends JobSummary {
  description: string;
  requirements: string;
  contact_display: string | null;
  cv_required: boolean;
}
export interface FormFieldDef {
  key: string;
  label: string;
  help_text: string | null;
  type: "text" | "textarea" | "date" | "number" | "select" | "checkbox";
  options: string[];
  required: boolean;
}
export interface FormConfig {
  job: JobDetail | null;
  initiative: boolean;
  fields: FormFieldDef[];
  privacy: LegalText;
  form_token: string;
  max_file_mb: number;
  max_total_mb: number;
  max_files: number;
  categories: Record<string, string>;
}
/** Rechtstext mit bereinigtem HTML vom Server. */
export interface LegalText {
  id: string;
  version: number;
  title: string;
  html: string;
  is_draft_text: boolean;
}
export interface Company {
  name: string;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
}
export interface PortalInfo {
  initiative_enabled: boolean;
  company: Company | null;
  imprint_available: boolean;
  privacy_available: boolean;
  /** Gestaltung der Stellenübersicht (sys → Einstellungen → Karriereportal) */
  heading: string;
  intro_html: string;
  accent_color: string;
  /** Eigenes Logo des Portals; null = Logo der Anwendung */
  logo_url: string | null;
  /** Rahmen wie auf der Website (0.5.7); leere Listen = Bereich ausgeblendet */
  home_url: string;
  band_links: PortalLink[];
  sidebar_heading: string;
  sidebar_links: PortalLink[];
  sidebar_box_links: PortalLink[];
  sidebar_image_url: string | null;
  footer_links: PortalLink[];
  header_contact: boolean;
}
export interface Uploaded {
  token: string;
  filename: string;
  size_bytes: number;
  category: string;
}
export interface ConsentView {
  state: "angefordert" | "erteilt" | "abgelehnt" | "widerrufen" | "abgelaufen";
  company: string | null;
  job_title: string | null;
  valid_months: number;
  valid_until: string | null;
  notice: LegalText;
}
export interface PublicBranding {
  product_name: string;
  primary_color: string;
  logo_url: string;
  logo_custom: boolean;
}

export const portalApi = {
  branding: () => request<PublicBranding>("GET", "/api/public/v1/branding"),
  info: () => request<PortalInfo>("GET", `${PORTAL}/info`),
  legal: (kind: "impressum" | "datenschutz") =>
    request<LegalText & { published_at: string }>("GET", `${PORTAL}/legal/${kind}`),
  jobs: () => request<JobSummary[]>("GET", `${PORTAL}/jobs`),
  job: (slug: string) => request<JobDetail>("GET", `${PORTAL}/jobs/${encodeURIComponent(slug)}`),
  form: (slug: string | null) =>
    request<FormConfig>(
      "GET",
      slug ? `${PORTAL}/form?job=${encodeURIComponent(slug)}` : `${PORTAL}/form?initiative=true`,
    ),
  upload: (file: File, category: string, submissionKey: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("category", category);
    fd.append("submission_key", submissionKey);
    return request<Uploaded>("POST", `${PORTAL}/uploads`, fd);
  },
  discard: (token: string, submissionKey: string) =>
    request<null>("POST", `${PORTAL}/uploads/discard`, { token, submission_key: submissionKey }),
  consent: (token: string) =>
    request<ConsentView>("GET", `/api/public/v1/pool-consent/${encodeURIComponent(token)}`),
  consentAction: (token: string, action: "grant" | "decline" | "withdraw") =>
    request<ConsentView>("POST", `/api/public/v1/pool-consent/${encodeURIComponent(token)}/${action}`),
  submit: (body: unknown) => request<{ number: string }>("POST", `${PORTAL}/applications`, body),
};
