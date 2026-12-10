import { useState } from "react";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { ApplicationDetail, Interview, MessagePreview } from "../../../api/types";
import { MAIL_STATUS, formatDateTime } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, SelectField, TextArea, fieldError } from "../../../components/ui";
import { PersonChip } from "./PersonChip";
import {
  AppointmentFields,
  MessageEditor,
  appointmentPayload,
  toLocalInput,
  type AppointmentValue,
} from "./fields";

const mail = (s: string) => MAIL_STATUS[s] ?? { label: s, kind: "" };

const INTERVIEW_STATUS: Record<string, { label: string; kind: string }> = {
  geplant: { label: "Geplant", kind: "warn" },
  durchgefuehrt: { label: "Durchgeführt", kind: "ok" },
  abgesagt: { label: "Abgesagt", kind: "" },
};
export const RESULT_LABELS: Record<string, string> = {
  positiv: "Positiv",
  negativ: "Negativ",
  offen: "Offen",
};
const RESULT_OPTIONS = [
  { value: "positiv", label: "Positiv" },
  { value: "offen", label: "Offen" },
  { value: "negativ", label: "Negativ" },
];

type Msg = (MessagePreview & { edited: boolean }) | null;

/** Gesprächstermine der Bewerbung mit Teilnehmenden, Verschieben und Gesprächsnotiz (VG-01, P4-02). */
export function InterviewsPanel({ a, refresh }: { a: ApplicationDetail; refresh: () => void }) {
  const [moving, setMoving] = useState<Interview | null>(null);
  const [recording, setRecording] = useState<Interview | null>(null);
  if (!a.interviews || a.interviews.length === 0) return null;
  return (
    <section className="card" aria-labelledby="gespraeche">
      <h2 id="gespraeche">Gespräche</h2>
      <ul className="plain">
        {[...a.interviews].reverse().map((iv) => (
          <li key={iv.id} className="message">
            <div className="row">
              <strong>
                {formatDateTime(iv.starts_at)} Uhr · {iv.duration_minutes} Minuten
              </strong>
              <span className={`badge ${INTERVIEW_STATUS[iv.status]?.kind ?? ""}`}>
                {INTERVIEW_STATUS[iv.status]?.label ?? iv.status}
              </span>
              {iv.invitation_pending && <span className="badge warn">Einladung noch nicht versendet</span>}
            </div>
            <dl className="facts">
              <dt>Ort</dt>
              <dd>{iv.location}</dd>
              {iv.video_url && (
                <>
                  <dt>Videokonferenz</dt>
                  <dd>
                    <a href={iv.video_url} target="_blank" rel="noopener noreferrer">
                      {iv.video_url}
                    </a>
                  </dd>
                </>
              )}
              {iv.contact_name && (
                <>
                  <dt>Ansprechperson</dt>
                  <dd>{iv.contact_name}</dd>
                </>
              )}
              <dt>Teilnehmende</dt>
              <dd>
                {iv.participants.length === 0 ? (
                  <span className="muted">keine internen Teilnehmenden eingetragen</span>
                ) : (
                  <span className="row">
                    {iv.participants.map((p) => (
                      <PersonChip key={p.id} person={p} size={24} />
                    ))}
                  </span>
                )}
              </dd>
              {iv.result && (
                <>
                  <dt>Ergebnis</dt>
                  <dd>{RESULT_LABELS[iv.result] ?? iv.result}</dd>
                </>
              )}
              {iv.recorded_by && (
                <>
                  <dt>Dokumentiert</dt>
                  <dd>
                    {formatDateTime(iv.recorded_at)} von {iv.recorded_by.label}
                  </dd>
                </>
              )}
              {iv.cancelled_at && (
                <>
                  <dt>Abgesagt</dt>
                  <dd>
                    {formatDateTime(iv.cancelled_at)}
                    {iv.cancel_reason ? ` – ${iv.cancel_reason}` : ""}
                  </dd>
                </>
              )}
            </dl>
            {iv.notes && <div className="pre-line">{iv.notes}</div>}
            <div className="row">
              {a.can_manage_interviews &&
                iv.status === "geplant" &&
                !iv.invitation_pending &&
                a.status === "eingeladen" && (
                  <button className="btn small" onClick={() => setMoving(iv)}>
                    Termin verschieben
                  </button>
                )}
              {a.can_record_interviews && iv.status === "durchgefuehrt" && (
                <button className="btn small" onClick={() => setRecording(iv)}>
                  Gesprächsnotiz bearbeiten
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {moving && (
        <RescheduleDialog
          applicationId={a.id}
          interview={moving}
          onClose={() => setMoving(null)}
          onDone={() => {
            setMoving(null);
            refresh();
          }}
        />
      )}
      {recording && (
        <RecordDialog
          applicationId={a.id}
          interview={recording}
          onClose={() => setRecording(null)}
          onDone={() => {
            setRecording(null);
            refresh();
          }}
        />
      )}
    </section>
  );
}

function RescheduleDialog({
  applicationId,
  interview,
  onClose,
  onDone,
}: {
  applicationId: string;
  interview: Interview;
  onClose: () => void;
  onDone: () => void;
}) {
  const [value, setValue] = useState<AppointmentValue>({
    starts_at: toLocalInput(interview.starts_at),
    duration_minutes: String(interview.duration_minutes),
    location: interview.location,
    contact_name: interview.contact_name ?? "",
    video_url: interview.video_url ?? "",
    participant_user_ids: interview.participants.map((p) => p.id),
  });
  const [notifyApplicant, setNotifyApplicant] = useState(true);
  const [message, setMessage] = useState<Msg>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const url = `/applications/${applicationId}/interviews/${interview.id}/reschedule`;
  const body = (withMessage: boolean) => ({
    expected_version: interview.version,
    appointment: appointmentPayload(value),
    notify_applicant: notifyApplicant,
    message:
      withMessage && message && notifyApplicant ? { subject: message.subject, body: message.body } : null,
  });
  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(url, body(true));
      onDone();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog
      open
      title="Termin verschieben"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" onClick={submit} disabled={busy || (notifyApplicant && !message)}>
            {notifyApplicant ? "Verschieben und senden" : "Verschieben"}
          </button>
        </>
      }
    >
      <Alert kind="info">
        Bewerberin bzw. Bewerber und interne Teilnehmende erhalten eine aktualisierte Kalenderdatei. Wer nicht
        mehr teilnimmt, erhält eine Absage des Termins.
      </Alert>
      <ErrorAlert error={error} />
      <AppointmentFields
        applicationId={applicationId}
        value={value}
        onChange={(v) => {
          setValue(v);
          setMessage(null);
        }}
        error={error}
      />
      <label className="check">
        <input
          type="checkbox"
          checked={notifyApplicant}
          onChange={(e) => {
            setNotifyApplicant(e.target.checked);
            setMessage(null);
          }}
        />
        <span>Bewerberin bzw. Bewerber per E-Mail informieren</span>
      </label>
      {notifyApplicant && (
        <MessageEditor
          value={message}
          onChange={setMessage}
          load={() => api.post<MessagePreview>(`${url}/preview`, body(false))}
        />
      )}
    </Dialog>
  );
}

function RecordDialog({
  applicationId,
  interview,
  onClose,
  onDone,
}: {
  applicationId: string;
  interview: Interview;
  onClose: () => void;
  onDone: () => void;
}) {
  const [result, setResult] = useState<string>(interview.result ?? "offen");
  const [notes, setNotes] = useState(interview.notes ?? "");
  const save = useAction(
    () =>
      api.put(`/applications/${applicationId}/interviews/${interview.id}/record`, {
        expected_version: interview.version,
        result,
        notes,
      }),
    [],
  );
  return (
    <Dialog
      open
      title="Gesprächsnotiz bearbeiten"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className="btn primary"
            disabled={save.isPending}
            onClick={() => save.mutate(undefined, { onSuccess: onDone })}
          >
            Speichern
          </button>
        </>
      }
    >
      <ErrorAlert error={save.error} />
      <SelectField
        label="Ergebnis des Gesprächs"
        required
        value={result}
        onChange={setResult}
        options={RESULT_OPTIONS}
        error={fieldError(save.error, "result")}
      />
      <TextArea
        label="Gesprächsnotiz (intern)"
        rows={8}
        maxLength={20000}
        value={notes}
        onChange={setNotes}
        error={fieldError(save.error, "notes")}
      />
    </Dialog>
  );
}

/** Kommunikationsverlauf mit Versandstatus, Text, erneutem Senden und Einzelnachricht (P4-03). */
export function MessagesPanel({ a, refresh }: { a: ApplicationDetail; refresh: () => void }) {
  const [composing, setComposing] = useState(false);
  const requeue = useAction(
    (msgId: string) => api.post(`/applications/${a.id}/messages/${msgId}/requeue`),
    [["application", a.id]],
  );
  const resend = useAction(
    (msgId: string) => api.post(`/applications/${a.id}/messages/${msgId}/resend`),
    [["application", a.id]],
  );
  if (!a.messages) return null;
  return (
    <section className="card" aria-labelledby="kommunikation">
      <div className="row space-between">
        <h2 id="kommunikation">E-Mails an die Bewerberin bzw. den Bewerber</h2>
        {a.can_send_messages && Object.keys(a.manual_templates).length > 0 && (
          <button className="btn" onClick={() => setComposing(true)}>
            Nachricht senden
          </button>
        )}
      </div>
      <ErrorAlert error={requeue.error ?? resend.error} />
      {a.messages.length === 0 ? (
        <p className="muted">Keine E-Mails.</p>
      ) : (
        <ul className="plain">
          {a.messages.map((m) => (
            <li key={m.id} className="message">
              <div className="row">
                <strong>{m.subject}</strong>
                <span className={`badge ${mail(m.status).kind}`}>{mail(m.status).label}</span>
                {m.has_calendar && <span className="badge">mit Kalenderdatei</span>}
                {m.is_copy && <span className="badge">erneut gesendet</span>}
              </div>
              <div className="muted">
                an {m.to_address} · erstellt {formatDateTime(m.created_at)}
                {m.created_by ? ` von ${m.created_by}` : ""}
                {m.handed_over_at && ` · übergeben ${formatDateTime(m.handed_over_at)}`}
                {m.status === "ausstehend" &&
                  m.attempts > 0 &&
                  ` · Versuch ${m.attempts} von ${m.max_attempts}, nächster ${formatDateTime(m.next_attempt_at)}`}
              </div>
              {m.last_error && m.status !== "an_smtp_uebergeben" && (
                <Alert kind="warn">Letzter Fehler: {m.last_error}</Alert>
              )}
              {m.body_text && (
                <details>
                  <summary>Text anzeigen</summary>
                  <div className="pre-line">{m.body_text}</div>
                </details>
              )}
              {m.status === "fehlgeschlagen" && a.can_requeue && (
                <button
                  className="btn small"
                  onClick={() => requeue.mutate(m.id)}
                  disabled={requeue.isPending}
                >
                  Erneut versuchen
                </button>
              )}
              {m.status === "an_smtp_uebergeben" && a.can_requeue && (
                <button
                  className="btn small"
                  onClick={() => {
                    if (window.confirm("Diese Nachricht wird als Kopie erneut gesendet. Fortfahren?")) {
                      resend.mutate(m.id);
                    }
                  }}
                  disabled={resend.isPending}
                >
                  Erneut senden
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {composing && (
        <ComposeDialog
          a={a}
          onClose={() => setComposing(false)}
          onDone={() => {
            setComposing(false);
            refresh();
          }}
        />
      )}
    </section>
  );
}

function ComposeDialog({
  a,
  onClose,
  onDone,
}: {
  a: ApplicationDetail;
  onClose: () => void;
  onDone: () => void;
}) {
  const keys = Object.keys(a.manual_templates);
  const [templateKey, setTemplateKey] = useState(keys[0] ?? "");
  const [message, setMessage] = useState<Msg>(null);
  const send = useAction(
    () =>
      api.post(`/applications/${a.id}/messages`, {
        template_key: templateKey,
        expected_version: a.version,
        subject: message?.subject,
        body: message?.body,
      }),
    [],
  );
  return (
    <Dialog
      open
      title="Nachricht senden"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className="btn primary"
            disabled={send.isPending || !message}
            onClick={() => send.mutate(undefined, { onSuccess: onDone })}
          >
            Senden
          </button>
        </>
      }
    >
      <p className="muted">Die Nachricht ändert den Status der Bewerbung nicht.</p>
      <ErrorAlert error={send.error} />
      <SelectField
        label="Vorlage"
        required
        value={templateKey}
        onChange={(v) => {
          setTemplateKey(v);
          setMessage(null);
        }}
        options={keys.map((k) => ({ value: k, label: a.manual_templates[k] ?? k }))}
      />
      <MessageEditor
        value={message}
        onChange={setMessage}
        load={() =>
          api
            .post<Omit<MessagePreview, "warnings">>(`/applications/${a.id}/messages/preview`, {
              template_key: templateKey,
            })
            .then((p) => ({ ...p, warnings: [] }))
        }
      />
    </Dialog>
  );
}
