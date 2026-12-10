import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { ApplicationSummary, Job } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { CONTRACT_TYPES, formatDate, formatDateTime } from "../../components/format";
import { RichText } from "../../components/RichText";
import { Alert, Dialog, ErrorAlert, Field, Loading, useConfirm } from "../../components/ui";
import { statusBadge } from "./JobsPage";

const CAN = {
  publish: ["entwurf", "geplant", "deaktiviert", "abgelaufen"],
  schedule: ["entwurf", "deaktiviert", "abgelaufen"],
  deactivate: ["geplant", "veroeffentlicht"],
  archive: ["entwurf", "geplant", "veroeffentlicht", "deaktiviert", "abgelaufen"],
} satisfies Record<string, string[]>;

export function JobDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { can } = useAuth();
  const job = useQuery({ queryKey: ["job", id], queryFn: () => api.get<Job>(`/jobs/${id}`) });
  const apps = useQuery({
    queryKey: ["applications", "job", id],
    queryFn: () => api.get<ApplicationSummary[]>(`/applications?job_posting_id=${id}`),
    enabled: can("application.list_summary"),
  });
  const { confirm, element } = useConfirm();
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [when, setWhen] = useState("");
  const status = useAction(
    (b: { action: string; publish_at?: string }) =>
      api.post<Job>(`/jobs/${id}/status`, { ...b, version: job.data?.version }),
    [["job", id], ["jobs"]],
  );
  const duplicate = useAction(() => api.post<Job>(`/jobs/${id}/duplicate`), [["jobs"]]);
  if (job.isLoading) return <Loading />;
  if (!job.data) return <ErrorAlert error={job.error} />;
  const j = job.data;
  const act = async (action: string, text: string) => {
    if (await confirm(text)) status.mutate({ action });
  };
  return (
    <>
      {element}
      <div className="page-head">
        <div>
          <h1>{j.title}</h1>
          <p className="muted">
            <span className="mono">{j.posting_number}</span> ·{" "}
            <span className={`badge ${statusBadge(j.status)}`}>{j.status_label}</span>
            {j.accepting && " · nimmt Bewerbungen an"}
          </p>
        </div>
        <div className="row">
          {j.can_manage && j.status !== "archiviert" && (
            <Link className="btn" to={`/stellen/${j.id}/bearbeiten`}>
              Bearbeiten
            </Link>
          )}
          {can("job.manage") && (
            <button
              className="btn"
              onClick={async () => {
                const copy = await duplicate.mutateAsync(undefined).catch(() => null);
                if (copy) navigate(`/stellen/${copy.id}`);
              }}
            >
              Duplizieren
            </button>
          )}
        </div>
      </div>
      <ErrorAlert error={status.error ?? duplicate.error} />
      {(j.can_publish || j.can_archive) && (
        <section className="card" aria-labelledby="veroeffentlichung">
          <h2 id="veroeffentlichung">Veröffentlichung</h2>
          {j.status === "geplant" && (
            <Alert kind="info">Geplante Veröffentlichung: {formatDateTime(j.publish_at)}</Alert>
          )}
          <div className="row">
            {j.can_publish && CAN.publish.includes(j.status) && (
              <button className="btn primary" onClick={() => act("publish", "Stelle jetzt veröffentlichen?")}>
                Jetzt veröffentlichen
              </button>
            )}
            {j.can_publish && CAN.schedule.includes(j.status) && (
              <button className="btn" onClick={() => setScheduleOpen(true)}>
                Veröffentlichung planen
              </button>
            )}
            {j.can_publish && CAN.deactivate.includes(j.status) && (
              <button
                className="btn"
                onClick={() =>
                  act("deactivate", "Stelle deaktivieren? Sie ist dann nicht mehr im Portal sichtbar.")
                }
              >
                Deaktivieren
              </button>
            )}
            {j.can_archive && CAN.archive.includes(j.status) && (
              <button
                className="btn danger"
                onClick={() =>
                  act(
                    "archive",
                    "Stelle archivieren? Archivierte Stellen können nicht mehr bearbeitet werden.",
                  )
                }
              >
                Archivieren
              </button>
            )}
          </div>
        </section>
      )}
      <Dialog
        open={scheduleOpen}
        title="Veröffentlichung planen"
        onClose={() => setScheduleOpen(false)}
        footer={
          <>
            <button className="btn" onClick={() => setScheduleOpen(false)}>
              Abbrechen
            </button>
            <button
              className="btn primary"
              disabled={!when}
              onClick={() => {
                status.mutate({ action: "schedule", publish_at: new Date(when).toISOString() });
                setScheduleOpen(false);
              }}
            >
              Planen
            </button>
          </>
        }
      >
        <Field
          label="Veröffentlichen am"
          type="datetime-local"
          value={when}
          onChange={(e) => setWhen(e.target.value)}
        />
      </Dialog>

      <div className="grid grid-2">
        <section className="card" aria-labelledby="eckdaten">
          <h2 id="eckdaten">Eckdaten</h2>
          <dl className="facts">
            <dt>Zuständig</dt>
            <dd>{j.responsible_department_name}</dd>
            <dt>Arbeitsort</dt>
            <dd>{j.work_location}</dd>
            <dt>Umfang</dt>
            <dd>{j.employment_scope}</dd>
            <dt>Vertragsart</dt>
            <dd>{CONTRACT_TYPES[j.contract_type]}</dd>
            <dt>Beginn</dt>
            <dd>{j.start_date_text || formatDate(j.start_date)}</dd>
            <dt>Bewerbungsfrist</dt>
            <dd>{formatDate(j.application_deadline)}</dd>
            <dt>Lebenslauf</dt>
            <dd>{j.cv_required ? "Pflicht" : "optional"}</dd>
            <dt>Veröffentlicht</dt>
            <dd>{formatDateTime(j.published_at)}</dd>
            <dt>Ende</dt>
            <dd>{formatDateTime(j.unpublish_at)}</dd>
          </dl>
        </section>
        <section className="card" aria-labelledby="link">
          <h2 id="link">Öffentlicher Link</h2>
          <p>
            <a href={j.public_url} target="_blank" rel="noreferrer">
              {j.public_url}
            </a>
          </p>
          {!j.accepting && (
            <p className="muted">Die Seite ist erst erreichbar, solange die Stelle veröffentlicht ist.</p>
          )}
          <img
            className="qr"
            src={`/api/internal/v1/jobs/${j.id}/qr.svg`}
            alt={`QR-Code zur Stellenseite ${j.title}`}
            width={180}
            height={180}
          />
          <p>
            <a
              className="btn small"
              href={`/api/internal/v1/jobs/${j.id}/qr.svg`}
              download={`qr-${j.posting_number}.svg`}
            >
              QR-Code herunterladen
            </a>
          </p>
        </section>
      </div>
      <section className="card" aria-labelledby="text">
        <h2 id="text">Ausschreibungstext</h2>
        <h3>Aufgaben</h3>
        <RichText html={j.description} />
        {j.requirements && (
          <>
            <h3>Anforderungen</h3>
            <RichText html={j.requirements} />
          </>
        )}
      </section>
      {apps.data && (
        <section className="card" aria-labelledby="bewerbungen">
          <h2 id="bewerbungen">Bewerbungen ({apps.data.length})</h2>
          <ul>
            {apps.data.map((a) => (
              <li key={a.id}>
                <Link to={`/bewerbungen/${a.id}`}>{a.number}</Link> – {a.status_label}, eingegangen{" "}
                {formatDateTime(a.received_at)}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
