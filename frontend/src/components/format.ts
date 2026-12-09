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
  participation: "Beteiligung",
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
