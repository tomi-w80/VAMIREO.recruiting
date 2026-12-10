import { NavLink, useParams } from "react-router-dom";
import { DOCS } from "./docs";
import { headings, Markdown } from "./Markdown";

const BOOKS = {
  "": {
    title: "Benutzerhandbuch",
    intro: "Bedienung für Personalabteilung, Fachbereiche und weitere berechtigte Mitarbeitende.",
    source: DOCS.userHandbook,
  },
  administration: {
    title: "Administrationshandbuch",
    intro: "Einrichtung und Verwaltung: Benutzer, Rollen, LDAP, E-Mail, Vorlagen, Rechtstexte und Betrieb.",
    source: DOCS.adminHandbook,
  },
} as const;

/** Entfernt die erste Überschrift (Dokumenttitel); die Seite hat ihre eigene. */
function body(source: string): string {
  return source.replace(/^# .*\n/, "");
}

/** Fortlaufend gepflegtes Handbuch (docs/BENUTZERHANDBUCH.md, docs/ADMINISTRATION.md). */
export default function HandbookPage() {
  const { book = "" } = useParams();
  const current = BOOKS[book as keyof typeof BOOKS] ?? BOOKS[""];
  const text = body(current.source);
  const toc = headings(text);
  return (
    <>
      <div className="page-head">
        <div>
          <h1>{current.title}</h1>
          <p className="muted">{current.intro}</p>
        </div>
      </div>
      <nav className="tabs" aria-label="Handbücher">
        <NavLink end to="/admin/handbuch">
          Benutzerhandbuch
        </NavLink>
        <NavLink to="/admin/handbuch/administration">Administrationshandbuch</NavLink>
      </nav>
      <div className="handbook">
        <nav className="card handbook-toc" aria-label="Inhalt">
          <h2>Inhalt</h2>
          <ul>
            {toc.map((h) => (
              <li key={h.id} className={h.level === 3 ? "sub" : undefined}>
                <a href={`#${h.id}`}>{h.text}</a>
              </li>
            ))}
          </ul>
        </nav>
        <article className="card handbook-body">
          <Markdown source={text} />
        </article>
      </div>
    </>
  );
}
