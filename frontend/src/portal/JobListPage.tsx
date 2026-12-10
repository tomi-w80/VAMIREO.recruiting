import { useQuery } from "@tanstack/react-query";
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { RichText } from "../components/RichText";
import { ErrorAlert, Loading } from "../components/ui";
import { portalApi, type JobSummary } from "./api";
import { JobFacts } from "./JobFacts";

/**
 * Stellenübersicht wie auf der Website der Gesellschaft: Überschrift und frei gepflegte Einleitung,
 * darunter jede Stelle als aufklappbare Leiste. Die Stellenanzeige wird erst beim Aufklappen geladen.
 */
export function JobListPage() {
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: portalApi.jobs });
  const info = useQuery({ queryKey: ["info"], queryFn: portalApi.info });
  const [q, setQ] = useState("");
  const [place, setPlace] = useState("");
  const places = useMemo(
    () =>
      [...new Set((jobs.data ?? []).map((j) => j.work_location))].sort((a, b) => a.localeCompare(b, "de")),
    [jobs.data],
  );
  const filtered = (jobs.data ?? []).filter(
    (j) =>
      (!place || j.work_location === place) &&
      (!q.trim() ||
        `${j.title} ${j.company ?? ""} ${j.facility ?? ""}`.toLowerCase().includes(q.trim().toLowerCase())),
  );
  return (
    <>
      <h1>{info.data?.heading ?? "Unsere Stellenangebote"}</h1>
      {info.data?.intro_html ? (
        <RichText html={info.data.intro_html} className="portal-intro" />
      ) : (
        info.data && (
          <p className="lead">Finden Sie eine passende Stelle und bewerben Sie sich direkt online.</p>
        )
      )}
      {jobs.isLoading && <Loading />}
      <ErrorAlert error={jobs.error} />
      {jobs.data && jobs.data.length > 1 && (
        <form className="portal-filter" role="search" onSubmit={(e) => e.preventDefault()}>
          <div className="field">
            <label htmlFor="suche">Suche</label>
            <input id="suche" type="search" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="ort">Arbeitsort</label>
            <select id="ort" value={place} onChange={(e) => setPlace(e.target.value)}>
              <option value="">Alle Orte</option>
              {places.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>
        </form>
      )}
      {jobs.data && (
        <p className="muted job-count" role="status" aria-live="polite">
          {filtered.length === 1 ? "1 Stelle" : `${filtered.length} Stellen`}
        </p>
      )}
      <ul className="job-accordion">
        {filtered.map((j) => (
          <JobItem key={j.slug} job={j} />
        ))}
        {info.data?.privacy_available && <PrivacyItem />}
      </ul>
      {jobs.data && jobs.data.length === 0 && <p>Derzeit sind keine Stellen ausgeschrieben.</p>}
      {info.data?.initiative_enabled && (
        <section className="initiative" aria-labelledby="initiativ">
          <h2 id="initiativ">Nichts Passendes dabei?</h2>
          <p>Senden Sie uns gern eine Initiativbewerbung.</p>
          <Link className="btn primary" to="/initiativbewerbung">
            Initiativ bewerben
          </Link>
        </section>
      )}
    </>
  );
}

/** Aufklappbare Leiste (natives details/summary: per Tastatur und Screenreader bedienbar). */
function AccordionItem({
  title,
  meta,
  children,
}: {
  title: string;
  meta?: string;
  children: (open: boolean) => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <details className="acc" onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
        <summary>
          <span className="acc-title">{title}</span>
          {meta && <span className="acc-meta">{meta}</span>}
        </summary>
        <div className="acc-body">{children(open)}</div>
      </details>
    </li>
  );
}

function JobItem({ job }: { job: JobSummary }) {
  return (
    <AccordionItem title={job.title} meta={`${job.work_location} · ${job.employment_scope}`}>
      {(open) => <JobBody job={job} open={open} />}
    </AccordionItem>
  );
}

function JobBody({ job, open }: { job: JobSummary; open: boolean }) {
  const detail = useQuery({
    queryKey: ["job", job.slug],
    queryFn: () => portalApi.job(job.slug),
    enabled: open,
  });
  return (
    <>
      <JobFacts job={job} />
      {detail.isLoading && <Loading />}
      <ErrorAlert error={detail.error} />
      {detail.data && (
        <>
          <h3>Ihre Aufgaben</h3>
          <RichText html={detail.data.description} />
          {detail.data.requirements && (
            <>
              <h3>Ihr Profil</h3>
              <RichText html={detail.data.requirements} />
            </>
          )}
          {detail.data.contact_display && (
            <>
              <h3>Ansprechpartner</h3>
              <p className="pre-line">{detail.data.contact_display}</p>
            </>
          )}
        </>
      )}
      <p className="acc-actions">
        {/* Sichtbarer Text steht am Anfang des Namens (WCAG 2.5.3); die Stelle macht den Link eindeutig */}
        <Link
          className="btn primary large"
          to={`/stellen/${job.slug}/bewerben`}
          aria-label={`Jetzt bewerben: ${job.title}`}
        >
          Jetzt bewerben
        </Link>
        <Link to={`/stellen/${job.slug}`} aria-label={`Stellenanzeige als eigene Seite: ${job.title}`}>
          Stellenanzeige als eigene Seite
        </Link>
      </p>
    </>
  );
}

function PrivacyItem() {
  return (
    <AccordionItem title="Hinweise zum Datenschutz in Bezug auf Ihre Bewerbungsunterlagen">
      {(open) => <PrivacyBody open={open} />}
    </AccordionItem>
  );
}

function PrivacyBody({ open }: { open: boolean }) {
  const q = useQuery({
    queryKey: ["legal", "datenschutz"],
    queryFn: () => portalApi.legal("datenschutz"),
    enabled: open,
    retry: false,
  });
  return (
    <>
      {q.isLoading && <Loading />}
      <ErrorAlert error={q.error} />
      {q.data && <RichText html={q.data.html} />}
      <p>
        <Link to="/datenschutz">Datenschutzhinweise als eigene Seite</Link>
      </p>
    </>
  );
}
