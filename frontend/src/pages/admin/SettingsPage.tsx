import { useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { ApiError, api } from "../../api/client";
import { PORTAL_ICONS, formatLinks, parseLinks, type PortalLink } from "../../api/portalLinks";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { SystemSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { formatDateTime, unitLabel } from "../../components/format";
import { RichTextField } from "../../components/RichTextField";
import { Alert, ErrorAlert, Field, Loading, SelectField, fieldError } from "../../components/ui";

/** Verweislisten des Karriereportals (0.5.7): Einstellungsfeld → Eingabe mit Zeilen „Bezeichnung | Adresse“. */
const LINK_FIELDS = {
  portal_band_links: false,
  portal_sidebar_links: false,
  portal_sidebar_box_links: false,
  portal_footer_links: true,
} as const;
type LinkField = keyof typeof LINK_FIELDS;

export function SettingsPage() {
  // Der Speicherhinweis liegt hier, nicht im Formular: Nach dem Speichern wird das Formular mit der
  // neuen Version neu aufgebaut (key), und sein eigener Zustand ginge dabei verloren.
  const [saved, setSaved] = useState(false);
  const s = useQuery({ queryKey: ["settings"], queryFn: () => api.get<SystemSettings>("/admin/settings") });
  if (s.isLoading) return <Loading />;
  if (!s.data) return <ErrorAlert error={s.error} />;
  return (
    <>
      <div className="page-head">
        <h1>Einstellungen</h1>
      </div>
      <SettingsForm key={s.data.version} s={s.data} saved={saved} setSaved={setSaved} />
      <p className="muted">
        Das Logo der Anwendung und das Logo des Karriereportals laden Sie unter{" "}
        <strong>sys → Organisation</strong> hoch.
      </p>
    </>
  );
}

function SettingsForm({
  s,
  saved,
  setSaved,
}: {
  s: SystemSettings;
  saved: boolean;
  setSaved: (v: boolean) => void;
}) {
  const { refresh } = useAuth();
  const [f, setF] = useState(s);
  const [linkText, setLinkText] = useState<Record<LinkField, string>>(() => ({
    portal_band_links: formatLinks(s.portal_band_links),
    portal_sidebar_links: formatLinks(s.portal_sidebar_links),
    portal_sidebar_box_links: formatLinks(s.portal_sidebar_box_links),
    portal_footer_links: formatLinks(s.portal_footer_links, true),
  }));
  const [linkErrors, setLinkErrors] = useState<Partial<Record<LinkField, string>>>({});
  const save = useAction((body: object) => api.put("/admin/settings", body), [["settings"]]);
  const num = (k: keyof SystemSettings) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setF({ ...f, [k]: Number(e.target.value) });
    setSaved(false);
  };
  const units = useUnitOptions();
  const text = (k: keyof SystemSettings) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setF({ ...f, [k]: e.target.value });
    setSaved(false);
  };
  const err = (k: string) => fieldError(save.error, k);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const {
      logo_custom: _l,
      portal_logo_custom: _p,
      portal_sidebar_image_custom: _si,
      release_notification: _r,
      version,
      ...values
    } = f;
    void _l;
    void _p;
    void _si;
    void _r;
    const links: Partial<Record<LinkField, PortalLink[]>> = {};
    const errors: Partial<Record<LinkField, string>> = {};
    for (const key of Object.keys(LINK_FIELDS) as LinkField[]) {
      const parsed = parseLinks(linkText[key], LINK_FIELDS[key]);
      if (parsed.error) errors[key] = parsed.error;
      else links[key] = parsed.links;
    }
    setLinkErrors(errors);
    if (Object.keys(errors).length) return;
    if (
      await save
        .mutateAsync({
          version,
          values: {
            ...values,
            ...links,
            rating_criteria: values.rating_criteria.map((c) => c.trim()).filter(Boolean),
          },
        })
        .then(
          () => true,
          () => false,
        )
    ) {
      setSaved(true);
      document.documentElement.style.setProperty("--brand-override", f.branding_primary_color);
      void refresh(); // Kopfzeile (Unternehmensname) und App-Umschalter aktualisieren
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      {saved && <Alert kind="ok">Gespeichert. Die Einstellungen gelten ab sofort.</Alert>}
      <ErrorAlert error={save.error} />
      <fieldset>
        <legend>Sitzungen</legend>
        <div className="grid grid-2">
          <Field
            label="Abmeldung nach Inaktivität (Minuten)"
            type="number"
            value={f.session_idle_minutes}
            onChange={num("session_idle_minutes")}
            error={err("session_idle_minutes")}
            hint="5 bis 480"
          />
          <Field
            label="Maximale Sitzungsdauer (Stunden)"
            type="number"
            value={f.session_absolute_hours}
            onChange={num("session_absolute_hours")}
            error={err("session_absolute_hours")}
            hint="1 bis 24"
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Anmeldeschutz</legend>
        <p className="muted">
          Konten mit Administrationsrechten sind immer lokale Konten und melden sich immer mit
          Zwei-Faktor-Anmeldung an. Das lässt sich nicht abschalten.
        </p>
        <div className="grid grid-2">
          <Field
            label="Sperre lokaler Konten nach Fehlversuchen"
            type="number"
            value={f.local_lockout_threshold}
            onChange={num("local_lockout_threshold")}
            error={err("local_lockout_threshold")}
          />
          <Field
            label="Sperrdauer (Minuten)"
            type="number"
            value={f.local_lockout_minutes}
            onChange={num("local_lockout_minutes")}
            error={err("local_lockout_minutes")}
          />
          <Field
            label="Anmeldeversuche je IP-Adresse (15 Minuten)"
            type="number"
            value={f.login_rate_limit_per_ip}
            onChange={num("login_rate_limit_per_ip")}
            error={err("login_rate_limit_per_ip")}
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Anwendung</legend>
        <div className="grid grid-2">
          <Field
            label="Öffentliche Adresse der Anwendung"
            type="url"
            value={f.app_base_url}
            onChange={text("app_base_url")}
            error={err("app_base_url")}
            hint="z. B. https://bewerbung.example.org – für Links in E-Mails und QR-Codes"
          />
          {!f.app_base_url.trim() && (
            <Alert kind="warn">
              Ohne öffentliche Adresse werden interne E-Mails mit Link nicht versendet – z. B. bei
              Weiterleitung an einen Fachbereich oder bei neuer Zuständigkeit. Es erscheint dann nur der
              Hinweis in der Anwendung.
            </Alert>
          )}
          <Field
            label="Name des Unternehmens"
            value={f.organization_name}
            onChange={text("organization_name")}
            error={err("organization_name")}
            hint="Platzhalter {{unternehmen}} in E-Mails"
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>VAMIREO-Anwendungen</legend>
        <p className="muted">
          Adressen der übrigen VAMIREO-Anwendungen für den Umschalter oben in der Seitennavigation. Leere
          Felder blenden die Anwendung aus. VAMIREO.recruiting funktioniert unabhängig davon.
        </p>
        <div className="grid grid-2">
          <Field
            label="Adresse von VAMIREO.doku"
            type="url"
            value={f.link_doku_url}
            onChange={text("link_doku_url")}
            error={err("link_doku_url")}
          />
          <Field
            label="Adresse von VAMIREO.erp"
            type="url"
            value={f.link_erp_url}
            onChange={text("link_erp_url")}
            error={err("link_erp_url")}
          />
          <Field
            label="Adresse von VAMIREO.project"
            type="url"
            value={f.link_project_url}
            onChange={text("link_project_url")}
            error={err("link_project_url")}
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Karriereportal</legend>
        <SelectField
          label="Gesellschaft im Kopf des Karriereportals"
          value={f.portal_company_id ?? ""}
          onChange={(v) => {
            setF({ ...f, portal_company_id: v || null });
            setSaved(false);
          }}
          error={err("portal_company_id")}
          hint="Name, Anschrift und Kontakt kommen aus sys → Organisation. Ohne Auswahl wird die erste aktive Gesellschaft angezeigt."
          options={[
            { value: "", label: "Automatisch (erste aktive Gesellschaft)" },
            ...(units.data ?? [])
              .filter((u) => u.type === "gesellschaft")
              .map((u) => ({ value: u.id, label: u.name })),
          ]}
        />
        <Field
          label="Überschrift der Stellenübersicht"
          value={f.portal_heading}
          onChange={text("portal_heading")}
          error={err("portal_heading")}
          maxLength={120}
        />
        <RichTextField
          label="Einleitung der Stellenübersicht"
          value={f.portal_intro_html}
          onChange={(html) => {
            setF({ ...f, portal_intro_html: html });
            setSaved(false);
          }}
          error={err("portal_intro_html")}
          hint="Erscheint unter der Überschrift, z. B. Begrüßung, Vorstellung der Gesellschaft und Hinweis auf Bewerbungen von Menschen mit Beeinträchtigung."
          rows={6}
        />
        <div className="field">
          <label htmlFor="portal-color">Farbe der Stellenleisten</label>
          <div className="row">
            <input
              id="portal-color"
              type="color"
              value={f.portal_accent_color}
              aria-describedby={
                err("portal_accent_color") ? "portal-color-hint portal-color-err" : "portal-color-hint"
              }
              aria-invalid={err("portal_accent_color") ? true : undefined}
              onChange={(e) => {
                setF({ ...f, portal_accent_color: e.target.value });
                setSaved(false);
              }}
            />
            <code>{f.portal_accent_color}</code>
          </div>
          <p className="hint" id="portal-color-hint">
            Weiße Schrift muss auf dieser Farbe gut lesbar sein (Kontrast mindestens 4,5 : 1). Zu helle Farben
            werden beim Speichern abgelehnt.
          </p>
          {err("portal_accent_color") && (
            <span id="portal-color-err" className="error">
              {err("portal_accent_color")}
            </span>
          )}
        </div>
        <h3>Rahmen wie auf Ihrer Website</h3>
        <p className="hint muted">
          Damit das Portal wie eine Seite Ihrer Website aussieht, tragen Sie hier die Verweise Ihrer Website
          ein: eine Zeile je Verweis im Format <code>Bezeichnung | Adresse</code>. Leere Bereiche werden im
          Portal nicht angezeigt. Ein Verweis auf das Portal selbst (Adresse mit <code>/karriere/</code> auf
          diesem Server) wird als aktuelle Seite hervorgehoben.
        </p>
        <div className="field">
          <label className="check">
            <input
              type="checkbox"
              checked={f.portal_header_contact}
              onChange={(e) => {
                setF({ ...f, portal_header_contact: e.target.checked });
                setSaved(false);
              }}
            />
            Name, Anschrift und Kontakt der Gesellschaft im Kopf neben dem Logo anzeigen
          </label>
          <span className="hint">
            Abschalten, wenn das Logo den Namen schon enthält – wie auf Ihrer Website steht dann nur das Logo
            im Kopf.
          </span>
        </div>
        <Field
          label="Verweis „Startseite“ im Band (Adresse Ihrer Website)"
          value={f.portal_home_url}
          onChange={text("portal_home_url")}
          error={err("portal_home_url")}
          maxLength={300}
          placeholder="https://www.example.de/startseite.html"
        />
        <LinkLines
          label="Verweise im Band (rechts, vor der Suche)"
          hint="Höchstens 6 Zeilen, z. B. „Aktuelles | https://www.example.de/aktuelles.html“. Ohne Einträge zeigt das Band „Stellenangebote“ und „Initiativbewerbung“."
          value={linkText.portal_band_links}
          onChange={(v) => {
            setLinkText({ ...linkText, portal_band_links: v });
            setSaved(false);
          }}
          error={linkErrors.portal_band_links ?? listError(save.error, "portal_band_links")}
          rows={4}
        />
        <Field
          label="Überschrift der Seitennavigation"
          value={f.portal_sidebar_heading}
          onChange={text("portal_sidebar_heading")}
          error={err("portal_sidebar_heading")}
          maxLength={60}
          placeholder="Das sind wir"
        />
        <LinkLines
          label="Verweise der Seitennavigation (links)"
          hint="Höchstens 15 Zeilen. Für „Unsere Stellenangebote“ die Adresse des Portals eintragen, dann ist der Eintrag als aktuelle Seite markiert."
          value={linkText.portal_sidebar_links}
          onChange={(v) => {
            setLinkText({ ...linkText, portal_sidebar_links: v });
            setSaved(false);
          }}
          error={linkErrors.portal_sidebar_links ?? listError(save.error, "portal_sidebar_links")}
          rows={8}
        />
        <LinkLines
          label="Hervorgehobene Kästen unter der Seitennavigation"
          hint="Höchstens 3 Zeilen, z. B. „Ansprechpartner | https://www.example.de/ansprechpartner.html“."
          value={linkText.portal_sidebar_box_links}
          onChange={(v) => {
            setLinkText({ ...linkText, portal_sidebar_box_links: v });
            setSaved(false);
          }}
          error={linkErrors.portal_sidebar_box_links ?? listError(save.error, "portal_sidebar_box_links")}
          rows={2}
        />
        <LinkLines
          label="Verweise in der Fußzeile"
          hint={`Höchstens 10 Zeilen, optional mit Symbol: „Kontakt | https://www.example.de/kontakt.html | telefon“. Symbole: ${Object.keys(PORTAL_ICONS).join(", ")}. Impressum und Datenschutz des Portals werden immer automatisch angehängt.`}
          value={linkText.portal_footer_links}
          onChange={(v) => {
            setLinkText({ ...linkText, portal_footer_links: v });
            setSaved(false);
          }}
          error={linkErrors.portal_footer_links ?? listError(save.error, "portal_footer_links")}
          rows={6}
        />
        <p className="hint muted">
          Impressum und Datenschutzhinweise des Portals pflegen Sie unter sys → Datenschutz und Impressum. Das
          Logo des Portals und das Bild über der Seitennavigation finden Sie unter sys → Organisation.
        </p>
      </fieldset>
      <fieldset>
        <legend>Bewerbungseingang</legend>
        <div className="grid grid-2">
          <Field
            label="Maximale Größe je Datei (MB)"
            type="number"
            value={f.upload_max_file_mb}
            onChange={num("upload_max_file_mb")}
            error={err("upload_max_file_mb")}
          />
          <Field
            label="Maximale Gesamtgröße je Bewerbung (MB)"
            type="number"
            value={f.upload_max_total_mb}
            onChange={num("upload_max_total_mb")}
            error={err("upload_max_total_mb")}
          />
          <Field
            label="Maximale Anzahl Dateien"
            type="number"
            value={f.upload_max_files}
            onChange={num("upload_max_files")}
            error={err("upload_max_files")}
          />
          <Field
            label="Mindestausfüllzeit des Formulars (Sekunden)"
            type="number"
            value={f.form_min_fill_seconds}
            onChange={num("form_min_fill_seconds")}
            error={err("form_min_fill_seconds")}
            hint="Schutz vor automatisierten Einsendungen"
          />
          <Field
            label="Bearbeitungsfrist für neue Bewerbungen (Werktage)"
            type="number"
            value={f.intake_due_business_days}
            onChange={num("intake_due_business_days")}
            error={err("intake_due_business_days")}
          />
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={f.initiative_enabled}
            onChange={(e) => {
              setF({ ...f, initiative_enabled: e.target.checked });
              setSaved(false);
            }}
          />
          <span>Initiativbewerbungen im Portal zulassen</span>
        </label>
        <SelectField
          label="Zuständige Organisationseinheit für Initiativbewerbungen"
          value={f.initiative_org_unit_id ?? ""}
          onChange={(v) => {
            setF({ ...f, initiative_org_unit_id: v || null });
            setSaved(false);
          }}
          error={err("initiative_org_unit_id")}
          options={[
            { value: "", label: "Nicht festgelegt" },
            ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
          ]}
        />
      </fieldset>
      <fieldset>
        <legend>Bewerbungsablauf</legend>
        <label className="check">
          <input
            type="checkbox"
            checked={f.rejection_without_email_enabled}
            onChange={(e) => {
              setF({ ...f, rejection_without_email_enabled: e.target.checked });
              setSaved(false);
            }}
          />
          <span>
            „Absage anderweitig mitgeteilt“ zulassen (Absage per Post, Telefon oder persönlich ohne E-Mail,
            T26)
          </span>
        </label>
        <div className="field">
          <label htmlFor="criteria">Bewertungskriterien (eines je Zeile, höchstens 10)</label>
          <textarea
            id="criteria"
            rows={4}
            value={f.rating_criteria.join("\n")}
            aria-invalid={err("rating_criteria") ? true : undefined}
            onChange={(e) => {
              setF({ ...f, rating_criteria: e.target.value.split("\n") });
              setSaved(false);
            }}
          />
          <span className="hint">
            Freiwillige Skala 1–5 in der Akte. Es wird keine Gesamtpunktzahl gebildet.
          </span>
          {err("rating_criteria") && <span className="error">{err("rating_criteria")}</span>}
        </div>
      </fieldset>
      <fieldset>
        <legend>Datenschutz</legend>
        <div className="row">
          <Field
            label="Mindestgruppengröße in Auswertungen"
            type="number"
            min={2}
            max={50}
            value={f.stats_min_group_size}
            onChange={num("stats_min_group_size")}
            error={err("stats_min_group_size")}
            hint="Kleinere Werte werden in Auswertungen nicht ausgewiesen (Kleingruppenschutz)."
          />
          <Field
            label="Aufbewahrung des Audit-Protokolls (Monate)"
            type="number"
            min={6}
            max={120}
            value={f.audit_retention_months}
            onChange={num("audit_retention_months")}
            error={err("audit_retention_months")}
            hint="Ältere Einträge entfernt das Betriebskommando purge-audit-log (siehe Administrationshandbuch)."
          />
        </div>
      </fieldset>
      <fieldset>
        <legend>Update-Mitteilungen</legend>
        <label className="check">
          <input
            type="checkbox"
            checked={f.release_mail_enabled}
            aria-describedby="release-mail-hint"
            onChange={(e) => {
              setF({ ...f, release_mail_enabled: e.target.checked });
              setSaved(false);
            }}
          />
          <span>Alle Mitarbeitenden bei einer neuen Version per E-Mail informieren</span>
        </label>
        <p className="hint" id="release-mail-hint">
          Einmal je Version an alle aktiven Benutzerkonten mit E-Mail-Adresse, Inhalt wie unter Software-Info.
          Versendet wird erst, wenn der E-Mail-Versand eingerichtet und aktiv ist.
        </p>
        <p>
          {f.release_notification
            ? `Zuletzt gemeldet: Version ${f.release_notification.version} am ${formatDateTime(f.release_notification.notified_at)} an ${f.release_notification.recipients} ${f.release_notification.recipients === 1 ? "Person" : "Personen"}.`
            : "Bisher wurde keine Version gemeldet."}
        </p>
      </fieldset>
      <fieldset>
        <legend>Erscheinungsbild</legend>
        <div className="field">
          <label htmlFor="color">Akzentfarbe</label>
          <div className="row">
            <input
              id="color"
              type="color"
              value={f.branding_primary_color}
              onChange={(e) => {
                setF({ ...f, branding_primary_color: e.target.value });
                setSaved(false);
              }}
            />
            <code>{f.branding_primary_color}</code>
          </div>
        </div>
      </fieldset>
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}

/** Fehler des Servers zu einer Verweisliste, z. B. „portal_band_links.1.url“ → „Zeile 2: …“. */
function listError(error: unknown, key: string): string | undefined {
  if (!(error instanceof ApiError)) return undefined;
  for (const [k, msg] of Object.entries(error.fieldErrors)) {
    if (k === key) return msg;
    const m = k.match(new RegExp(`^${key}\\.(\\d+)`));
    if (m) return `Eintrag ${Number(m[1]) + 1}: ${msg}`;
  }
  return undefined;
}

function LinkLines({
  label,
  hint,
  value,
  onChange,
  error,
  rows,
}: {
  label: string;
  hint: string;
  value: string;
  onChange: (v: string) => void;
  error?: string;
  rows: number;
}) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <textarea
        id={id}
        className="mono"
        rows={rows}
        value={value}
        spellCheck={false}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-hint ${id}-err` : `${id}-hint`}
        onChange={(e) => onChange(e.target.value)}
      />
      <span id={`${id}-hint`} className="hint">
        {hint}
      </span>
      {error && (
        <span id={`${id}-err`} className="error">
          {error}
        </span>
      )}
    </div>
  );
}
