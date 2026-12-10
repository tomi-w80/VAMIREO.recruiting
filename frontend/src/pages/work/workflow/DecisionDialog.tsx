import { useState } from "react";
import { api } from "../../../api/client";
import type { MessagePreview, WorkAssignment } from "../../../api/types";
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

type Kind = "einladung" | "ablehnung" | "vertagung";
const KINDS: { value: Kind; label: string; hint: string }[] = [
  { value: "einladung", label: "Einladung", hint: "Zu einem Gespräch einladen" },
  { value: "ablehnung", label: "Ablehnung", hint: "Nicht weiter berücksichtigen" },
  { value: "vertagung", label: "Vertagen", hint: "Später erneut ansehen (Wiedervorlage)" },
];

/**
 * Entscheidung des Fachbereichs (WF-04). Die drei Möglichkeiten sind gleichrangig dargestellt; es gibt
 * keine Vorauswahl und keine automatische Empfehlung (Pflichtenheft §4, keine automatisierte Bewertung).
 */
export function DecisionDialog({
  applicationId,
  version,
  mine,
  canSendDirect,
  onClose,
  onDone,
}: {
  applicationId: string;
  version: number;
  mine: WorkAssignment[];
  canSendDirect: boolean;
  onClose: () => void;
  onDone: () => void;
}) {
  const [type, setType] = useState<Kind | "">("");
  const [assignmentId, setAssignmentId] = useState(mine.length === 1 ? (mine[0]?.id ?? "") : "");
  const [reason, setReason] = useState("");
  const [remark, setRemark] = useState("");
  const [slots, setSlots] = useState("");
  const [location, setLocation] = useState("");
  const [participants, setParticipants] = useState("");
  const [followUp, setFollowUp] = useState(emptyFollowUp());
  const [direct, setDirect] = useState(false);
  const [appointment, setAppointment] = useState(emptyAppointment());
  const [message, setMessage] = useState<(MessagePreview & { edited: boolean }) | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const sendDirect = direct && type !== "vertagung";

  const body = (withMessage: boolean) => ({
    expected_version: version,
    assignment_id: assignmentId || null,
    type,
    reason_internal: reason.trim() || null,
    remark: remark.trim() || null,
    proposed_slots: type === "einladung" ? slots.trim() || null : null,
    location: type === "einladung" ? location.trim() || null : null,
    participants: type === "einladung" ? participants.trim() || null : null,
    follow_up: type === "vertagung" ? followUpPayload(followUp) : null,
    send_direct: sendDirect,
    appointment: sendDirect && type === "einladung" ? appointmentPayload(appointment) : null,
    message: sendDirect && withMessage && message ? { subject: message.subject, body: message.body } : null,
  });
  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/applications/${applicationId}/decisions`, body(true));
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
      title="Entscheidung abgeben"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className="btn primary"
            onClick={submit}
            disabled={busy || !type || (sendDirect && !message)}
          >
            {sendDirect ? "Entscheiden und senden" : "Entscheidung speichern"}
          </button>
        </>
      }
    >
      <ErrorAlert error={error} />
      {mine.length > 1 && (
        <SelectField
          label="Für welche Zuweisung entscheiden Sie?"
          required
          value={assignmentId}
          onChange={setAssignmentId}
          options={[
            { value: "", label: "Bitte wählen" },
            ...mine.map((a) => ({ value: a.id, label: a.org_unit_name ?? a.person?.label ?? "Zuweisung" })),
          ]}
          error={fieldError(error, "assignment_id")}
        />
      )}
      <fieldset className="decision-choice">
        <legend>Ihre Entscheidung</legend>
        {KINDS.map((k) => (
          <label key={k.value} className={type === k.value ? "choice-card selected" : "choice-card"}>
            <input
              type="radio"
              name="decision-type"
              value={k.value}
              checked={type === k.value}
              onChange={() => {
                setType(k.value);
                setMessage(null);
              }}
            />
            <strong>{k.label}</strong>
            <span className="muted">{k.hint}</span>
          </label>
        ))}
      </fieldset>
      {fieldError(error, "type") && <p className="error">{fieldError(error, "type")}</p>}
      {type && (
        <>
          <TextArea
            label="Begründung (intern, wird nicht an Bewerbende gesendet)"
            maxLength={2000}
            value={reason}
            onChange={setReason}
            error={fieldError(error, "reason_internal")}
          />
          <TextArea label="Bemerkung (intern)" maxLength={2000} value={remark} onChange={setRemark} />
        </>
      )}
      {type === "einladung" && !sendDirect && (
        <fieldset className="subform">
          <legend>Vorschlag für das Gespräch</legend>
          <TextArea label="Terminvorschläge" maxLength={1000} rows={2} value={slots} onChange={setSlots} />
          <Field label="Ort" maxLength={300} value={location} onChange={(e) => setLocation(e.target.value)} />
          <Field
            label="Teilnehmende"
            maxLength={1000}
            value={participants}
            onChange={(e) => setParticipants(e.target.value)}
          />
        </fieldset>
      )}
      {type === "vertagung" && (
        <FollowUpFields applicationId={applicationId} value={followUp} onChange={setFollowUp} error={error} />
      )}
      {canSendDirect && (type === "einladung" || type === "ablehnung") && (
        <label className="check">
          <input
            type="checkbox"
            checked={direct}
            onChange={(e) => {
              setDirect(e.target.checked);
              setMessage(null);
            }}
          />
          <span>
            Direkt an die Bewerberin bzw. den Bewerber senden (ohne Freigabe durch die Personalabteilung)
          </span>
        </label>
      )}
      {sendDirect && (
        <>
          <Alert kind="warn">
            Der Status ändert sich erst, wenn die E-Mail an den Mailserver übergeben wurde. Direktversand ist
            nur möglich, wenn keine abweichende Entscheidung eines anderen Fachbereichs vorliegt.
          </Alert>
          {type === "einladung" && (
            <AppointmentFields
              applicationId={applicationId}
              value={appointment}
              onChange={setAppointment}
              error={error}
            />
          )}
          <MessageEditor
            value={message}
            onChange={setMessage}
            load={() =>
              api.post<MessagePreview>(`/applications/${applicationId}/decisions/preview`, body(false))
            }
          />
        </>
      )}
    </Dialog>
  );
}
