import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { ApplicationDetail } from "../../api/types";
import { MAIL_STATUS, SCAN_STATUS, formatBytes, formatDate, formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Loading } from "../../components/ui";

const scan = (s: string) => SCAN_STATUS[s] ?? { label: s, kind: "" };
const mail = (s: string) => MAIL_STATUS[s] ?? { label: s, kind: "" };

export function ApplicationDetailPage() {
  const { id = "" } = useParams();
  const app = useQuery({
    queryKey: ["application", id],
    queryFn: () => api.get<ApplicationDetail>(`/applications/${id}`),
    staleTime: 0,
  });
  const requeue = useAction(
    (msgId: string) => api.post(`/applications/${id}/messages/${msgId}/requeue`),
    [["application", id]],
  );
  if (app.isLoading) return <Loading />;
  if (!app.data) return <ErrorAlert error={app.error} />;
  const a = app.data;
  const address = [a.street, [a.postal_code, a.city].filter(Boolean).join(" "), a.country]
    .filter(Boolean)
    .join(", ");
  return (
    <>
      <div className="page-head">
        <div>
          <h1>
            {a.first_name} {a.last_name}
          </h1>
          <p className="muted">
            <span className="mono">{a.number}</span> · {a.is_initiative ? "Initiativbewerbung" : a.job_title}{" "}
            · <span className="badge">{a.status_label}</span>
          </p>
        </div>
      </div>
      <div className="grid grid-2">
        <section className="card" aria-labelledby="person">
          <h2 id="person">Kontakt</h2>
          <dl className="facts">
            <dt>E-Mail</dt>
            <dd>{a.email ? <a href={`mailto:${a.email}`}>{a.email}</a> : "–"}</dd>
            <dt>Telefon</dt>
            <dd>{a.phone ?? "–"}</dd>
            <dt>Anschrift</dt>
            <dd>{address || "–"}</dd>
          </dl>
        </section>
        <section className="card" aria-labelledby="verfahren">
          <h2 id="verfahren">Verfahren</h2>
          <dl className="facts">
            <dt>Stelle</dt>
            <dd>
              {a.job_posting_id ? (
                <Link to={`/stellen/${a.job_posting_id}`}>{a.job_title}</Link>
              ) : (
                "Initiativbewerbung"
              )}
            </dd>
            <dt>Zuständig</dt>
            <dd>{a.owning_org_unit_name}</dd>
            <dt>Eingang</dt>
            <dd>{formatDateTime(a.received_at)}</dd>
            <dt>Herkunft</dt>
            <dd>
              {a.source_label}
              {a.source_detail ? ` (${a.source_detail})` : ""}
            </dd>
            <dt>Bearbeitungsfrist</dt>
            <dd>{formatDateTime(a.due_at)}</dd>
            <dt>Datenschutz</dt>
            <dd>
              {a.privacy_notice_version
                ? `Hinweise Fassung ${a.privacy_notice_version}, bestätigt ${formatDateTime(a.privacy_acknowledged_at)}`
                : "nicht dokumentiert"}
            </dd>
          </dl>
        </section>
      </div>
      <section className="card" aria-labelledby="angaben">
        <h2 id="angaben">Angaben</h2>
        <dl className="facts">
          <dt>Frühester Eintritt</dt>
          <dd>{formatDate(a.earliest_start_date)}</dd>
          <dt>Wochenarbeitszeit</dt>
          <dd>{a.desired_weekly_hours ? `${String(a.desired_weekly_hours).replace(".", ",")} Std.` : "–"}</dd>
          {Object.entries(a.custom_fields).map(([k, v]) => (
            <div key={k} style={{ display: "contents" }}>
              <dt>{k}</dt>
              <dd>{typeof v === "boolean" ? (v ? "Ja" : "Nein") : String(v)}</dd>
            </div>
          ))}
        </dl>
        {a.motivation_text && (
          <>
            <h3>Persönliche Nachricht</h3>
            <p className="pre-line">{a.motivation_text}</p>
          </>
        )}
      </section>
      {a.documents && (
        <section className="card" aria-labelledby="unterlagen">
          <h2 id="unterlagen">Unterlagen</h2>
          {a.documents.length === 0 ? (
            <p className="muted">Keine Unterlagen.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Art</th>
                    <th>Datei</th>
                    <th>Größe</th>
                    <th>Prüfung</th>
                  </tr>
                </thead>
                <tbody>
                  {a.documents.map((d) => (
                    <tr key={d.id}>
                      <td>{d.category_label}</td>
                      <td>
                        {d.scan_status === "clean" ? (
                          <a href={`/api/internal/v1/applications/${a.id}/documents/${d.id}/download`}>
                            {d.original_filename}
                          </a>
                        ) : (
                          d.original_filename
                        )}
                      </td>
                      <td>{formatBytes(d.size_bytes)}</td>
                      <td>
                        <span className={`badge ${scan(d.scan_status).kind}`}>
                          {scan(d.scan_status).label}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {a.documents.some((d) => d.scan_status === "pending") && (
            <p className="muted">Dateien in Prüfung sind erst nach der Virenprüfung abrufbar.</p>
          )}
        </section>
      )}
      {a.messages && (
        <section className="card" aria-labelledby="kommunikation">
          <h2 id="kommunikation">E-Mails an die Bewerberin bzw. den Bewerber</h2>
          <ErrorAlert error={requeue.error} />
          {a.messages.length === 0 ? (
            <p className="muted">Keine E-Mails.</p>
          ) : (
            <ul className="plain">
              {a.messages.map((m) => (
                <li key={m.id} className="message">
                  <div className="row">
                    <strong>{m.subject}</strong>
                    <span className={`badge ${mail(m.status).kind}`}>{mail(m.status).label}</span>
                  </div>
                  <div className="muted">
                    an {m.to_address} · erstellt {formatDateTime(m.created_at)}
                    {m.handed_over_at && ` · übergeben ${formatDateTime(m.handed_over_at)}`}
                    {m.status === "ausstehend" &&
                      m.attempts > 0 &&
                      ` · Versuch ${m.attempts} von ${m.max_attempts}, nächster ${formatDateTime(m.next_attempt_at)}`}
                  </div>
                  {m.last_error && m.status !== "an_smtp_uebergeben" && (
                    <Alert kind="warn">Letzter Fehler: {m.last_error}</Alert>
                  )}
                  {m.status === "fehlgeschlagen" && a.can_requeue && (
                    <button
                      className="btn small"
                      onClick={() => requeue.mutate(m.id)}
                      disabled={requeue.isPending}
                    >
                      Erneut senden
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <section className="card" aria-labelledby="verlauf">
        <h2 id="verlauf">Statusverlauf</h2>
        <ol>
          {a.history.map((h, i) => (
            <li key={i}>
              {formatDateTime(h.created_at)} – {h.to_label} ({h.transition_key})
              {h.actor_name ? `, ${h.actor_name}` : ""}
            </li>
          ))}
        </ol>
        <p className="muted">
          Weitere Bearbeitungsschritte (Prüfung, Weiterleitung, Entscheidung) folgen mit Version 0.3.0.
        </p>
      </section>
    </>
  );
}
