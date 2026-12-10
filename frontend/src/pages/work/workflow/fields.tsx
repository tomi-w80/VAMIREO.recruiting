import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../../../api/client";
import type { MessagePreview, PersonOption } from "../../../api/types";
import { Alert, ErrorAlert, Field, SelectField, TextArea, fieldError } from "../../../components/ui";
import { PersonChip } from "./PersonChip";

export interface FollowUpValue {
  due_date: string;
  reason: string;
  responsible_user_id: string;
}
export interface AppointmentValue {
  starts_at: string;
  duration_minutes: string;
  location: string;
  contact_name: string;
  video_url: string;
  participant_user_ids: string[];
}
export const emptyFollowUp = (): FollowUpValue => ({ due_date: "", reason: "", responsible_user_id: "" });
export const emptyAppointment = (): AppointmentValue => ({
  starts_at: "",
  duration_minutes: "60",
  location: "",
  contact_name: "",
  video_url: "",
  participant_user_ids: [],
});

/** Datum aus der API (UTC) als Wert für ein datetime-local-Feld in Ortszeit Deutschland. */
export const toLocalInput = (iso: string) => {
  const parts = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Europe/Berlin",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
  return parts.replace(" ", "T");
};

export const followUpPayload = (f: FollowUpValue) => ({
  due_date: f.due_date || null,
  reason: f.reason,
  responsible_user_id: f.responsible_user_id || null,
});
export const appointmentPayload = (a: AppointmentValue) => ({
  starts_at: a.starts_at || null,
  duration_minutes: a.duration_minutes ? Number(a.duration_minutes) : null,
  location: a.location,
  contact_name: a.contact_name || null,
  video_url: a.video_url.trim() || null,
  participant_user_ids: a.participant_user_ids,
});

/** Wiedervorlage: Datum, Grund und verantwortliche Person sind Pflicht (WF-05). */
export function FollowUpFields({
  applicationId,
  value,
  onChange,
  error,
}: {
  applicationId: string;
  value: FollowUpValue;
  onChange: (v: FollowUpValue) => void;
  error: unknown;
}) {
  const people = useQuery({
    queryKey: ["responsible-people", applicationId],
    queryFn: () => api.get<PersonOption[]>(`/lookups/responsible-people?application_id=${applicationId}`),
    staleTime: 60_000,
  });
  return (
    <fieldset className="subform">
      <legend>Wiedervorlage</legend>
      <Field
        label="Wiedervorlage am"
        type="date"
        required
        value={value.due_date}
        onChange={(e) => onChange({ ...value, due_date: e.target.value })}
        error={fieldError(error, "follow_up.due_date")}
      />
      <TextArea
        label="Grund"
        required
        rows={2}
        maxLength={1000}
        value={value.reason}
        onChange={(v) => onChange({ ...value, reason: v })}
        error={fieldError(error, "follow_up.reason")}
      />
      <SelectField
        label="Verantwortlich"
        required
        value={value.responsible_user_id}
        onChange={(v) => onChange({ ...value, responsible_user_id: v })}
        options={[
          { value: "", label: "Bitte wählen" },
          ...(people.data ?? []).map((p) => ({ value: p.id, label: p.label })),
        ]}
        error={fieldError(error, "follow_up.responsible_user_id")}
      />
    </fieldset>
  );
}

export function AppointmentFields({
  applicationId,
  value,
  onChange,
  error,
}: {
  applicationId: string;
  value: AppointmentValue;
  onChange: (v: AppointmentValue) => void;
  error: unknown;
}) {
  const people = useQuery({
    queryKey: ["responsible-people", applicationId],
    queryFn: () => api.get<PersonOption[]>(`/lookups/responsible-people?application_id=${applicationId}`),
    staleTime: 60_000,
  });
  const chosen = new Set(value.participant_user_ids);
  const toggle = (id: string) => {
    const next = new Set(chosen);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange({ ...value, participant_user_ids: [...next] });
  };
  return (
    <fieldset className="subform">
      <legend>Gesprächstermin</legend>
      <Field
        label="Beginn"
        type="datetime-local"
        required
        value={value.starts_at}
        onChange={(e) => onChange({ ...value, starts_at: e.target.value })}
        hint="Ortszeit Deutschland"
        error={fieldError(error, "appointment.starts_at")}
      />
      <Field
        label="Dauer in Minuten"
        type="number"
        min={5}
        max={480}
        value={value.duration_minutes}
        onChange={(e) => onChange({ ...value, duration_minutes: e.target.value })}
        error={fieldError(error, "appointment.duration_minutes")}
      />
      <Field
        label="Ort"
        required
        maxLength={300}
        value={value.location}
        onChange={(e) => onChange({ ...value, location: e.target.value })}
        error={fieldError(error, "appointment.location")}
      />
      <Field
        label="Ansprechperson"
        maxLength={200}
        value={value.contact_name}
        onChange={(e) => onChange({ ...value, contact_name: e.target.value })}
      />
      <Field
        label="Link zur Videokonferenz (optional)"
        type="url"
        maxLength={500}
        placeholder="https://"
        value={value.video_url}
        onChange={(e) => onChange({ ...value, video_url: e.target.value })}
        hint="Nur https-Adressen. Der Link steht in der E-Mail und in der Kalenderdatei."
        error={fieldError(error, "appointment.video_url")}
      />
      <fieldset className="subform pick-list">
        <legend>Interne Teilnehmende (optional)</legend>
        <p className="muted">
          Teilnehmende erhalten einen Hinweis und eine Kalenderdatei per E-Mail – ohne Namen der Bewerberin
          bzw. des Bewerbers.
        </p>
        {(people.data ?? []).length === 0 && <p className="muted">Keine Personen verfügbar.</p>}
        {(people.data ?? []).map((p) => (
          <label key={p.id} className="check">
            <input type="checkbox" checked={chosen.has(p.id)} onChange={() => toggle(p.id)} />
            <PersonChip person={p} size={24} />
          </label>
        ))}
        {fieldError(error, "appointment.participant_user_ids") && (
          <p className="error">{fieldError(error, "appointment.participant_user_ids")}</p>
        )}
      </fieldset>
    </fieldset>
  );
}

/**
 * Nachrichtenvorschau vor dem Versand (KOM-02): Text ist bearbeitbar; Hinweise, falls interne
 * Bemerkungen im Text stehen. Versand erst nach geladener Vorschau.
 */
export function MessageEditor({
  load,
  value,
  onChange,
}: {
  load: () => Promise<MessagePreview>;
  value: (MessagePreview & { edited: boolean }) | null;
  onChange: (v: (MessagePreview & { edited: boolean }) | null) => void;
}) {
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      onChange({ ...(await load()), edited: false });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <fieldset className="subform">
      <legend>Nachricht an die Bewerberin bzw. den Bewerber</legend>
      {error instanceof ApiError && Object.keys(error.fieldErrors).length > 0 ? (
        <Alert kind="error">Bitte füllen Sie zuerst die Pflichtangaben aus.</Alert>
      ) : (
        <ErrorAlert error={error} />
      )}
      {!value ? (
        <>
          <p className="muted">Vor dem Versand wird die Nachricht aus der Vorlage erzeugt und angezeigt.</p>
          <button type="button" className="btn" onClick={run} disabled={busy}>
            Vorschau erzeugen
          </button>
        </>
      ) : (
        <>
          <p className="muted">An: {value.to_address ?? "–"}</p>
          {value.warnings.map((w, i) => (
            <Alert key={i} kind="warn">
              {w}
            </Alert>
          ))}
          <Field
            label="Betreff"
            required
            maxLength={300}
            value={value.subject}
            onChange={(e) => onChange({ ...value, subject: e.target.value, edited: true })}
          />
          <TextArea
            label="Text"
            required
            rows={10}
            maxLength={20000}
            value={value.body}
            onChange={(v) => onChange({ ...value, body: v, edited: true })}
          />
          <button type="button" className="btn small" onClick={run} disabled={busy}>
            Vorschau neu erzeugen
          </button>
        </>
      )}
    </fieldset>
  );
}
