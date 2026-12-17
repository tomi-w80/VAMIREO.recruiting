import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { RUBRIC_OPTIONS } from "../../api/rubrics";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { ApplicationSummary, Job } from "../../api/types";
import { CATEGORIES, SOURCES, formatBytes, unitLabel } from "../../components/format";
import { RichTextField } from "../../components/RichTextField";
import { Alert, ErrorAlert, Field, Loading, SelectField, fieldError } from "../../components/ui";
import { AttachmentPicker, guessCategory, type MailDetail } from "./MailInboxPage";

interface Staged {
  token: string;
  filename: string;
  size_bytes: number;
  category: string;
}

const localInput = (value?: string) => {
  const d = value ? new Date(value) : new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
};

const escapeHtml = (v: string) =>
  v.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Nachrichtentext als einfache Absätze für den Editor (der Server bereinigt das HTML zusätzlich). */
const textToHtml = (text: string) =>
  text
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map((p) => `<p>${escapeHtml(p).replace(/\n/g, "<br>")}</p>`)
    .join("");

/** Vorbelegung aus einer Nachricht des E-Mail-Eingangs; alle Angaben sind vor dem Speichern prüfbar. */
function fromMail(m: MailDetail) {
  const parts = (m.from_name ?? "").replace(/,/g, " ").trim().split(/\s+/).filter(Boolean);
  return {
    ...EMPTY,
    job_posting_id: m.suggested_jobs.length === 1 ? (m.suggested_jobs[0]?.id ?? "") : "",
    source: "email",
    source_detail: "E-Mail-Eingang",
    received_at: localInput(m.received_at),
    first_name: parts.length > 1 ? parts.slice(0, -1).join(" ") : "",
    last_name: parts[parts.length - 1] ?? "",
    email: m.from_address ?? "",
    motivation_text: m.body_text ? textToHtml(m.body_text) : "",
  };
}

const EMPTY = {
  job_posting_id: "",
  org_unit_id: "",
  source: "post",
  source_detail: "",
  rubric: "",
  received_at: "",
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  street: "",
  postal_code: "",
  city: "",
  country: "",
  earliest_start_date: "",
  desired_weekly_hours: "",
  motivation_text: "",
};

export function ManualIntakePage() {
  const [params] = useSearchParams();
  const mailId = params.get("mail");
  const mail = useQuery({
    queryKey: ["mail-intake", "detail", mailId],
    queryFn: () => api.get<MailDetail>(`/mail-intake/${mailId}`),
    enabled: !!mailId,
  });
  if (!mailId) return <IntakeForm mail={null} />;
  if (mail.isLoading) return <Loading />;
  if (!mail.data) return <ErrorAlert error={mail.error} />;
  return <IntakeForm key={mail.data.id} mail={mail.data} />;
}

function IntakeForm({ mail }: { mail: MailDetail | null }) {
  const navigate = useNavigate();
  const [key] = useState(() => crypto.randomUUID());
  const [f, setF] = useState(() => (mail ? fromMail(mail) : { ...EMPTY, received_at: localInput() }));
  const usableMailFiles = (mail?.attachments ?? []).filter(
    (a) => a.scan_status !== "infected" && a.scan_status !== "error",
  );
  const [mailFiles, setMailFiles] = useState<Record<string, string>>(() =>
    Object.fromEntries(usableMailFiles.map((a) => [a.id, guessCategory(a.filename)])),
  );
  const [initiative, setInitiative] = useState(false);
  const [privacy, setPrivacy] = useState(false);
  const [confirmMail, setConfirmMail] = useState(false);
  const [files, setFiles] = useState<Staged[]>([]);
  const [category, setCategory] = useState("lebenslauf");
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const jobs = useQuery({
    queryKey: ["jobs", "erfassung"],
    queryFn: () => api.get<Job[]>("/jobs?status=alle"),
  });
  const units = useUnitOptions();
  const create = useAction(
    (body: object) => api.post<ApplicationSummary>("/applications/manual", body),
    [["applications"], ["mail-intake"]],
  );
  const set =
    (k: keyof typeof EMPTY) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
      setF({ ...f, [k]: e.target.value });
  const setV = (k: keyof typeof EMPTY) => (v: string) => setF({ ...f, [k]: v });
  const err = (k: string) => fieldError(create.error, k);
  const selectable = (jobs.data ?? []).filter((j) => j.status !== "entwurf" && j.status !== "archiviert");

  async function upload(file: File) {
    setUploadError(null);
    setUploading(true);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("category", category);
    fd.append("submission_key", key);
    try {
      const up = await api.post<Staged>("/applications/uploads", fd);
      setFiles((prev) => [...prev, up]);
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : "Hochladen fehlgeschlagen.");
    } finally {
      setUploading(false);
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const opt = (v: string) => (v.trim() ? v.trim() : null);
    const body = {
      submission_key: key,
      job_posting_id: initiative ? null : opt(f.job_posting_id),
      org_unit_id: initiative ? opt(f.org_unit_id) : null,
      source: f.source,
      source_detail: opt(f.source_detail),
      rubric: opt(f.rubric),
      received_at: new Date(f.received_at).toISOString(),
      first_name: f.first_name.trim(),
      last_name: f.last_name.trim(),
      email: opt(f.email),
      phone: opt(f.phone),
      street: opt(f.street),
      postal_code: opt(f.postal_code),
      city: opt(f.city),
      country: opt(f.country),
      earliest_start_date: opt(f.earliest_start_date),
      desired_weekly_hours: opt(f.desired_weekly_hours.replace(",", ".")),
      motivation_text: opt(f.motivation_text),
      documents: files.map((x) => x.token),
      privacy_provided: privacy,
      send_confirmation: confirmMail && !!f.email.trim(),
      inbound_mail_id: mail?.id ?? null,
      mail_documents: Object.entries(mailFiles).map(([id, category]) => ({ id, category })),
    };
    const created = await create.mutateAsync(body).catch(() => null);
    if (created) navigate(`/bewerbungen/${created.id}`);
    else window.scrollTo({ top: 0 });
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>{mail ? "Bewerbung aus E-Mail übernehmen" : "Bewerbung erfassen"}</h1>
          <p className="muted">
            {mail
              ? "Die Angaben sind aus der Nachricht vorbelegt. Bitte prüfen und ergänzen Sie sie vor dem Speichern."
              : "Bewerbungen, die per Post, E-Mail oder persönlich eingehen, werden hier mit Herkunft erfasst."}
          </p>
        </div>
        <Link className="btn" to={mail ? `/e-mail-eingang/${mail.id}` : "/bewerbungen"}>
          Abbrechen
        </Link>
      </div>
      <form className="card" onSubmit={submit} noValidate>
        <ErrorAlert error={create.error} />
        {mail && (
          <Alert kind="info">
            Aus dem E-Mail-Eingang: „{mail.subject || "(ohne Betreff)"}“
            {mail.suggested_jobs.length === 1 && " – Stelle aus dem Betreff vorgeschlagen"}. Nach dem
            Speichern verlässt die Nachricht den Eingang; Absender, Betreff und Text werden dort gelöscht.
          </Alert>
        )}
        <fieldset>
          <legend>Zuordnung und Herkunft</legend>
          <label className="check">
            <input type="checkbox" checked={initiative} onChange={(e) => setInitiative(e.target.checked)} />
            <span>Initiativbewerbung (keine Stelle)</span>
          </label>
          <div className="grid grid-2">
            {initiative ? (
              <SelectField
                label="Zuständige Organisationseinheit"
                value={f.org_unit_id}
                onChange={setV("org_unit_id")}
                error={err("org_unit_id")}
                required
                options={[
                  { value: "", label: "Bitte wählen" },
                  ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
                ]}
              />
            ) : (
              <SelectField
                label="Stelle"
                value={f.job_posting_id}
                onChange={setV("job_posting_id")}
                error={err("job_posting_id")}
                required
                options={[
                  { value: "", label: "Bitte wählen" },
                  ...selectable.map((j) => ({
                    value: j.id,
                    label: `${j.posting_number} – ${j.title} (${j.status_label})`,
                  })),
                ]}
              />
            )}
            <SelectField
              label="Eingangsweg"
              value={f.source}
              onChange={setV("source")}
              error={err("source")}
              options={Object.entries(SOURCES)
                .filter(([k]) => k !== "online")
                .map(([value, label]) => ({ value, label }))}
            />
            <Field
              label="Herkunft (Details)"
              value={f.source_detail}
              onChange={set("source_detail")}
              error={err("source_detail")}
              hint="z. B. Name des Jobportals"
            />
            <SelectField
              label="Rubrik"
              value={f.rubric}
              onChange={setV("rubric")}
              error={err("rubric")}
              options={RUBRIC_OPTIONS}
            />
            <Field
              label="Eingegangen am"
              type="datetime-local"
              value={f.received_at}
              onChange={set("received_at")}
              error={err("received_at")}
              required
            />
          </div>
        </fieldset>
        <fieldset>
          <legend>Person</legend>
          <div className="grid grid-2">
            <Field
              label="Vorname"
              value={f.first_name}
              onChange={set("first_name")}
              error={err("first_name")}
              required
              autoComplete="off"
            />
            <Field
              label="Nachname"
              value={f.last_name}
              onChange={set("last_name")}
              error={err("last_name")}
              required
              autoComplete="off"
            />
            <Field
              label="E-Mail"
              type="email"
              value={f.email}
              onChange={set("email")}
              error={err("email")}
              hint="optional"
              autoComplete="off"
            />
            <Field
              label="Telefon"
              value={f.phone}
              onChange={set("phone")}
              error={err("phone")}
              hint="optional"
              autoComplete="off"
            />
            <Field
              label="Straße und Hausnummer"
              value={f.street}
              onChange={set("street")}
              error={err("street")}
              autoComplete="off"
            />
            <Field
              label="PLZ"
              value={f.postal_code}
              onChange={set("postal_code")}
              error={err("postal_code")}
              autoComplete="off"
            />
            <Field label="Ort" value={f.city} onChange={set("city")} error={err("city")} autoComplete="off" />
            <Field
              label="Land"
              value={f.country}
              onChange={set("country")}
              error={err("country")}
              autoComplete="off"
            />
            <Field
              label="Frühester Eintritt"
              type="date"
              value={f.earliest_start_date}
              onChange={set("earliest_start_date")}
              error={err("earliest_start_date")}
            />
            <Field
              label="Gewünschte Wochenstunden"
              inputMode="decimal"
              value={f.desired_weekly_hours}
              onChange={set("desired_weekly_hours")}
              error={err("desired_weekly_hours")}
            />
          </div>
          <RichTextField
            label="Anschreiben / persönliche Nachricht"
            rows={6}
            value={f.motivation_text}
            onChange={(v) => setF((prev) => ({ ...prev, motivation_text: v }))}
            hint="Text aus Brief oder E-Mail übernehmen; Absätze, Aufzählungen und Hervorhebungen bleiben erhalten."
            error={err("motivation_text")}
          />
        </fieldset>
        {mail && (
          <AttachmentPicker attachments={usableMailFiles} selected={mailFiles} setSelected={setMailFiles} />
        )}
        <fieldset>
          <legend>{mail ? "Weitere Unterlagen" : "Unterlagen"}</legend>
          <p className="muted">
            PDF, DOCX, JPG oder PNG. Alle Dateien werden vor dem Abruf auf Schadsoftware geprüft.
          </p>
          <div className="row">
            <SelectField
              label="Art der Unterlage"
              value={category}
              onChange={setCategory}
              options={Object.entries(CATEGORIES).map(([value, label]) => ({ value, label }))}
            />
            <input
              id="manual-file"
              type="file"
              className="sr-only"
              accept=".pdf,.docx,.jpg,.jpeg,.png"
              disabled={uploading}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void upload(file);
                e.target.value = "";
              }}
            />
            <label htmlFor="manual-file" className="btn" aria-disabled={uploading}>
              {uploading ? "Wird hochgeladen …" : "Datei hinzufügen"}
            </label>
          </div>
          {uploadError && <Alert kind="error">{uploadError}</Alert>}
          {files.length > 0 && (
            <ul>
              {files.map((x) => (
                <li key={x.token}>
                  {CATEGORIES[x.category]}: {x.filename} ({formatBytes(x.size_bytes)}){" "}
                  <button
                    type="button"
                    className="btn small"
                    onClick={() => setFiles(files.filter((y) => y.token !== x.token))}
                  >
                    Entfernen
                  </button>
                </li>
              ))}
            </ul>
          )}
        </fieldset>
        <fieldset>
          <legend>Datenschutz und Bestätigung</legend>
          <label className="check">
            <input type="checkbox" checked={privacy} onChange={(e) => setPrivacy(e.target.checked)} />
            <span>
              Die Datenschutzhinweise für schriftliche Bewerbungen wurden der Person bereitgestellt (z. B. mit
              der Eingangsbestätigung).
            </span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={confirmMail}
              disabled={!f.email.trim()}
              onChange={(e) => setConfirmMail(e.target.checked)}
            />
            <span>
              Eingangsbestätigung per E-Mail senden{!f.email.trim() && " (nur mit E-Mail-Adresse möglich)"}
            </span>
          </label>
        </fieldset>
        <button className="btn primary" type="submit" disabled={create.isPending || uploading}>
          Bewerbung erfassen
        </button>
      </form>
    </>
  );
}
