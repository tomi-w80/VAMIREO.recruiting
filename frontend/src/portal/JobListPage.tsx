import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { formatDate } from "../components/format";
import { ErrorAlert, Loading } from "../components/ui";
import { portalApi, type JobSummary } from "./api";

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
      <h1>Stellenangebote</h1>
      <p className="lead">Finden Sie eine passende Stelle und bewerben Sie sich direkt online.</p>
      {jobs.isLoading && <Loading />}
      <ErrorAlert error={jobs.error} />
      {jobs.data && jobs.data.length > 0 && (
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
        <p className="muted" role="status" aria-live="polite">
          {filtered.length === 1 ? "1 Stelle" : `${filtered.length} Stellen`}
        </p>
      )}
      <ul className="job-list">
        {filtered.map((j) => (
          <JobCard key={j.slug} job={j} />
        ))}
      </ul>
      {jobs.data && jobs.data.length === 0 && <p>Derzeit sind keine Stellen ausgeschrieben.</p>}
      {info.data?.initiative_enabled && (
        <section className="card initiative" aria-labelledby="initiativ">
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

function JobCard({ job }: { job: JobSummary }) {
  return (
    <li className="card job-card">
      <h2>
        <Link to={`/stellen/${job.slug}`}>{job.title}</Link>
      </h2>
      <dl className="facts">
        {(job.facility || job.company) && (
          <div>
            <dt>Einrichtung</dt>
            <dd>{[job.facility, job.company].filter(Boolean).join(", ")}</dd>
          </div>
        )}
        <div>
          <dt>Arbeitsort</dt>
          <dd>{job.work_location}</dd>
        </div>
        <div>
          <dt>Umfang</dt>
          <dd>
            {job.employment_scope}, {job.contract_type_label}
          </dd>
        </div>
        {job.application_deadline && (
          <div>
            <dt>Bewerbungsfrist</dt>
            <dd>{formatDate(job.application_deadline)}</dd>
          </div>
        )}
      </dl>
    </li>
  );
}
