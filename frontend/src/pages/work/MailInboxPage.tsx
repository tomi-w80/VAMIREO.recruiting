import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { ApplicationSummary } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { CATEGORIES, SCAN_STATUS, STATUS_LABELS, formatBytes, formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Field, Loading, SelectField, useConfirm } from "../../components/ui";

export interface MailSummary {
  id: string;
  status: "neu" | "verworfen";
  received_at: string;
  from_name: string | null;
  from_address: string | null;
  subject: string | null;
  attachment_count: number;
  rejected_count: number;
  blocked_count: number;
  discard_reason: string | null;
  discard_label: string | null;
  purge_after: string | null;
}
export interface MailAttachment {
  id: string;
  filename: string;
  size_bytes: number;
  detected_type: string;
  scan_status: string;
}
export interface MailDetail extends MailSummary {
  body_text: string | null;
  body_truncated: boolean;
  attachments: MailAttachment[];
  rejected_attachments: { filename: string; reason: string }[];
  suggested_jobs: { id: string; title: string }[];
  suggested_applications: {
    id: string;
    number: string;
    name: string;
    job_title: string | null;
    status: string;
    reason: string;
  }[];
  can_attach: boolean;
}

const scan = (s: string) => SCAN_STATUS[s] ?? { label: s, kind: "" };
const sender = (m: MailSummary) =>
  m.from_name && m.from_address
    ? `${m.from_name} <${m.from_address}>`
    : (m.from_address ?? m.from_name ?? "–");

/** Vorschlag der Dokumentart nach dem Dateinamen; die Person kann ihn ändern. */
export function guessCategory(filename: string): string {
  const n = filename.toLowerCase();
  if (/lebenslauf|curriculum|\bcv\b|vita/.test(n)) return "lebenslauf";
  if (/anschreiben|bewerbungsschreiben|motivation/.test(n)) return "anschreiben";
  if (/zeugnis|abschluss|urkunde/.test(n)) return "zeugnis";
  if (/nachweis|zertifikat|bescheinigung|führungszeugnis/.test(n)) return "nachweis";
  return "sonstiges";
}

export function MailInboxPage() {
  const [params] = useSearchParams();
  const view = params.get("status") === "verworfen" ? "verworfen" : "neu";
  const q = useQuery({
    queryKey: ["mail-intake", view],
    queryFn: () =>
      api.get<{ items: MailSummary[]; open_count: number; discarded_count: number }>(
        `/mail-intake?status=${view}`,
      ),
    refetchInterval: 60_000,
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>E-Mail-Eingang</h1>
          <p className="muted">
            Nachrichten aus dem Bewerbungspostfach. Übernehmen Sie Bewerbungen per Klick, ordnen Sie
            nachgereichte Unterlagen zu oder verwerfen Sie Nachrichten, die keine Bewerbung sind.
          </p>
        </div>
      </div>
      <nav className="tabs" aria-label="Ansicht">
        <Link
          to="/e-mail-eingang"
          className={view === "neu" ? "active" : undefined}
          aria-current={view === "neu" ? "page" : undefined}
        >
          Offen{q.data ? ` (${q.data.open_count})` : ""}
        </Link>
        <Link
          to="/e-mail-eingang?status=verworfen"
          className={view === "verworfen" ? "active" : undefined}
          aria-current={view === "verworfen" ? "page" : undefined}
        >
          Verworfen{q.data ? ` (${q.data.discarded_count})` : ""}
        </Link>
      </nav>
      {q.isLoading && <Loading />}
      <ErrorAlert error={q.error} />
      {q.data && q.data.items.length === 0 && (
        <p className="card muted">
          {view === "neu" ? "Keine offenen Nachrichten." : "Keine verworfenen Nachrichten."}
        </p>
      )}
      {q.data && q.data.items.length > 0 && (
        <div className="card table-wrap">
          <table>
            <thead>
              <tr>
                <th>Eingegangen</th>
                <th>Absender</th>
                <th>Betreff</th>
                <th>Anhänge</th>
                {view === "verworfen" && <th>Grund</th>}
              </tr>
            </thead>
            <tbody>
              {q.data.items.map((m) => (
                <tr key={m.id}>
                  <td>{formatDateTime(m.received_at)}</td>
                  <td>{sender(m)}</td>
                  <td>
                    <Link to={`/e-mail-eingang/${m.id}`}>{m.subject || "(ohne Betreff)"}</Link>
                  </td>
                  <td>
                    {m.attachment_count}
                    {m.blocked_count > 0 && (
                      <>
                        {" "}
                        <span className="badge err">{m.blocked_count} gesperrt</span>
                      </>
                    )}
                    {m.rejected_count > 0 && (
                      <>
                        {" "}
                        <span className="badge warn">{m.rejected_count} nicht übernommen</span>
                      </>
                    )}
                  </td>
                  {view === "verworfen" && (
                    <td>
                      {m.discard_label}
                      {m.purge_after && (
                        <span className="muted"> · wird am {formatDateTime(m.purge_after)} gelöscht</span>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function MailDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { can } = useAuth();
  const q = useQuery({
    queryKey: ["mail-intake", "detail", id],
    queryFn: () => api.get<MailDetail>(`/mail-intake/${id}`),
  });
  const confirm = useConfirm();
  const [reason, setReason] = useState("keine_bewerbung");
  const discard = useAction(
    (r: string) => api.post(`/mail-intake/${id}/discard`, { reason: r }),
    [["mail-intake"]],
  );
  const restore = useAction(() => api.post(`/mail-intake/${id}/restore`, {}), [["mail-intake"]]);
  if (q.isLoading) return <Loading />;
  if (!q.data)
    return (
      <>
        <ErrorAlert error={q.error} />
        <Link to="/e-mail-eingang">Zurück zum E-Mail-Eingang</Link>
      </>
    );
  const m = q.data;
  const open = m.status === "neu";
  return (
    <>
      {confirm.element}
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/e-mail-eingang">E-Mail-Eingang</Link>
          </p>
          <h1>{m.subject || "(ohne Betreff)"}</h1>
          <p className="muted">
            Von {sender(m)} · eingegangen am {formatDateTime(m.received_at)}
          </p>
        </div>
        {open && can("application.create_manual") && (
          <Link className="btn primary" to={`/bewerbungen/erfassen?mail=${m.id}`}>
            Als neue Bewerbung übernehmen
          </Link>
        )}
      </div>
      {!open && (
        <Alert kind="warn">
          Verworfen ({m.discard_label})
          {m.purge_after && <> – wird am {formatDateTime(m.purge_after)} endgültig gelöscht.</>}{" "}
          <button
            type="button"
            className="btn small"
            disabled={restore.isPending}
            onClick={() => restore.mutateAsync(undefined).then(() => q.refetch())}
          >
            Zurückholen
          </button>
        </Alert>
      )}
      <ErrorAlert error={discard.error ?? restore.error} />
      <section className="card" aria-labelledby="mail-text">
        <h2 id="mail-text">Nachricht</h2>
        {m.body_text ? <div className="mail-body">{m.body_text}</div> : <p className="muted">Kein Text.</p>}
        {m.body_truncated && <p className="muted">Der Text wurde nach 50.000 Zeichen gekürzt.</p>}
      </section>
      <section className="card" aria-labelledby="mail-files">
        <h2 id="mail-files">Anhänge</h2>
        {m.attachments.length === 0 ? (
          <p className="muted">Keine übernehmbaren Anhänge.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Datei</th>
                  <th>Größe</th>
                  <th>Prüfung</th>
                </tr>
              </thead>
              <tbody>
                {m.attachments.map((a) => (
                  <tr key={a.id}>
                    <td>
                      {a.scan_status === "clean" ? (
                        <a href={`/api/internal/v1/mail-intake/${m.id}/attachments/${a.id}/download`}>
                          {a.filename}
                        </a>
                      ) : (
                        a.filename
                      )}
                    </td>
                    <td>{formatBytes(a.size_bytes)}</td>
                    <td>
                      <span className={`badge ${scan(a.scan_status).kind}`}>{scan(a.scan_status).label}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {m.attachments.some((a) => a.scan_status === "pending") && (
          <p className="muted">
            Anhänge in Prüfung sind erst nach der Virenprüfung abrufbar.{" "}
            <button type="button" className="btn small" onClick={() => q.refetch()}>
              Aktualisieren
            </button>
          </p>
        )}
        {m.rejected_attachments.length > 0 && (
          <>
            <h3>Nicht übernommen</h3>
            <ul>
              {m.rejected_attachments.map((r, i) => (
                <li key={i}>
                  {r.filename}: {r.reason}
                </li>
              ))}
            </ul>
            <p className="muted">
              Diese Dateien liegen nur im Postfach (Ordner für abgerufene Nachrichten). Bitte bei Bedarf als
              PDF anfordern.
            </p>
          </>
        )}
      </section>
      {open && m.can_attach && <AttachCard m={m} onDone={(appId) => navigate(`/bewerbungen/${appId}`)} />}
      {open && (
        <section className="card" aria-labelledby="mail-discard">
          <h2 id="mail-discard">Verwerfen</h2>
          <p className="muted">
            Verworfene Nachrichten lassen sich 30 Tage lang zurückholen und werden danach mit allen Anhängen
            gelöscht.
          </p>
          <form
            className="row"
            onSubmit={async (e) => {
              e.preventDefault();
              if (!(await confirm.confirm("Diese Nachricht verwerfen?"))) return;
              await discard.mutateAsync(reason).then(
                () => navigate("/e-mail-eingang"),
                () => undefined,
              );
            }}
          >
            <SelectField
              label="Grund"
              value={reason}
              onChange={setReason}
              options={[
                { value: "keine_bewerbung", label: "Keine Bewerbung" },
                { value: "spam", label: "Spam oder Werbung" },
                { value: "doppelt", label: "Doppelt eingegangen" },
              ]}
            />
            <button className="btn danger" type="submit" disabled={discard.isPending}>
              Nachricht verwerfen
            </button>
          </form>
        </section>
      )}
    </>
  );
}

function AttachCard({ m, onDone }: { m: MailDetail; onDone: (applicationId: string) => void }) {
  const [target, setTarget] = useState(m.suggested_applications[0]?.id ?? "");
  const [number, setNumber] = useState("");
  const [found, setFound] = useState<ApplicationSummary[] | null>(null);
  const usable = m.attachments.filter((a) => a.scan_status !== "infected" && a.scan_status !== "error");
  const [selected, setSelected] = useState<Record<string, string>>(() =>
    Object.fromEntries(usable.map((a) => [a.id, guessCategory(a.filename)])),
  );
  const search = useAction(
    (n: string) =>
      api.get<ApplicationSummary[]>(`/applications?q=${encodeURIComponent(n)}&include_closed=false`),
    [],
  );
  const attach = useAction(
    (body: object) => api.post<{ application_id: string }>(`/mail-intake/${m.id}/attach`, body),
    [["mail-intake"], ["applications"]],
  );
  const options = [
    ...m.suggested_applications.map((s) => ({
      value: s.id,
      label: `${s.number} – ${s.name}${s.job_title ? `, ${s.job_title}` : ""} (${s.reason})`,
    })),
    ...(found ?? [])
      .filter((a) => !m.suggested_applications.some((s) => s.id === a.id))
      .map((a) => ({
        value: a.id,
        label: `${a.number} – ${a.applicant_name ?? ""}${a.job_title ? `, ${a.job_title}` : ""} (${
          STATUS_LABELS[a.status] ?? a.status_label
        })`,
      })),
  ];
  async function submit(e: FormEvent) {
    e.preventDefault();
    const documents = Object.entries(selected).map(([id, category]) => ({ id, category }));
    const r = await attach.mutateAsync({ application_id: target, documents }).catch(() => null);
    if (r) onDone(r.application_id);
  }
  return (
    <section className="card" aria-labelledby="mail-attach">
      <h2 id="mail-attach">Einer bestehenden Bewerbung zuordnen</h2>
      <p className="muted">
        Für nachgereichte Unterlagen: Die ausgewählten Anhänge werden der Bewerbung hinzugefügt, die Nachricht
        verlässt den Eingang.
      </p>
      <form
        className="row"
        onSubmit={async (e) => {
          e.preventDefault();
          const r = await search.mutateAsync(number.trim()).catch(() => null);
          setFound(r);
          const first = r?.[0];
          if (first && !target) setTarget(first.id);
        }}
      >
        <Field
          label="Bewerbung suchen"
          value={number}
          onChange={(e) => setNumber(e.target.value)}
          hint="Bewerbungsnummer oder Name"
        />
        <button className="btn" type="submit" disabled={!number.trim() || search.isPending}>
          Suchen
        </button>
      </form>
      {found && found.length === 0 && <p className="muted">Keine offene Bewerbung gefunden.</p>}
      <form onSubmit={submit}>
        <ErrorAlert error={attach.error ?? search.error} />
        {options.length > 0 ? (
          <SelectField
            label="Bewerbung"
            value={target}
            onChange={setTarget}
            options={[{ value: "", label: "Bitte wählen" }, ...options]}
          />
        ) : (
          <p className="muted">Keine passende Bewerbung vorgeschlagen. Suchen Sie nach Nummer oder Name.</p>
        )}
        <AttachmentPicker attachments={usable} selected={selected} setSelected={setSelected} />
        <button className="btn primary" type="submit" disabled={!target || attach.isPending}>
          Zuordnen
        </button>
      </form>
    </section>
  );
}

/** Auswahl der zu übernehmenden Anhänge mit Dokumentart (auch für die Übernahme als neue Bewerbung). */
export function AttachmentPicker({
  attachments,
  selected,
  setSelected,
}: {
  attachments: MailAttachment[];
  selected: Record<string, string>;
  setSelected: (s: Record<string, string>) => void;
}) {
  if (attachments.length === 0) return <p className="muted">Keine Anhänge zum Übernehmen.</p>;
  return (
    <fieldset>
      <legend>Anhänge übernehmen</legend>
      {attachments.map((a) => {
        const checked = a.id in selected;
        return (
          <div key={a.id} className="row">
            <label className="check">
              <input
                type="checkbox"
                checked={checked}
                onChange={(e) => {
                  const next = { ...selected };
                  if (e.target.checked) next[a.id] = guessCategory(a.filename);
                  else delete next[a.id];
                  setSelected(next);
                }}
              />
              <span>
                {a.filename} ({formatBytes(a.size_bytes)}, {scan(a.scan_status).label})
              </span>
            </label>
            {checked && (
              <SelectField
                label={`Art der Unterlage: ${a.filename}`}
                value={selected[a.id] ?? "sonstiges"}
                onChange={(v) => setSelected({ ...selected, [a.id]: v })}
                options={Object.entries(CATEGORIES).map(([value, label]) => ({ value, label }))}
              />
            )}
          </div>
        );
      })}
      <p className="hint">Nicht ausgewählte Anhänge werden mit der Übernahme gelöscht.</p>
    </fieldset>
  );
}

/** Hinweis auf der Startseite, solange Nachrichten im E-Mail-Eingang auf Bearbeitung warten. */
export function MailInboxNotice() {
  const q = useQuery({
    queryKey: ["mail-intake", "count"],
    queryFn: () => api.get<{ open_count: number }>("/mail-intake/count"),
    refetchInterval: 60_000,
  });
  const n = q.data?.open_count ?? 0;
  if (n === 0) return null;
  return (
    <Alert kind="info">
      <Link to="/e-mail-eingang">
        {n === 1 ? "1 Nachricht wartet" : `${n} Nachrichten warten`} im E-Mail-Eingang auf Bearbeitung.
      </Link>
    </Alert>
  );
}
