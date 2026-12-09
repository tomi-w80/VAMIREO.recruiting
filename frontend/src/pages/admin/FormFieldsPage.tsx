import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { Job } from "../../api/types";
import { Dialog, ErrorAlert, Field, Loading, SelectField, fieldError } from "../../components/ui";

interface FormFieldDef {
  id: string;
  job_posting_id: string | null;
  key: string;
  label: string;
  help_text: string | null;
  type: string;
  options: string[];
  required: boolean;
  sort_order: number;
  active: boolean;
  version: number;
}

const TYPES: Record<string, string> = {
  text: "Text (einzeilig)",
  textarea: "Text (mehrzeilig)",
  date: "Datum",
  number: "Zahl",
  select: "Auswahl",
  checkbox: "Ja/Nein",
};

const BLANK = {
  job_posting_id: "",
  key: "",
  label: "",
  help_text: "",
  type: "text",
  options: "",
  required: false,
  sort_order: 0,
  active: true,
};

export function FormFieldsPage() {
  const fields = useQuery({
    queryKey: ["form-fields"],
    queryFn: () => api.get<FormFieldDef[]>("/admin/form-fields"),
  });
  const jobs = useQuery({
    queryKey: ["jobs", "alle"],
    queryFn: () => api.get<Job[]>("/jobs?status=alle"),
    retry: false,
  });
  const [edit, setEdit] = useState<FormFieldDef | "new" | null>(null);
  const jobTitle = (id: string | null) =>
    id ? (jobs.data?.find((j) => j.id === id)?.title ?? "Stellenbezogen") : "Alle Formulare";
  if (fields.isLoading) return <Loading />;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Formularfelder</h1>
          <p className="muted">
            Zusätzliche Felder im Bewerbungsformular, für alle Formulare oder für eine einzelne Stelle. Name,
            Kontaktdaten, Unterlagen und Datenschutzhinweis sind immer enthalten.
          </p>
        </div>
        <button className="btn primary" onClick={() => setEdit("new")}>
          Feld anlegen
        </button>
      </div>
      <ErrorAlert error={fields.error} />
      <div className="card table-wrap">
        <table>
          <thead>
            <tr>
              <th>Bezeichnung</th>
              <th>Schlüssel</th>
              <th>Art</th>
              <th>Gilt für</th>
              <th>Pflicht</th>
              <th>Status</th>
              <th>
                <span className="sr-only">Aktionen</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {fields.data?.map((f) => (
              <tr key={f.id}>
                <td>{f.label}</td>
                <td className="mono">{f.key}</td>
                <td>{TYPES[f.type]}</td>
                <td>{jobTitle(f.job_posting_id)}</td>
                <td>{f.required ? "Ja" : "Nein"}</td>
                <td>
                  {f.active ? (
                    <span className="badge ok">aktiv</span>
                  ) : (
                    <span className="badge">inaktiv</span>
                  )}
                </td>
                <td>
                  <button className="btn small" onClick={() => setEdit(f)}>
                    Bearbeiten
                  </button>
                </td>
              </tr>
            ))}
            {fields.data?.length === 0 && (
              <tr>
                <td colSpan={7} className="muted">
                  Keine zusätzlichen Felder.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {edit && (
        <FieldDialog
          field={edit === "new" ? null : edit}
          jobs={(jobs.data ?? []).filter((j) => j.status !== "archiviert")}
          onClose={() => setEdit(null)}
        />
      )}
    </>
  );
}

function FieldDialog({
  field,
  jobs,
  onClose,
}: {
  field: FormFieldDef | null;
  jobs: Job[];
  onClose: () => void;
}) {
  const [f, setF] = useState(
    field
      ? {
          ...field,
          job_posting_id: field.job_posting_id ?? "",
          help_text: field.help_text ?? "",
          options: field.options.join("\n"),
        }
      : BLANK,
  );
  const save = useAction(
    (body: object) =>
      field ? api.put(`/admin/form-fields/${field.id}`, body) : api.post("/admin/form-fields", body),
    [["form-fields"]],
  );
  const err = (k: string) => fieldError(save.error, k);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      ...(field ? { version: field.version } : {}),
      job_posting_id: f.job_posting_id || null,
      key: f.key.trim(),
      label: f.label.trim(),
      help_text: f.help_text.trim() || null,
      type: f.type,
      options:
        f.type === "select"
          ? f.options
              .split("\n")
              .map((o) => o.trim())
              .filter(Boolean)
          : [],
      required: f.required,
      sort_order: Number(f.sort_order) || 0,
      active: f.active,
    };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog
      open
      title={field ? "Feld bearbeiten" : "Feld anlegen"}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" form="field-form" disabled={save.isPending}>
            Speichern
          </button>
        </>
      }
    >
      <form id="field-form" onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field
          label="Bezeichnung"
          value={f.label}
          onChange={(e) => setF({ ...f, label: e.target.value })}
          error={err("label")}
          required
        />
        <Field
          label="Schlüssel"
          value={f.key}
          onChange={(e) => setF({ ...f, key: e.target.value })}
          error={err("key")}
          disabled={!!field}
          hint="Kleinbuchstaben, Ziffern und Unterstrich, z. B. fuehrerschein. Später nicht änderbar."
          required
        />
        <SelectField
          label="Gilt für"
          value={f.job_posting_id}
          onChange={(v) => setF({ ...f, job_posting_id: v })}
          error={err("job_posting_id")}
          options={[
            { value: "", label: "Alle Formulare" },
            ...jobs.map((j) => ({ value: j.id, label: `${j.posting_number} – ${j.title}` })),
          ]}
        />
        <SelectField
          label="Art"
          value={f.type}
          onChange={(v) => setF({ ...f, type: v })}
          error={err("type")}
          options={Object.entries(TYPES).map(([value, label]) => ({ value, label }))}
        />
        {f.type === "select" && (
          <div className="field">
            <label htmlFor="field-options">Auswahlwerte (ein Wert je Zeile)</label>
            <textarea
              id="field-options"
              rows={4}
              value={f.options}
              onChange={(e) => setF({ ...f, options: e.target.value })}
            />
            {err("options") && <span className="error">{err("options")}</span>}
          </div>
        )}
        <Field
          label="Hilfetext"
          value={f.help_text}
          onChange={(e) => setF({ ...f, help_text: e.target.value })}
          error={err("help_text")}
        />
        <Field
          label="Reihenfolge"
          type="number"
          value={f.sort_order}
          onChange={(e) => setF({ ...f, sort_order: Number(e.target.value) })}
          error={err("sort_order")}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={f.required}
            onChange={(e) => setF({ ...f, required: e.target.checked })}
          />
          <span>Pflichtfeld im Onlineportal</span>
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={f.active}
            onChange={(e) => setF({ ...f, active: e.target.checked })}
          />
          <span>Aktiv</span>
        </label>
      </form>
    </Dialog>
  );
}
