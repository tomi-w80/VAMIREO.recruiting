import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { formatDate } from "../components/format";
import { ErrorAlert, Loading } from "../components/ui";
import { portalApi } from "./api";

export function Paragraphs({ text }: { text: string }) {
  // Reiner Text; Absätze und Zeilen bleiben erhalten, kein HTML.
  return (
    <>
      {text
        .split(/\n\s*\n/)
        .filter((p) => p.trim())
        .map((p, i) => (
          <p key={i} className="pre-line">
            {p.trim()}
          </p>
        ))}
    </>
  );
}

export function JobPage() {
  const { slug = "" } = useParams();
  const job = useQuery({ queryKey: ["job", slug], queryFn: () => portalApi.job(slug) });
  if (job.isLoading) return <Loading />;
  if (job.error)
    return (
      <>
        <h1>Stelle nicht verfügbar</h1>
        {job.error instanceof ApiError && job.error.status === 404 ? (
          <p>Diese Stelle ist nicht (mehr) ausgeschrieben.</p>
        ) : (
          <ErrorAlert error={job.error} />
        )}
        <Link to="/">Zur Stellenübersicht</Link>
      </>
    );
  const j = job.data!;
  return (
    <article>
      <p>
        <Link to="/">← Alle Stellen</Link>
      </p>
      <h1>{j.title}</h1>
      <dl className="facts wide">
        {(j.facility || j.company) && (
          <div>
            <dt>Einrichtung</dt>
            <dd>{[j.facility, j.company].filter(Boolean).join(", ")}</dd>
          </div>
        )}
        <div>
          <dt>Arbeitsort</dt>
          <dd>{j.work_location}</dd>
        </div>
        <div>
          <dt>Umfang</dt>
          <dd>{j.employment_scope}</dd>
        </div>
        <div>
          <dt>Vertragsart</dt>
          <dd>{j.contract_type_label}</dd>
        </div>
        {(j.start_date || j.start_date_text) && (
          <div>
            <dt>Beginn</dt>
            <dd>{j.start_date_text || formatDate(j.start_date)}</dd>
          </div>
        )}
        {j.application_deadline && (
          <div>
            <dt>Bewerbungsfrist</dt>
            <dd>{formatDate(j.application_deadline)}</dd>
          </div>
        )}
      </dl>
      <section aria-labelledby="aufgaben">
        <h2 id="aufgaben">Ihre Aufgaben</h2>
        <Paragraphs text={j.description} />
      </section>
      {j.requirements.trim() && (
        <section aria-labelledby="profil">
          <h2 id="profil">Ihr Profil</h2>
          <Paragraphs text={j.requirements} />
        </section>
      )}
      {j.contact_display && (
        <section aria-labelledby="kontakt">
          <h2 id="kontakt">Ansprechpartner</h2>
          <p className="pre-line">{j.contact_display}</p>
        </section>
      )}
      <p>
        <Link className="btn primary large" to={`/stellen/${j.slug}/bewerben`}>
          Jetzt bewerben
        </Link>
      </p>
    </article>
  );
}
