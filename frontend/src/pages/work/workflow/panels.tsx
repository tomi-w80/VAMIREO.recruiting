import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { api } from "../../../api/client";
import type { ApplicationDetail, PersonOption } from "../../../api/types";
import { CATEGORIES, DECISION_LABELS, formatDate, formatDateTime } from "../../../components/format";
import { RUBRIC_OPTIONS } from "../../../api/rubrics";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  SelectField,
  TextArea,
  fieldError,
  useConfirm,
} from "../../../components/ui";
import { DecisionDialog } from "./DecisionDialog";
import { PersonChip } from "./PersonChip";

type Props = { a: ApplicationDetail; refresh: () => void };

const ASSIGNMENT_STATES: Record<string, { label: string; kind: string }> = {
  offen: { label: "Offen", kind: "warn" },
  entschieden: { label: "Entschieden", kind: "ok" },
  vertagt: { label: "Vertagt", kind: "" },
  entzogen: { label: "Entzogen", kind: "" },
  beendet: { label: "Beendet", kind: "" },
};
const FOLLOW_UP_STATES: Record<string, string> = {
  offen: "Offen",
  faellig: "Fällig",
  erledigt: "Erledigt",
  aufgehoben: "Aufgehoben",
};

/** Hinweis bei laufendem, versandgekoppeltem Übergang (§3): Status wechselt erst nach Übergabe. */
export function PendingBanner({ a, refresh }: Props) {
  const p = a.workflow.pending_transition;
  const [error, setError] = useState<unknown>(null);
  const { confirm, element } = useConfirm();
  if (!p) return null;
  const cancel = async () => {
    if (!(await confirm("Den Versand abbrechen? Die Bewerbung behält ihren bisherigen Status."))) return;
    try {
      await api.post(`/applications/${a.id}/pending/cancel`, { expected_version: a.version });
      refresh();
    } catch (e) {
      setError(e);
    }
  };
  return (
    <Alert kind={p.failed ? "error" : "warn"}>
      {p.failed ? (
        <>
          Der Versand für den Wechsel nach „{p.to_label}“ ist fehlgeschlagen. Der Status bleibt „
          {a.status_label}“. Sie können die E-Mail unten erneut senden oder den Vorgang abbrechen.
        </>
      ) : (
        <>
          Die E-Mail für den Wechsel nach „{p.to_label}“ wird versendet. Der Status ändert sich, sobald sie an
          den Mailserver übergeben wurde.
        </>
      )}
      <ErrorAlert error={error} />
      {a.workflow.can_cancel_pending && (
        <div>
          <button className="btn small" onClick={cancel}>
            Versand abbrechen
          </button>
        </div>
      )}
      {element}
    </Alert>
  );
}

/** Zuweisungen mit Zuständigen (Passbilder, OE-32) und Entscheidungen. */
export function AssignmentsPanel({ a, refresh }: Props) {
  const w = a.workflow;
  const [deciding, setDeciding] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const { confirm, element } = useConfirm();
  const mine = w.assignments.filter((x) => x.is_mine && !x.revoked_at && x.state !== "beendet");
  const canDecide =
    w.can_decide && mine.length > 0 && ["im_fachbereich", "zurueckgestellt"].includes(a.status);
  const revoke = async (id: string) => {
    if (!(await confirm("Zuweisung entziehen? Offene Aufgaben der Empfänger werden beendet."))) return;
    setError(null);
    try {
      await api.del(`/applications/${a.id}/assignments/${id}?expected_version=${a.version}`);
      refresh();
    } catch (e) {
      setError(e);
    }
  };
  if (w.assignments.length === 0 && !canDecide) return null;
  return (
    <section className="card" aria-labelledby="zuweisungen">
      <div className="row space-between">
        <h2 id="zuweisungen">Weiterleitungen und Entscheidungen</h2>
        {canDecide && (
          <button className="btn primary" onClick={() => setDeciding(true)}>
            Entscheidung abgeben
          </button>
        )}
      </div>
      <ErrorAlert error={error} />
      <ul className="plain">
        {w.assignments.map((x) => {
          const st = ASSIGNMENT_STATES[x.state] ?? { label: x.state, kind: "" };
          return (
            <li key={x.id} className="message">
              <div className="row space-between">
                <div>
                  {x.org_unit_name ? <strong>{x.org_unit_name}</strong> : <PersonChip person={x.person} />}
                  {x.is_mine && <span className="badge">Ihre Zuweisung</span>}{" "}
                  <span className={`badge ${st.kind}`}>{st.label}</span>
                </div>
                {w.can_assign && !x.revoked_at && x.state === "offen" && (
                  <button className="btn small" onClick={() => revoke(x.id)}>
                    Entziehen
                  </button>
                )}
              </div>
              {x.org_unit_name && x.members.length > 0 && (
                <div className="avatars" aria-label="Zuständige Personen">
                  {x.members.map((m) => (
                    <PersonChip key={m.id} person={m} size={24} />
                  ))}
                </div>
              )}
              <div className="muted">
                weitergeleitet {formatDateTime(x.assigned_at)}
                {x.assigned_by && ` von ${x.assigned_by}`}
                {x.due_at && ` · Rückmeldung bis ${formatDateTime(x.due_at)}`}
                {x.revoked_at && ` · entzogen ${formatDateTime(x.revoked_at)}`}
              </div>
              {x.note && <p className="pre-line">{x.note}</p>}
              {x.decision && (
                <div className="decision">
                  <strong>{DECISION_LABELS[x.decision.type]}</strong>
                  {x.decision.sent_directly && " (direkt versendet)"} –{" "}
                  <PersonChip person={x.decision.decided_by} size={20} />,{" "}
                  {formatDateTime(x.decision.created_at)}
                  {x.decision.reason_internal && (
                    <p className="pre-line">Begründung: {x.decision.reason_internal}</p>
                  )}
                  {x.decision.remark && <p className="pre-line">Bemerkung: {x.decision.remark}</p>}
                  {x.decision.proposed_slots && <p>Terminvorschläge: {x.decision.proposed_slots}</p>}
                  {x.decision.location && <p>Ort: {x.decision.location}</p>}
                  {x.decision.participants && <p>Teilnehmende: {x.decision.participants}</p>}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {deciding && (
        <DecisionDialog
          applicationId={a.id}
          version={a.version}
          mine={mine}
          canSendDirect={w.can_send_direct}
          onClose={() => setDeciding(false)}
          onDone={() => {
            setDeciding(false);
            refresh();
          }}
        />
      )}
      {element}
    </section>
  );
}

export function FollowUpsPanel({ a }: { a: ApplicationDetail }) {
  const list = a.workflow.follow_ups;
  if (list.length === 0) return null;
  return (
    <section className="card" aria-labelledby="wiedervorlagen">
      <h2 id="wiedervorlagen">Wiedervorlagen</h2>
      <ul className="plain">
        {list.map((f) => (
          <li key={f.id} className="message">
            <div className="row">
              <strong>{formatDate(f.due_date)}</strong>
              <span className={f.status === "faellig" ? "badge warn" : "badge"}>
                {FOLLOW_UP_STATES[f.status] ?? f.status}
              </span>
              <PersonChip person={f.responsible} size={20} />
            </div>
            <p className="pre-line">{f.reason}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function NotesPanel({ a, refresh }: Props) {
  const w = a.workflow;
  const [text, setText] = useState("");
  const [visibility, setVisibility] = useState<"alle_beteiligten" | "personal_hr">("alle_beteiligten");
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  if (w.notes === null) return null;
  const add = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/applications/${a.id}/notes`, { text, visibility });
      setText("");
      refresh();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  const save = async () => {
    if (!editing) return;
    setError(null);
    try {
      await api.patch(`/applications/${a.id}/notes/${editing.id}`, { text: editing.text });
      setEditing(null);
      refresh();
    } catch (e) {
      setError(e);
    }
  };
  return (
    <section className="card" aria-labelledby="notizen">
      <h2 id="notizen">Interne Notizen</h2>
      <p className="muted">Notizen sind intern und werden nie an Bewerbende gesendet.</p>
      <ErrorAlert error={error} />
      {w.notes.length === 0 && <p className="muted">Noch keine Notizen.</p>}
      <ul className="plain">
        {w.notes.map((n) => (
          <li key={n.id} className="message">
            <div className="row">
              <PersonChip person={n.author} size={20} />
              <span className="muted">
                {formatDateTime(n.created_at)}
                {n.edited_at && ` · bearbeitet ${formatDateTime(n.edited_at)}`}
              </span>
              {n.visibility === "personal_hr" && <span className="badge">nur Personalabteilung</span>}
            </div>
            {editing?.id === n.id ? (
              <>
                <TextArea
                  label="Notiz bearbeiten"
                  value={editing.text}
                  maxLength={5000}
                  onChange={(v) => setEditing({ id: n.id, text: v })}
                />
                <div className="row">
                  <button className="btn small primary" onClick={save}>
                    Speichern
                  </button>
                  <button className="btn small" onClick={() => setEditing(null)}>
                    Abbrechen
                  </button>
                </div>
              </>
            ) : (
              <>
                <p className="pre-line">{n.text}</p>
                {n.is_mine && w.can_write_notes && (
                  <button className="btn small" onClick={() => setEditing({ id: n.id, text: n.text })}>
                    Bearbeiten
                  </button>
                )}
              </>
            )}
          </li>
        ))}
      </ul>
      {w.can_write_notes && (
        <div className="subform">
          <TextArea
            label="Neue Notiz"
            value={text}
            maxLength={5000}
            onChange={setText}
            error={fieldError(error, "text")}
          />
          {w.can_write_hr_notes && (
            <SelectField
              label="Sichtbar für"
              value={visibility}
              onChange={(v) => setVisibility(v as typeof visibility)}
              options={[
                { value: "alle_beteiligten", label: "Alle Beteiligten" },
                { value: "personal_hr", label: "Nur Personalabteilung" },
              ]}
            />
          )}
          <button className="btn" onClick={add} disabled={busy || !text.trim()}>
            Notiz speichern
          </button>
        </div>
      )}
    </section>
  );
}

/** Strukturierte Bewertung (freiwillig, nur zur Unterstützung; keine automatische Auswertung). */
export function RatingsPanel({ a, refresh }: Props) {
  const w = a.workflow;
  const own = w.ratings?.find((r) => r.is_mine);
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(w.rating_criteria.map((c) => [c, own ? String(own.criteria[c] ?? "") : ""])),
  );
  const [comment, setComment] = useState(own?.comment ?? "");
  const [error, setError] = useState<unknown>(null);
  const [saved, setSaved] = useState(false);
  if (w.ratings === null || (w.ratings.length === 0 && !w.can_rate)) return null;
  const save = async () => {
    setError(null);
    setSaved(false);
    try {
      await api.put(`/applications/${a.id}/rating`, {
        criteria: Object.fromEntries(
          Object.entries(values)
            .filter(([, v]) => v)
            .map(([k, v]) => [k, Number(v)]),
        ),
        comment: comment.trim() || null,
      });
      setSaved(true);
      refresh();
    } catch (e) {
      setError(e);
    }
  };
  const scale = [
    { value: "", label: "keine Angabe" },
    ...[1, 2, 3, 4, 5].map((n) => ({ value: String(n), label: String(n) })),
  ];
  return (
    <section className="card" aria-labelledby="bewertungen">
      <h2 id="bewertungen">Bewertungen</h2>
      <p className="muted">
        Freiwillige Einschätzung (1 = gering, 5 = hoch). Es gibt keine Gesamtpunktzahl und keine automatische
        Auswertung.
      </p>
      <ErrorAlert error={error} />
      {w.ratings.filter((r) => !r.is_mine).length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Person</th>
                {w.rating_criteria.map((c) => (
                  <th key={c}>{c}</th>
                ))}
                <th>Kommentar</th>
              </tr>
            </thead>
            <tbody>
              {w.ratings
                .filter((r) => !r.is_mine)
                .map((r, i) => (
                  <tr key={i}>
                    <td>
                      <PersonChip person={r.user} size={20} />
                    </td>
                    {w.rating_criteria.map((c) => (
                      <td key={c}>{r.criteria[c] ?? "–"}</td>
                    ))}
                    <td>{r.comment ?? ""}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}
      {w.can_rate && (
        <div className="subform">
          <h3>Ihre Bewertung</h3>
          <div className="grid grid-3">
            {w.rating_criteria.map((c) => (
              <SelectField
                key={c}
                label={c}
                value={values[c] ?? ""}
                onChange={(v) => setValues({ ...values, [c]: v })}
                options={scale}
                error={fieldError(error, `criteria.${c}`)}
              />
            ))}
          </div>
          <TextArea label="Kommentar" maxLength={2000} value={comment} onChange={setComment} />
          <button className="btn" onClick={save}>
            Bewertung speichern
          </button>
          {saved && <span role="status"> Gespeichert.</span>}
        </div>
      )}
    </section>
  );
}

/** Korrektur von Stammdaten durch die Personalabteilung, mit Pflichtbegründung (Protokoll). */
export function EditDialog({
  a,
  onClose,
  onDone,
}: {
  a: ApplicationDetail;
  onClose: () => void;
  onDone: () => void;
}) {
  const people = useQuery({
    queryKey: ["responsible-people", a.id],
    queryFn: () => api.get<PersonOption[]>(`/lookups/responsible-people?application_id=${a.id}`),
    staleTime: 60_000,
  });
  const initial = {
    first_name: a.first_name,
    last_name: a.last_name,
    email: a.email ?? "",
    phone: a.phone ?? "",
    street: a.street ?? "",
    postal_code: a.postal_code ?? "",
    city: a.city ?? "",
    country: a.country ?? "",
    responsible_hr_user_id: a.workflow.responsible_hr?.id ?? "",
    rubric: a.rubric ?? "",
    due_date: "",
  };
  const [v, setV] = useState(initial);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof initial) => (e: { target: { value: string } }) =>
    setV({ ...v, [k]: e.target.value });
  const submit = async () => {
    const changed: Record<string, unknown> = {};
    (Object.keys(initial) as (keyof typeof initial)[]).forEach((k) => {
      if (v[k] !== initial[k]) changed[k] = v[k] === "" ? null : v[k];
    });
    setBusy(true);
    setError(null);
    try {
      await api.patch(`/applications/${a.id}`, { expected_version: a.version, reason, ...changed });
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
      title="Angaben korrigieren"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" onClick={submit} disabled={busy || !reason.trim()}>
            Speichern
          </button>
        </>
      }
    >
      <ErrorAlert error={error} />
      <div className="grid grid-2">
        <Field
          label="Vorname"
          value={v.first_name}
          onChange={set("first_name")}
          error={fieldError(error, "first_name")}
        />
        <Field
          label="Nachname"
          value={v.last_name}
          onChange={set("last_name")}
          error={fieldError(error, "last_name")}
        />
        <Field
          label="E-Mail"
          type="email"
          value={v.email}
          onChange={set("email")}
          error={fieldError(error, "email")}
        />
        <Field label="Telefon" value={v.phone} onChange={set("phone")} error={fieldError(error, "phone")} />
        <Field label="Straße" value={v.street} onChange={set("street")} />
        <Field label="PLZ" value={v.postal_code} onChange={set("postal_code")} />
        <Field label="Ort" value={v.city} onChange={set("city")} />
        <Field label="Land" value={v.country} onChange={set("country")} />
      </div>
      <SelectField
        label="Zuständig in der Personalabteilung"
        value={v.responsible_hr_user_id}
        onChange={(x) => setV({ ...v, responsible_hr_user_id: x })}
        options={[
          { value: "", label: "Nicht festgelegt" },
          ...(people.data ?? []).map((p) => ({ value: p.id, label: p.label })),
        ]}
        error={fieldError(error, "responsible_hr_user_id")}
      />
      <SelectField
        label="Rubrik"
        value={v.rubric}
        onChange={(x) => setV({ ...v, rubric: x })}
        options={RUBRIC_OPTIONS}
        hint="Zum Beispiel Bundesfreiwilligendienst: Dann steht die Nachricht „Hinweis auf die externe Stelle“ zur Verfügung."
        error={fieldError(error, "rubric")}
      />
      <Field
        label="Neue Bearbeitungsfrist (optional)"
        type="date"
        value={v.due_date}
        onChange={set("due_date")}
        error={fieldError(error, "due_date")}
      />
      <TextArea
        label="Grund der Korrektur"
        required
        maxLength={500}
        value={reason}
        onChange={setReason}
        hint="Wird mit den geänderten Feldern (ohne Inhalte) im Protokoll festgehalten."
        error={fieldError(error, "reason")}
      />
    </Dialog>
  );
}

/** Unterlagen nachreichen (z. B. per Post eingegangen); Prüfung wie bei Online-Uploads. */
export function UploadForm({ a, refresh }: Props) {
  const [category, setCategory] = useState("sonstiges");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const upload = async () => {
    const file = input.current?.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("category", category);
    setBusy(true);
    setError(null);
    try {
      await api.post(`/applications/${a.id}/documents`, fd);
      if (input.current) input.current.value = "";
      refresh();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="subform">
      <h3>Unterlage nachreichen</h3>
      <ErrorAlert error={error} />
      <div className="row">
        <SelectField
          label="Art"
          value={category}
          onChange={setCategory}
          options={Object.entries(CATEGORIES).map(([value, label]) => ({ value, label }))}
        />
        <div className="field">
          <label htmlFor="doc-upload">Datei</label>
          <input id="doc-upload" ref={input} type="file" accept=".pdf,.docx,.jpg,.jpeg,.png" />
        </div>
        <button className="btn" onClick={upload} disabled={busy}>
          Hochladen
        </button>
      </div>
    </div>
  );
}
