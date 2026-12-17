import type { IconName } from "./Icon";

export interface NavItem {
  to: string;
  label: string;
  perm?: string;
  /** Pfade, bei denen der Eintrag zusätzlich als aktiv gilt (z. B. Detailseiten). */
  match?: (path: string) => boolean;
}
export interface NavGroup {
  id: string;
  label: string;
  icon: IconName;
  items: NavItem[];
}
export interface NavLeaf extends NavItem {
  icon: IconName;
}
export type NavEntry = NavLeaf | NavGroup;

export const isGroup = (e: NavEntry): e is NavGroup => "items" in e;

/** Fachlicher Bereich „recruiting“. */
export const WORK_NAV: NavEntry[] = [
  { to: "/", label: "Übersicht", icon: "home" },
  {
    id: "bewerbungen",
    label: "Bewerbungen",
    icon: "applications",
    items: [
      {
        to: "/bewerbungen",
        label: "Alle Bewerbungen",
        perm: "application.list_summary",
        match: (p) => p.startsWith("/bewerbungen/") && p !== "/bewerbungen/erfassen",
      },
      { to: "/bewerbungen?view=tafel", label: "Tafel", perm: "application.list_summary" },
      { to: "/kalender", label: "Kalender", perm: "application.list_summary" },
      {
        to: "/e-mail-eingang",
        label: "E-Mail-Eingang",
        perm: "application.mail_intake",
        match: (p) => p.startsWith("/e-mail-eingang/"),
      },
      { to: "/bewerbungen/erfassen", label: "Bewerbung erfassen", perm: "application.create_manual" },
      { to: "/pool", label: "Bewerberpool", perm: "pool.read" },
    ],
  },
  {
    id: "stellen",
    label: "Stellen",
    icon: "jobs",
    items: [
      {
        to: "/stellen",
        label: "Alle Stellen",
        perm: "job.read",
        match: (p) => /^\/stellen\/(?!neu$|signaturen$)/.test(p),
      },
      { to: "/stellen/neu", label: "Neue Stelle", perm: "job.manage" },
      { to: "/stellen/signaturen", label: "Signaturen", perm: "job.contact_signatures" },
    ],
  },
  { to: "/auswertungen", label: "Auswertungen", icon: "stats", perm: "stats.read" },
  { to: "/loeschuebersicht", label: "Löschübersicht", icon: "shield", perm: "retention.read" },
];

/** Systembereich „sys“: Verwaltung und Konfiguration (keine fachlichen Rechte, CLAUDE.md Regel 5). */
export const SYS_NAV: NavGroup[] = [
  {
    id: "zugang",
    label: "Benutzer und Rechte",
    icon: "users",
    items: [
      {
        to: "/admin/benutzer",
        label: "Benutzer",
        perm: "system.users.manage",
        match: (p) => p.startsWith("/admin/benutzer/"),
      },
      { to: "/admin/rollen", label: "Rollen und Rechte", perm: "system.roles.manage" },
      { to: "/admin/organisation", label: "Organisation", perm: "system.org.manage" },
      { to: "/admin/ldap", label: "LDAP / Active Directory", perm: "system.ldap.manage" },
    ],
  },
  {
    id: "eingang",
    label: "Bewerbungseingang",
    icon: "intake",
    items: [
      { to: "/admin/formularfelder", label: "Formularfelder", perm: "config.form.manage" },
      { to: "/admin/datenschutz", label: "Datenschutz und Impressum", perm: "config.privacy_notices.manage" },
      { to: "/admin/vorlagen", label: "E-Mail-Vorlagen", perm: "config.templates.manage" },
      { to: "/admin/fristen", label: "Fristen und Eskalation", perm: "config.escalation.manage" },
    ],
  },
  {
    id: "datenschutz",
    label: "Datenschutz",
    icon: "shield",
    items: [
      { to: "/admin/aufbewahrung", label: "Aufbewahrung und Löschung", perm: "config.retention.manage" },
      { to: "/admin/beteiligung", label: "Beteiligung und Freigaben", perm: "config.approvals.manage" },
    ],
  },
  {
    id: "system",
    label: "System",
    icon: "system",
    items: [
      { to: "/admin/einstellungen", label: "Einstellungen", perm: "system.settings.manage" },
      { to: "/admin/e-mail", label: "E-Mail-Versand", perm: "system.smtp.manage" },
      { to: "/admin/e-mail-eingang", label: "E-Mail-Eingang (Postfach)", perm: "system.mail_intake.manage" },
      { to: "/admin/feiertage", label: "Feiertage", perm: "system.holidays.manage" },
      { to: "/admin/protokoll", label: "Audit-Protokoll", perm: "audit.read" },
      { to: "/admin/system", label: "Systeminformationen", perm: "system.info.read" },
    ],
  },
];

/** Info-Gruppe im Systembereich: für alle angemeldeten Personen sichtbar (keine Rechte nötig). */
export const INFO_NAV: NavGroup = {
  id: "info",
  label: "Info",
  icon: "info",
  items: [
    { to: "/admin/software-info", label: "Software-Info" },
    { to: "/admin/handbuch", label: "Handbuch", match: (p) => p.startsWith("/admin/handbuch/") },
  ],
};
SYS_NAV.push(INFO_NAV);

/** Verwaltungseinträge des Systembereichs als flache Liste (Startseite; ohne die Info-Gruppe). */
export const ADMIN_NAV: NavItem[] = SYS_NAV.filter((g) => g !== INFO_NAV).flatMap((g) => g.items);

export function visibleEntries(entries: NavEntry[], can: (perm: string) => boolean): NavEntry[] {
  return entries
    .map((e) => (isGroup(e) ? { ...e, items: e.items.filter((i) => !i.perm || can(i.perm)) } : e))
    .filter((e) => (isGroup(e) ? e.items.length > 0 : !e.perm || can(e.perm)));
}

/** `path` enthält ggf. die Suchparameter; Einträge mit Parametern gelten nur bei genau diesen. */
export function isActive(item: NavItem, path: string): boolean {
  const [pathname = "", search = ""] = path.split("?");
  if (item.to.includes("?")) return path === item.to;
  const view = new URLSearchParams(search).get("view");
  if (pathname === "/bewerbungen" && view === "tafel") return false;
  return pathname === item.to || (item.match?.(pathname) ?? false);
}
