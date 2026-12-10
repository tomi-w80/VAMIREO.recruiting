import { formatDate } from "../components/format";
import type { JobSummary } from "./api";

/** Eckdaten einer Stelle (Stellenseite und aufgeklappte Stelle in der Übersicht). */
export function JobFacts({ job, className = "facts" }: { job: JobSummary; className?: string }) {
  return (
    <dl className={className}>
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
        <dd>{job.employment_scope}</dd>
      </div>
      <div>
        <dt>Vertragsart</dt>
        <dd>{job.contract_type_label}</dd>
      </div>
      {(job.start_date || job.start_date_text) && (
        <div>
          <dt>Beginn</dt>
          <dd>{job.start_date_text || formatDate(job.start_date)}</dd>
        </div>
      )}
      {job.application_deadline && (
        <div>
          <dt>Bewerbungsfrist</dt>
          <dd>{formatDate(job.application_deadline)}</dd>
        </div>
      )}
    </dl>
  );
}
