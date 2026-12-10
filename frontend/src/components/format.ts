// Anzeige immer in Europe/Berlin (Pflichtenheft: fachliche Zeitzone).
const dt = new Intl.DateTimeFormat("de-DE", {
  timeZone: "Europe/Berlin",
  dateStyle: "medium",
  timeStyle: "short",
});
const d = new Intl.DateTimeFormat("de-DE", { timeZone: "Europe/Berlin", dateStyle: "medium" });

export const formatDateTime = (v: string | null | undefined) => (v ? dt.format(new Date(v)) : "–");
export const formatDate = (v: string | null | undefined) =>
  v ? d.format(new Date(v.length === 10 ? `${v}T12:00:00Z` : v)) : "–";

export const SCOPE_LABELS: Record<string, string> = {
  global: "Gesamte Organisation",
  org_unit: "Organisationseinheit (inkl. untergeordneter)",
  assigned: "Nur zugewiesene Bewerbungen",
  participation: "Beteiligung (nur bei offener Anfrage)",
};
export const CONSENT_STATES: Record<string, { label: string; kind: "ok" | "warn" | "err" | "" }> = {
  angefordert: { label: "Angefordert", kind: "warn" },
  erteilt: { label: "Erteilt", kind: "ok" },
  abgelehnt: { label: "Abgelehnt", kind: "" },
  widerrufen: { label: "Widerrufen", kind: "err" },
  abgelaufen: { label: "Abgelaufen", kind: "" },
};
export const APPROVAL_STATES: Record<string, { label: string; kind: "ok" | "warn" | "err" | "" }> = {
  offen: { label: "Offen", kind: "warn" },
  erteilt: { label: "Erteilt", kind: "ok" },
  verweigert: { label: "Verweigert", kind: "err" },
  zurueckgezogen: { label: "Gegenstandslos", kind: "" },
};
export const UNIT_TYPES: Record<string, string> = {
  gesellschaft: "Gesellschaft",
  standort: "Standort",
  einrichtung: "Einrichtung",
  fachbereich: "Fachbereich",
  abteilung: "Abteilung",
};
export const MEMBER_FUNCTIONS: Record<string, string> = {
  verantwortlich: "Verantwortlich",
  stellvertretung: "Stellvertretung",
  zustaendig: "Zuständig",
  mitarbeiter: "Mitarbeiter/in",
};

export const CONTRACT_TYPES: Record<string, string> = {
  unbefristet: "Unbefristet",
  befristet: "Befristet",
  minijob: "Minijob",
  ausbildung: "Ausbildung",
  sonstige: "Sonstige",
};
export const SOURCES: Record<string, string> = {
  online: "Onlineportal",
  email: "E-Mail",
  post: "Post",
  persoenlich: "Persönliche Übergabe",
  personalvermittlung: "Personalvermittlung",
  jobportal: "Externes Jobportal",
  sonstige: "Sonstige",
};
export const SCAN_STATUS: Record<string, { label: string; kind: "ok" | "warn" | "err" | "" }> = {
  staging: { label: "Nicht abgesendet", kind: "" },
  pending: { label: "Wird geprüft", kind: "warn" },
  clean: { label: "Geprüft", kind: "ok" },
  infected: { label: "Gesperrt (Schadsoftware)", kind: "err" },
  error: { label: "Prüfung fehlgeschlagen – gesperrt", kind: "err" },
};
export const MAIL_STATUS: Record<string, { label: string; kind: "ok" | "warn" | "err" | "" }> = {
  ausstehend: { label: "Ausstehend", kind: "warn" },
  wird_gesendet: { label: "Wird gesendet", kind: "warn" },
  an_smtp_uebergeben: { label: "An Mailserver übergeben", kind: "ok" },
  fehlgeschlagen: { label: "Fehlgeschlagen", kind: "err" },
  abgebrochen: { label: "Abgebrochen", kind: "" },
};
export const formatBytes = (bytes: number) =>
  bytes >= 1024 * 1024
    ? `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`
    : `${Math.ceil(bytes / 1024)} KB`;
/** Einheitenname mit Einrückung nach Tiefe für Auswahllisten. */
export const unitLabel = (u: { name: string; path: string }) =>
  `${" ".repeat(Math.max(0, u.path.split("/").filter(Boolean).length - 1))}${u.name}`;
export const STATUS_LABELS: Record<string, string> = {
  neu_eingegangen: "Neu eingegangen",
  in_pruefung: "In Prüfung",
  unterlagen_angefordert: "Unterlagen angefordert",
  im_fachbereich: "Im Fachbereich",
  zurueckgestellt: "Zurückgestellt",
  einladung_vorgeschlagen: "Einladung vorgeschlagen",
  ablehnung_vorgeschlagen: "Ablehnung vorgeschlagen",
  eingeladen: "Eingeladen",
  gespraech_durchgefuehrt: "Gespräch durchgeführt",
  in_entscheidungsfindung: "In Entscheidungsfindung",
  zusage_erteilt: "Zusage erteilt",
  eingestellt: "Eingestellt",
  abgelehnt: "Abgelehnt",
  zurueckgezogen: "Zurückgezogen",
  abgeschlossen: "Abgeschlossen",
};
export const CLOSED_STATUSES = ["eingestellt", "abgelehnt", "zurueckgezogen", "abgeschlossen"];
export const DECISION_LABELS: Record<string, string> = {
  einladung: "Einladung",
  ablehnung: "Ablehnung",
  vertagung: "Vertagung",
};
export const CATEGORIES: Record<string, string> = {
  lebenslauf: "Lebenslauf",
  anschreiben: "Anschreiben",
  zeugnis: "Zeugnis",
  nachweis: "Weiterer Nachweis",
  sonstiges: "Sonstiges",
};
