// Verweise im Rahmen des Karriereportals (0.5.7): Band, Seitennavigation und Fußzeile wie auf der Website.
// Gepflegt unter sys → Einstellungen → Karriereportal, eine Zeile je Verweis: „Bezeichnung | Adresse“,
// in der Fußzeile optional „| Symbol“.

export const PORTAL_ICONS = {
  frage: "Fragezeichen",
  telefon: "Telefon",
  auto: "Auto",
  fahne: "Fahne",
  dokument: "Dokument",
  info: "Info",
  paragraf: "Paragraf",
  brief: "Brief",
  haus: "Haus",
} as const;
export type PortalIcon = keyof typeof PORTAL_ICONS;

export interface PortalLink {
  label: string;
  url: string;
  icon?: PortalIcon | null;
}

export function formatLinks(links: PortalLink[], withIcon = false): string {
  return links.map((l) => [l.label, l.url, ...(withIcon && l.icon ? [l.icon] : [])].join(" | ")).join("\n");
}

/** Zeilen in Verweise umwandeln; Fehler mit Zeilennummer, damit sie am Eingabefeld erscheinen. */
export function parseLinks(text: string, withIcon = false): { links: PortalLink[]; error: string | null } {
  const links: PortalLink[] = [];
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = (lines[i] ?? "").trim();
    if (!line) continue;
    const parts = line.split("|").map((p) => p.trim());
    const [label, url, icon] = parts;
    if (parts.length < 2 || parts.length > (withIcon ? 3 : 2) || !label || !url)
      return {
        links,
        error: `Zeile ${i + 1}: Bitte im Format „Bezeichnung | Adresse“${withIcon ? " (optional „| Symbol“)" : ""} angeben.`,
      };
    if (icon && !(icon in PORTAL_ICONS))
      return {
        links,
        error: `Zeile ${i + 1}: Unbekanntes Symbol „${icon}“. Möglich: ${Object.keys(PORTAL_ICONS).join(", ")}.`,
      };
    links.push(withIcon ? { label, url, icon: (icon as PortalIcon) || null } : { label, url });
  }
  return { links, error: null };
}

/**
 * Zeigt ein Verweis auf das Karriereportal selbst (gleicher Server, Pfad /karriere…)? Dann wird er
 * innerhalb des Portals geöffnet und als aktuelle Seite hervorgehoben. Rückgabe: Pfad im Portal.
 */
export function portalPath(url: string): string | null {
  try {
    const u = new URL(url, window.location.href);
    if (u.origin !== window.location.origin) return null;
    if (u.pathname === "/karriere" || u.pathname.startsWith("/karriere/"))
      return u.pathname.slice("/karriere".length) || "/";
  } catch {
    return null;
  }
  return null;
}
