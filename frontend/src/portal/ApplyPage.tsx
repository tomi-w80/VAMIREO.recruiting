import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { RichText } from "../components/RichText";
import { Alert, ErrorAlert, Field, Loading } from "../components/ui";
import { portalApi, type FormConfig, type FormFieldDef, type Uploaded } from "./api";

const ACCEPT = ".pdf,.docx,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png";

/** Stabiler Schlüssel je Formular: Wiederholtes Absenden erzeugt keine Dublette (BW-03). */
function submissionKey(scope: string): string {
  const storageKey = `vr-submission:${scope}`;
  let key = sessionStorage.getItem(storageKey);
  if (!key) {
    key = crypto.randomUUID();
    sessionStorage.setItem(storageKey, key);
  }
  return key;
}

const LABELS: Record<string, string> = {
  first_name: "Vorname",
  last_name: "Nachname",
  email: "E-Mail-Adresse",
  phone: "Telefonnummer",
  street: "Straße und Hausnummer",
  postal_code: "Postleitzahl",
  city: "Ort",
  country: "Land",
  earliest_start_date: "Frühestmöglicher Eintritt",
  desired_weekly_hours: "Gewünschte Wochenarbeitszeit",
  motivation_text: "Persönliche Nachricht",
  documents: "Unterlagen",
  privacy: "Datenschutzhinweise",
};

type Values = Record<string, string>;

export function ApplyPage({ initiative = false }: { initiative?: boolean }) {
  const { slug = "" } = useParams();
  const scope = initiative ? "initiativ" : slug;
  const cfg = useQuery({
    queryKey: ["form", scope],
    queryFn: () => portalApi.form(initiative ? null : slug),
    staleTime: Infinity,
  });
  const [done, setDone] = useState<string | null>(null);
  if (done) return <Success number={done} />;
  if (cfg.isLoading) return <Loading />;
  if (cfg.error || !cfg.data)
    return (
      <>
        <h1>Bewerbung nicht möglich</h1>
        {cfg.error instanceof ApiError && cfg.error.status === 404 ? (
          <p>{cfg.error.message}</p>
        ) : (
          <ErrorAlert error={cfg.error} />
        )}
        <Link to="/">Zur Stellenübersicht</Link>
      </>
    );
  return (
    <ApplyForm
      cfg={cfg.data}
      scope={scope}
      slug={initiative ? null : slug}
      onDone={setDone}
      refetch={cfg.refetch}
    />
  );
}

function ApplyForm({
  cfg,
  scope,
  slug,
  onDone,
  refetch,
}: {
  cfg: FormConfig;
  scope: string;
  slug: string | null;
  onDone: (n: string) => void;
  refetch: () => Promise<unknown>;
}) {
  const [key] = useState(() => submissionKey(scope));
  const [v, setV] = useState<Values>({});
  const [custom, setCustom] = useState<Record<string, string | boolean>>({});
  const [files, setFiles] = useState<Uploaded[]>([]);
  const [privacyOk, setPrivacyOk] = useState(false);
  const [honeypot, setHoneypot] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const summaryRef = useRef<HTMLDivElement>(null);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setV({ ...v, [k]: e.target.value });

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    for (const k of ["first_name", "last_name", "email"]) if (!v[k]?.trim()) e[k] = "Bitte ausfüllen.";
    if (v.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.email.trim()))
      e.email = "Bitte eine gültige E-Mail-Adresse angeben.";
    if (cfg.job?.cv_required && !files.some((f) => f.category === "lebenslauf"))
      e.documents = "Für diese Stelle ist ein Lebenslauf erforderlich.";
    for (const f of cfg.fields) {
      const val = custom[f.key];
      if (f.required && (val === undefined || val === "" || val === false))
        e[`custom.${f.key}`] = "Bitte ausfüllen.";
    }
    if (!privacyOk) e.privacy = "Bitte bestätigen Sie die Kenntnisnahme der Datenschutzhinweise.";
    return e;
  }

  function showErrors(e: Record<string, string>, message: string | null) {
    setErrors(e);
    setFormError(message);
    requestAnimationFrame(() => summaryRef.current?.focus());
  }

  async function submit(ev: FormEvent) {
    ev.preventDefault();
    const e = validate();
    if (Object.keys(e).length) return showErrors(e, null);
    setBusy(true);
    const optional = (k: string) => v[k]?.trim() || null;
    try {
      const res = await portalApi.submit({
        job: slug,
        initiative: slug === null,
        submission_key: key,
        form_token: cfg.form_token,
        website: honeypot || null,
        first_name: (v.first_name ?? "").trim(),
        last_name: (v.last_name ?? "").trim(),
        email: (v.email ?? "").trim(),
        phone: optional("phone"),
        street: optional("street"),
        postal_code: optional("postal_code"),
        city: optional("city"),
        country: optional("country"),
        earliest_start_date: optional("earliest_start_date"),
        desired_weekly_hours: optional("desired_weekly_hours")?.replace(",", ".") ?? null,
        motivation_text: optional("motivation_text"),
        custom,
        documents: files.map((f) => f.token),
        privacy_notice_id: cfg.privacy.id,
        privacy_acknowledged: privacyOk,
      });
      sessionStorage.removeItem(`vr-submission:${scope}`);
      onDone(res.number);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "form_expired" || err.code === "privacy_outdated") await refetch();
        showErrors(err.fieldErrors, err.message);
      } else showErrors({}, "Die Bewerbung konnte nicht gesendet werden. Bitte versuchen Sie es erneut.");
    } finally {
      setBusy(false);
    }
  }

  const errorEntries = Object.entries(errors);
  const title = cfg.job ? `Bewerbung: ${cfg.job.title}` : "Initiativbewerbung";
  return (
    <>
      <p>
        <Link to={cfg.job ? `/stellen/${cfg.job.slug}` : "/"}>← Zurück</Link>
      </p>
      <h1>{title}</h1>
      <p className="muted">Pflichtfelder sind mit * gekennzeichnet.</p>
      <div ref={summaryRef} tabIndex={-1} aria-live="assertive">
        {(formError || errorEntries.length > 0) && (
          <div className="alert error" role="alert">
            <p>
              <strong>{formError ?? "Bitte prüfen Sie Ihre Angaben."}</strong>
            </p>
            {errorEntries.length > 0 && (
              <ul>
                {errorEntries.map(([k, msg]) => (
                  <li key={k}>
                    <a href={`#f-${k.replace(".", "-")}`}>
                      {LABELS[k] ?? cfg.fields.find((f) => `custom.${f.key}` === k)?.label ?? k}: {msg}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
      <form onSubmit={submit} noValidate className="apply-form">
        <fieldset>
          <legend>Persönliche Angaben</legend>
          <div className="grid grid-2">
            <Field
              id="f-first_name"
              label="Vorname *"
              autoComplete="given-name"
              required
              value={v.first_name ?? ""}
              onChange={set("first_name")}
              error={errors.first_name}
              maxLength={200}
            />
            <Field
              id="f-last_name"
              label="Nachname *"
              autoComplete="family-name"
              required
              value={v.last_name ?? ""}
              onChange={set("last_name")}
              error={errors.last_name}
              maxLength={200}
            />
            <Field
              id="f-email"
              label="E-Mail-Adresse *"
              type="email"
              autoComplete="email"
              required
              value={v.email ?? ""}
              onChange={set("email")}
              error={errors.email}
              maxLength={320}
            />
            <Field
              id="f-phone"
              label="Telefonnummer"
              type="tel"
              autoComplete="tel"
              value={v.phone ?? ""}
              onChange={set("phone")}
              error={errors.phone}
              maxLength={50}
            />
          </div>
          <Field
            id="f-street"
            label="Straße und Hausnummer"
            autoComplete="street-address"
            value={v.street ?? ""}
            onChange={set("street")}
            error={errors.street}
            maxLength={300}
          />
          <div className="grid grid-3">
            <Field
              id="f-postal_code"
              label="Postleitzahl"
              autoComplete="postal-code"
              value={v.postal_code ?? ""}
              onChange={set("postal_code")}
              error={errors.postal_code}
              maxLength={20}
            />
            <Field
              id="f-city"
              label="Ort"
              autoComplete="address-level2"
              value={v.city ?? ""}
              onChange={set("city")}
              error={errors.city}
              maxLength={200}
            />
            <Field
              id="f-country"
              label="Land"
              autoComplete="country-name"
              value={v.country ?? ""}
              onChange={set("country")}
              error={errors.country}
              maxLength={100}
            />
          </div>
        </fieldset>

        <fieldset>
          <legend>Ihre Bewerbung</legend>
          <div className="grid grid-2">
            <Field
              id="f-earliest_start_date"
              label="Frühestmöglicher Eintritt"
              type="date"
              value={v.earliest_start_date ?? ""}
              onChange={set("earliest_start_date")}
              error={errors.earliest_start_date}
            />
            <Field
              id="f-desired_weekly_hours"
              label="Gewünschte Wochenarbeitszeit (Stunden)"
              inputMode="decimal"
              value={v.desired_weekly_hours ?? ""}
              onChange={set("desired_weekly_hours")}
              error={errors.desired_weekly_hours}
              maxLength={5}
            />
          </div>
          <TextArea
            id="f-motivation_text"
            label="Persönliche Nachricht"
            value={v.motivation_text ?? ""}
            onChange={set("motivation_text")}
            error={errors.motivation_text}
            maxLength={5000}
          />
          {cfg.fields.map((f) => (
            <CustomField
              key={f.key}
              def={f}
              value={custom[f.key]}
              error={errors[`custom.${f.key}`]}
              onChange={(val) => setCustom({ ...custom, [f.key]: val })}
            />
          ))}
        </fieldset>

        <Uploads cfg={cfg} submissionKey={key} files={files} setFiles={setFiles} error={errors.documents} />

        <fieldset>
          <legend>Datenschutz</legend>
          {cfg.privacy.is_draft_text && (
            <Alert kind="warn">
              Entwurf – nicht freigegeben. Die Datenschutzhinweise werden noch abgestimmt.
            </Alert>
          )}
          <details className="privacy">
            <summary>
              {cfg.privacy.title} (Fassung {cfg.privacy.version}) lesen
            </summary>
            <RichText className="privacy-text" html={cfg.privacy.html} />
          </details>
          <div className="check" id="f-privacy">
            <input
              id="privacy-ok"
              type="checkbox"
              checked={privacyOk}
              onChange={(e) => setPrivacyOk(e.target.checked)}
              aria-invalid={errors.privacy ? true : undefined}
              aria-describedby={errors.privacy ? "privacy-err" : undefined}
            />
            <label htmlFor="privacy-ok">Ich habe die Datenschutzhinweise zur Kenntnis genommen. *</label>
          </div>
          {errors.privacy && (
            <p id="privacy-err" className="field-error">
              {errors.privacy}
            </p>
          )}
        </fieldset>

        {/* Honeypot: für Menschen unsichtbar und nicht per Tastatur erreichbar (OE-12) */}
        <div className="hp" aria-hidden="true">
          <label htmlFor="website">Webseite</label>
          <input
            id="website"
            name="website"
            tabIndex={-1}
            autoComplete="off"
            value={honeypot}
            onChange={(e) => setHoneypot(e.target.value)}
          />
        </div>

        <button className="btn primary large" type="submit" disabled={busy}>
          {busy ? "Wird gesendet …" : "Bewerbung absenden"}
        </button>
      </form>
    </>
  );
}

function TextArea({
  id,
  label,
  error,
  ...rest
}: { id: string; label: string; error?: string } & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <textarea
        id={id}
        className="prose"
        rows={6}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-err` : undefined}
        {...rest}
      />
      {error && (
        <span id={`${id}-err`} className="error">
          {error}
        </span>
      )}
    </div>
  );
}

function CustomField({
  def,
  value,
  error,
  onChange,
}: {
  def: FormFieldDef;
  value: string | boolean | undefined;
  error?: string;
  onChange: (v: string | boolean) => void;
}) {
  const id = `f-custom-${def.key}`;
  const label = `${def.label}${def.required ? " *" : ""}`;
  const describedBy =
    [def.help_text ? `${id}-hint` : null, error ? `${id}-err` : null].filter(Boolean).join(" ") || undefined;
  const extra = (
    <>
      {def.help_text && (
        <span id={`${id}-hint`} className="hint">
          {def.help_text}
        </span>
      )}
      {error && (
        <span id={`${id}-err`} className="error">
          {error}
        </span>
      )}
    </>
  );
  if (def.type === "checkbox")
    return (
      <div className="field">
        <div className="check">
          <input
            id={id}
            type="checkbox"
            checked={value === true}
            onChange={(e) => onChange(e.target.checked)}
            aria-invalid={error ? true : undefined}
            aria-describedby={describedBy}
          />
          <label htmlFor={id}>{label}</label>
        </div>
        {extra}
      </div>
    );
  if (def.type === "select")
    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        <select
          id={id}
          value={(value as string) ?? ""}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
        >
          <option value="">Bitte wählen</option>
          {def.options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
        {extra}
      </div>
    );
  if (def.type === "textarea")
    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        <textarea
          id={id}
          className="prose"
          rows={4}
          maxLength={5000}
          value={(value as string) ?? ""}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
        />
        {extra}
      </div>
    );
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type={def.type === "date" ? "date" : "text"}
        inputMode={def.type === "number" ? "decimal" : undefined}
        maxLength={500}
        value={(value as string) ?? ""}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
      />
      {extra}
    </div>
  );
}

function formatSize(bytes: number) {
  return bytes >= 1024 * 1024
    ? `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`
    : `${Math.ceil(bytes / 1024)} KB`;
}

function Uploads({
  cfg,
  submissionKey,
  files,
  setFiles,
  error,
}: {
  cfg: FormConfig;
  submissionKey: string;
  files: Uploaded[];
  setFiles: (f: Uploaded[]) => void;
  error?: string;
}) {
  const [category, setCategory] = useState(cfg.job?.cv_required ? "lebenslauf" : "anschreiben");
  const [busy, setBusy] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const catId = useId();
  async function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploadError(null);
    if (file.size > cfg.max_file_mb * 1024 * 1024) {
      setUploadError(`Die Datei „${file.name}“ ist größer als ${cfg.max_file_mb} MB.`);
      return;
    }
    setBusy(true);
    setStatus(`„${file.name}“ wird hochgeladen …`);
    try {
      const up = await portalApi.upload(file, category, submissionKey);
      setFiles([...files, up]);
      if (up.category === "lebenslauf") setCategory("anschreiben");
      setStatus(`„${up.filename}“ wurde hinzugefügt.`);
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.message : "Das Hochladen ist fehlgeschlagen.");
      setStatus("");
    } finally {
      setBusy(false);
    }
  }

  async function remove(f: Uploaded) {
    await portalApi.discard(f.token, submissionKey).catch(() => undefined);
    setFiles(files.filter((x) => x.token !== f.token));
    setStatus(`„${f.filename}“ wurde entfernt.`);
  }

  const total = files.reduce((s, f) => s + f.size_bytes, 0);
  return (
    <fieldset id="f-documents">
      <legend>Unterlagen{cfg.job?.cv_required ? " *" : ""}</legend>
      <p className="hint">
        PDF, DOCX, JPG oder PNG; höchstens {cfg.max_file_mb} MB je Datei und {cfg.max_total_mb} MB insgesamt.
        {cfg.job?.cv_required && " Ein Lebenslauf ist erforderlich."}
      </p>
      {files.length > 0 && (
        <ul className="file-list">
          {files.map((f) => (
            <li key={f.token}>
              <span>
                <strong>{cfg.categories[f.category]}</strong>: {f.filename}{" "}
                <span className="muted">({formatSize(f.size_bytes)})</span>
              </span>
              <button
                type="button"
                className="btn small"
                onClick={() => void remove(f)}
                aria-label={`${f.filename} entfernen`}
              >
                Entfernen
              </button>
            </li>
          ))}
        </ul>
      )}
      {files.length < cfg.max_files && (
        <div className="upload-row">
          <div className="field">
            <label htmlFor={catId}>Art des Dokuments</label>
            <select id={catId} value={category} onChange={(e) => setCategory(e.target.value)}>
              {Object.entries(cfg.categories).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <span className="label" id={`${catId}-file`}>
              Datei
            </span>
            <input
              ref={inputRef}
              className="sr-only"
              type="file"
              accept={ACCEPT}
              onChange={onFile}
              aria-labelledby={`${catId}-file`}
              id={`${catId}-input`}
              tabIndex={-1}
            />
            <button type="button" className="btn" disabled={busy} onClick={() => inputRef.current?.click()}>
              {busy ? "Wird hochgeladen …" : "Datei auswählen und hochladen"}
            </button>
          </div>
        </div>
      )}
      <p className="sr-only" role="status" aria-live="polite">
        {status}
      </p>
      {total > 0 && <p className="muted">Insgesamt {formatSize(total)}</p>}
      {uploadError && <Alert kind="error">{uploadError}</Alert>}
      {error && <p className="field-error">{error}</p>}
    </fieldset>
  );
}

function Success({ number }: { number: string }) {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => ref.current?.focus(), []);
  return (
    <section className="card success" aria-labelledby="erfolg">
      <h1 id="erfolg" ref={ref} tabIndex={-1}>
        Vielen Dank für Ihre Bewerbung
      </h1>
      <p>Ihre Bewerbung ist bei uns eingegangen.</p>
      <p className="number">
        Ihre Bewerbungsnummer: <strong className="mono">{number}</strong>
      </p>
      <p>
        Bitte notieren Sie sich die Nummer für Rückfragen. Sie erhalten zusätzlich eine Eingangsbestätigung
        per E-Mail.
      </p>
      <Link to="/">Zur Stellenübersicht</Link>
    </section>
  );
}
