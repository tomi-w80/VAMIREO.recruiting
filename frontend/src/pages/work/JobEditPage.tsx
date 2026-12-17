import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { ContactOption, Job } from "../../api/types";
import { CONTRACT_TYPES, unitLabel } from "../../components/format";
import { RichTextField } from "../../components/RichTextField";
import { ErrorAlert, Field, Loading, fieldError } from "../../components/ui";

type Form = {
  title: string;
  company_id: string;
  facility_id: string;
  department_id: string;
  responsible_department_id: string;
  work_location: string;
  description: string;
  requirements: string;
  employment_scope: string;
  contract_type: string;
  start_date: string;
  start_date_text: string;
  application_deadline: string;
  contact_user_id: string;
  contact_display: string;
  unpublish_at: string;
  cv_required: boolean;
};

const EMPTY: Form = {
  title: "",
  company_id: "",
  facility_id: "",
  department_id: "",
  responsible_department_id: "",
  work_location: "",
  description: "",
  requirements: "",
  employment_scope: "",
  contract_type: "unbefristet",
  start_date: "",
  start_date_text: "",
  application_deadline: "",
  contact_user_id: "",
  contact_display: "",
  unpublish_at: "",
  cv_required: true,
};

function toLocalInput(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function JobEditPage() {
  const { id } = useParams();
  const job = useQuery({ queryKey: ["job", id], queryFn: () => api.get<Job>(`/jobs/${id}`), enabled: !!id });
  if (id && job.isLoading) return <Loading />;
  if (id && !job.data) return <ErrorAlert error={job.error} />;
  const initial: Form = job.data
    ? (Object.fromEntries(
        Object.keys(EMPTY).map((k) => {
          const v = job.data[k as keyof Job];
          if (k === "unpublish_at") return [k, toLocalInput(v as string | null)];
          return [k, v === null ? "" : v];
        }),
      ) as Form)
    : EMPTY;
  return <JobForm key={job.data?.version ?? "neu"} job={job.data} initial={initial} />;
}

function JobForm({ job, initial }: { job?: Job; initial: Form }) {
  const navigate = useNavigate();
  const units = useUnitOptions();
  const contacts = useQuery({
    queryKey: ["contacts"],
    queryFn: () => api.get<ContactOption[]>("/lookups/contacts"),
  });
  const [f, setF] = useState<Form>(initial);
  const save = useAction(
    (body: object) => (job ? api.put<Job>(`/jobs/${job.id}`, body) : api.post<Job>("/jobs", body)),
    [["jobs"], ["job", job?.id ?? ""]],
  );
  const set =
    (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
      setF({ ...f, [k]: e.target.value });
  const err = (k: string) => fieldError(save.error, k);
  const selectedContact = contacts.data?.find((u) => u.id === f.contact_user_id);
  // Signatur übernehmen, solange der Kontakttext leer ist oder nur eine Signatur enthält (nicht von Hand geändert).
  const chooseContact = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    const signature = contacts.data?.find((u) => u.id === id)?.signature;
    const untouched =
      !f.contact_display.trim() ||
      (contacts.data ?? []).some((u) => u.signature && u.signature === f.contact_display);
    setF({
      ...f,
      contact_user_id: id,
      contact_display: signature && untouched ? signature : f.contact_display,
    });
  };
  const unitSelect = (k: keyof Form, label: string, types: string[], required = false) => (
    <div className="field">
      <label htmlFor={`j-${k}`}>
        {label}
        {required ? " *" : ""}
      </label>
      <select
        id={`j-${k}`}
        value={f[k] as string}
        onChange={set(k)}
        required={required}
        aria-invalid={err(k) ? true : undefined}
      >
        <option value="">{required ? "Bitte wählen" : "– keine Angabe –"}</option>
        {units.data
          ?.filter((u) => types.includes(u.type))
          .map((u) => (
            <option key={u.id} value={u.id}>
              {unitLabel(u)}
            </option>
          ))}
      </select>
      {err(k) && <span className="error">{err(k)}</span>}
    </div>
  );

  async function submit(e: FormEvent) {
    e.preventDefault();
    const nul = (v: string) => (v.trim() ? v.trim() : null);
    const body = {
      ...f,
      company_id: nul(f.company_id),
      facility_id: nul(f.facility_id),
      department_id: nul(f.department_id),
      contact_user_id: nul(f.contact_user_id),
      contact_display: nul(f.contact_display),
      start_date: nul(f.start_date),
      start_date_text: nul(f.start_date_text),
      application_deadline: nul(f.application_deadline),
      unpublish_at: f.unpublish_at ? new Date(f.unpublish_at).toISOString() : null,
      ...(job ? { version: job.version } : {}),
    };
    const saved = await save.mutateAsync(body).catch(() => null);
    if (saved) navigate(`/stellen/${saved.id}`);
  }

  return (
    <form onSubmit={submit}>
      <div className="page-head">
        <h1>{job ? `Stelle bearbeiten: ${job.title}` : "Neue Stelle"}</h1>
      </div>
      <ErrorAlert error={save.error} />
      <div className="card">
        <Field
          label="Stellenbezeichnung *"
          value={f.title}
          onChange={set("title")}
          required
          maxLength={300}
          error={err("title")}
        />
        <fieldset>
          <legend>Zuordnung</legend>
          <div className="grid grid-2">
            {unitSelect("company_id", "Gesellschaft", ["gesellschaft"])}
            {unitSelect("facility_id", "Einrichtung", ["einrichtung", "standort"])}
            {unitSelect("department_id", "Fachbereich", ["fachbereich", "abteilung"])}
            {unitSelect(
              "responsible_department_id",
              "Zuständige Organisationseinheit",
              ["gesellschaft", "standort", "einrichtung", "fachbereich", "abteilung"],
              true,
            )}
          </div>
          <p className="hint muted">
            Die zuständige Einheit bestimmt, wer die Stelle und die eingehenden Bewerbungen sehen darf.
          </p>
        </fieldset>
        <fieldset>
          <legend>Rahmendaten</legend>
          <div className="grid grid-2">
            <Field
              label="Arbeitsort *"
              value={f.work_location}
              onChange={set("work_location")}
              required
              maxLength={300}
              error={err("work_location")}
            />
            <Field
              label="Beschäftigungsumfang *"
              value={f.employment_scope}
              onChange={set("employment_scope")}
              required
              maxLength={200}
              hint="z. B. Teilzeit 30 Std./Woche"
              error={err("employment_scope")}
            />
            <div className="field">
              <label htmlFor="j-contract">Vertragsart *</label>
              <select id="j-contract" value={f.contract_type} onChange={set("contract_type")}>
                {Object.entries(CONTRACT_TYPES).map(([k, l]) => (
                  <option key={k} value={k}>
                    {l}
                  </option>
                ))}
              </select>
            </div>
            <Field
              label="Bewerbungsfrist"
              type="date"
              value={f.application_deadline}
              onChange={set("application_deadline")}
              hint="Bewerbungen sind bis zum Ende dieses Tages möglich."
              error={err("application_deadline")}
            />
            <Field
              label="Eintrittstermin"
              type="date"
              value={f.start_date}
              onChange={set("start_date")}
              error={err("start_date")}
            />
            <Field
              label="Eintrittstermin als Text"
              value={f.start_date_text}
              onChange={set("start_date_text")}
              maxLength={100}
              hint="z. B. „ab sofort“ – ersetzt das Datum in der Anzeige"
            />
            <Field
              label="Ende der Veröffentlichung"
              type="datetime-local"
              value={f.unpublish_at}
              onChange={set("unpublish_at")}
              error={err("unpublish_at")}
            />
          </div>
          <label className="check">
            <input
              type="checkbox"
              checked={f.cv_required}
              onChange={(e) => setF({ ...f, cv_required: e.target.checked })}
            />
            <span>Lebenslauf ist Pflicht</span>
          </label>
        </fieldset>
        <fieldset>
          <legend>Text der Ausschreibung</legend>
          <p className="hint muted">
            Formatierung über die Werkzeugleiste: Überschriften, Aufzählungen, fett, kursiv und Links. Bilder,
            Tabellen und Farben sind bewusst nicht möglich.
          </p>
          <RichTextField
            label="Aufgaben und Beschreibung"
            required
            rows={10}
            value={f.description}
            onChange={(v) => setF((prev) => ({ ...prev, description: v }))}
            error={err("description")}
          />
          <RichTextField
            label="Anforderungen"
            rows={6}
            value={f.requirements}
            onChange={(v) => setF((prev) => ({ ...prev, requirements: v }))}
            error={err("requirements")}
          />
        </fieldset>
        <fieldset>
          <legend>Ansprechpartner</legend>
          <div className="grid grid-2">
            <div className="field">
              <label htmlFor="j-contact">Ansprechpartner (intern)</label>
              <select id="j-contact" value={f.contact_user_id} onChange={chooseContact}>
                <option value="">– keine Angabe –</option>
                {contacts.data?.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="j-contact-display">Öffentlich angezeigter Kontakt</label>
              <textarea
                id="j-contact-display"
                className="prose"
                rows={3}
                value={f.contact_display}
                onChange={set("contact_display")}
                maxLength={1000}
              />
              <span className="hint">
                Wird auf der Stellenseite angezeigt. Bei Auswahl des Ansprechpartners wird seine Signatur
                eingesetzt; der Text bleibt änderbar.
              </span>
              {selectedContact?.signature && selectedContact.signature !== f.contact_display && (
                <button
                  type="button"
                  className="btn small"
                  onClick={() => setF({ ...f, contact_display: selectedContact.signature ?? "" })}
                >
                  Signatur von {selectedContact.label} übernehmen
                </button>
              )}
            </div>
          </div>
        </fieldset>
        <div className="row">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
          <button className="btn" type="button" onClick={() => navigate(-1)}>
            Abbrechen
          </button>
        </div>
      </div>
    </form>
  );
}
