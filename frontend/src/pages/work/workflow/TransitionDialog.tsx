import { useState } from "react";
import { api } from "../../../api/client";
import type { MessagePreview, TransitionOption } from "../../../api/types";
import { STATUS_LABELS } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, SelectField, TextArea, fieldError } from "../../../components/ui";
import {
  AppointmentFields,
  FollowUpFields,
  MessageEditor,
  appointmentPayload,
  emptyAppointment,
  emptyFollowUp,
  followUpPayload,
} from "./fields";

const T26_CHANNELS = [
  { value: "", label: "Bitte wählen" },
  { value: "post", label: "Post" },
  { value: "telefon", label: "Telefon" },
  { value: "persoenlich", label: "Persönlich" },
];

const CONFIRM: Record<string, string> = {
  T14: "Die Absage wird an die Bewerberin bzw. den Bewerber gesendet. Der Status „Abgelehnt“ wird erst nach Übergabe an den Mailserver gesetzt.",
  T12: "Die Einladung wird gesendet. Der Status „Eingeladen“ wird erst nach Übergabe an den Mailserver gesetzt.",
  T23: "Die Bewerbung wird als zurückgezogen abgeschlossen. Offene Aufgaben, Wiedervorlagen und Zuweisungen werden beendet.",
  T25: "Die Bewerbung wird abgeschlossen. Offene Aufgaben, Wiedervorlagen und Zuweisungen werden beendet.",
  T26: "Die Bewerbung wird ohne E-Mail als abgelehnt abgeschlossen.",
  T20: "Die Einladung zu einem weiteren Gespräch wird gesendet. Der Status „Eingeladen“ wird erst nach Übergabe an den Mailserver gesetzt.",
  T21: "Die Zusage wird gesendet. Der Status „Zusage erteilt“ wird erst nach Übergabe an den Mailserver gesetzt.",
  T18: "Der Termin wird abgesagt und die Bewerbung geht zurück in die Prüfung. Interne Teilnehmende werden informiert.",
  T22: "Die Einstellung wird erfasst. Danach kann das Verfahren abgeschlossen werden.",
};

const RESULTS = [
  { value: "", label: "Bitte wählen" },
  { value: "positiv", label: "Positiv" },
  { value: "offen", label: "Offen" },
  { value: "negativ", label: "Negativ" },
];

type Msg = (MessagePreview & { edited: boolean }) | null;

/** Formular für einen Statusübergang; die Pflichtangaben kommen vom Server (`needs`). */
export function TransitionDialog({
  applicationId,
  version,
  transition,
  defaultStartDate,
  onClose,
  onDone,
}: {
  applicationId: string;
  version: number;
  transition: TransitionOption;
  defaultStartDate?: string | null;
  onClose: () => void;
  onDone: () => void;
}) {
  const needs = new Set(transition.needs);
  const [reason, setReason] = useState("");
  const [target, setTarget] = useState(transition.targets.length === 1 ? (transition.targets[0] ?? "") : "");
  const [requested, setRequested] = useState("");
  const [deadline, setDeadline] = useState("");
  const [occurredOn, setOccurredOn] = useState("");
  const [channel, setChannel] = useState("");
  const [informed, setInformed] = useState("");
  const [followUp, setFollowUp] = useState(emptyFollowUp());
  const [appointment, setAppointment] = useState(emptyAppointment());
  const [message, setMessage] = useState<Msg>(null);
  const [result, setResult] = useState("");
  const [notes, setNotes] = useState("");
  const [notify, setNotify] = useState(true);
  const [startDate, setStartDate] = useState(defaultStartDate ?? "");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const body = (withMessage: boolean) => ({
    expected_version: version,
    reason: reason.trim() || null,
    target: needs.has("target") ? target || null : null,
    requested_documents: needs.has("requested_documents") ? requested : null,
    response_deadline: needs.has("response_deadline") ? deadline || null : null,
    follow_up: needs.has("follow_up") ? followUpPayload(followUp) : null,
    appointment: needs.has("appointment") ? appointmentPayload(appointment) : null,
    channel: needs.has("channel") ? channel || null : null,
    occurred_on: needs.has("occurred_on") ? occurredOn || null : null,
    informed: needs.has("informed") ? informed : null,
    message:
      withMessage && message && (!needs.has("notify") || notify)
        ? { subject: message.subject, body: message.body }
        : null,
    result: needs.has("result") ? result || null : null,
    notes: needs.has("notes") ? notes : null,
    notify: needs.has("notify") ? notify : true,
    start_date: needs.has("start_date") ? startDate || null : null,
  });

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/applications/${applicationId}/transitions/${transition.key}`, body(true));
      onDone();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  const needsMessage = needs.has("message") && (!needs.has("notify") || notify);
  const reasonOptional = transition.key === "T26";
  return (
    <Dialog
      open
      title={transition.label}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" onClick={submit} disabled={busy || (needsMessage && !message)}>
            {needsMessage ? "Senden" : "Ausführen"}
          </button>
        </>
      }
    >
      {CONFIRM[transition.key] && <Alert kind="warn">{CONFIRM[transition.key]}</Alert>}
      <ErrorAlert error={error} />
      {needs.has("target") && (
        <SelectField
          label="Zurück an"
          required
          value={target}
          onChange={setTarget}
          options={[
            { value: "", label: "Bitte wählen" },
            ...transition.targets.map((t) => ({ value: t, label: STATUS_LABELS[t] ?? t })),
          ]}
          error={fieldError(error, "target")}
        />
      )}
      {needs.has("requested_documents") && (
        <>
          <TextArea
            label="Angeforderte Unterlagen"
            required
            maxLength={2000}
            value={requested}
            onChange={setRequested}
            error={fieldError(error, "requested_documents")}
          />
          <Field
            label="Rückmeldefrist"
            type="date"
            required
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
            error={fieldError(error, "response_deadline")}
          />
        </>
      )}
      {needs.has("occurred_on") && (
        <Field
          label={transition.key === "T23" ? "Rückzug erklärt am" : "Absage mitgeteilt am"}
          type="date"
          required
          value={occurredOn}
          onChange={(e) => setOccurredOn(e.target.value)}
          error={fieldError(error, "occurred_on")}
        />
      )}
      {needs.has("channel") &&
        (transition.key === "T26" ? (
          <SelectField
            label="Weg der Mitteilung"
            required
            value={channel}
            onChange={setChannel}
            options={T26_CHANNELS}
            error={fieldError(error, "channel")}
          />
        ) : (
          <Field
            label="Weg (z. B. Telefon, E-Mail, Brief)"
            required
            maxLength={100}
            value={channel}
            onChange={(e) => setChannel(e.target.value)}
            error={fieldError(error, "channel")}
          />
        ))}
      {(needs.has("reason") || reasonOptional) && (
        <TextArea
          label={reasonOptional ? "Bemerkung (intern, optional)" : "Begründung (intern)"}
          required={!reasonOptional}
          maxLength={2000}
          value={reason}
          onChange={setReason}
          error={fieldError(error, "reason")}
        />
      )}
      {needs.has("informed") && (
        <Field
          label="Wie wurde die Bewerberin bzw. der Bewerber informiert?"
          required
          maxLength={500}
          value={informed}
          onChange={(e) => setInformed(e.target.value)}
          error={fieldError(error, "informed")}
        />
      )}
      {needs.has("interview") && (
        <p className="muted">Dokumentiert wird der zuletzt versendete, bereits begonnene Gesprächstermin.</p>
      )}
      {needs.has("result") && (
        <SelectField
          label="Ergebnis des Gesprächs"
          required
          value={result}
          onChange={setResult}
          options={RESULTS}
          error={fieldError(error, "result")}
        />
      )}
      {needs.has("notes") && (
        <TextArea
          label="Gesprächsnotiz (intern)"
          rows={6}
          maxLength={20000}
          value={notes}
          onChange={setNotes}
          hint="Nur für Personen mit Gesprächsrecht sichtbar. Keine Bewertung durch das System."
          error={fieldError(error, "notes")}
        />
      )}
      {needs.has("start_date") && (
        <Field
          label="Eintrittsdatum"
          type="date"
          required={transition.key === "T22"}
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          hint={
            transition.key === "T21"
              ? "Optional – ohne Datum steht in der Zusage „wird noch mit Ihnen abgestimmt“."
              : undefined
          }
          error={fieldError(error, "start_date")}
        />
      )}
      {needs.has("notify") && (
        <label className="check">
          <input
            type="checkbox"
            checked={notify}
            onChange={(e) => {
              setNotify(e.target.checked);
              setMessage(null);
            }}
          />
          <span>Bewerberin bzw. Bewerber per E-Mail informieren (mit Absage der Kalenderdatei)</span>
        </label>
      )}
      {needs.has("follow_up") && (
        <FollowUpFields applicationId={applicationId} value={followUp} onChange={setFollowUp} error={error} />
      )}
      {needs.has("appointment") && (
        <AppointmentFields
          applicationId={applicationId}
          value={appointment}
          onChange={setAppointment}
          error={error}
        />
      )}
      {needsMessage && (
        <MessageEditor
          value={message}
          onChange={setMessage}
          load={() =>
            api.post<MessagePreview>(
              `/applications/${applicationId}/transitions/${transition.key}/preview`,
              body(false),
            )
          }
        />
      )}
    </Dialog>
  );
}
