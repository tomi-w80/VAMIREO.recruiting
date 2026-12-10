import { useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { SystemSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Logo } from "../../components/Logo";
import { formatDateTime, unitLabel } from "../../components/format";
import { Alert, ErrorAlert, Field, Loading, SelectField, fieldError, useConfirm } from "../../components/ui";

export function SettingsPage() {
  const s = useQuery({ queryKey: ["settings"], queryFn: () => api.get<SystemSettings>("/admin/settings") });
  if (s.isLoading) return <Loading />;
  if (!s.data) return <ErrorAlert error={s.error} />;
  return (
    <>
      <div className="page-head">
        <h1>Einstellungen</h1>
      </div>
      <SettingsForm key={s.data.version} s={s.data} />
      <LogoCard custom={s.data.logo_custom} />
    </>
  );
}

function SettingsForm({ s }: { s: SystemSettings }) {
  const { refresh } = useAuth();
  const [f, setF] = useState(s);
  const [saved, setSaved] = useState(false);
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
    const { logo_custom: _l, release_notification: _r, version, ...values } = f;
    void _l;
    void _r;
    if (
      await save
        .mutateAsync({
          version,
          values: { ...values, rating_criteria: values.rating_criteria.map((c) => c.trim()).filter(Boolean) },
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
        <label className="check">
          <input
            type="checkbox"
            checked={f.mfa_required_for_admins}
            onChange={(e) => {
              setF({ ...f, mfa_required_for_admins: e.target.checked });
              setSaved(false);
            }}
          />
          <span>Zwei-Faktor-Anmeldung für Konten mit Administrationsrechten vorschreiben (empfohlen)</span>
        </label>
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
        <p className="hint muted">
          Impressum und Datenschutzhinweise des Portals pflegen Sie unter sys → Datenschutz und Impressum.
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

function LogoCard({ custom }: { custom: boolean }) {
  const { refresh } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  const { confirm, element } = useConfirm();
  const [msg, setMsg] = useState<string | null>(null);
  const upload = useAction(
    (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.put("/admin/settings/logo", fd);
    },
    [["settings"]],
  );
  const reset = useAction(() => api.del("/admin/settings/logo"), [["settings"]]);
  const reload = () => {
    void refresh();
    window.location.reload();
  };
  return (
    <section className="card">
      {element}
      <h2>Logo</h2>
      <p className="muted">
        Standardmäßig wird das Original-Logo von VAMIREO.recruiting unverändert angezeigt. Ein eigenes Logo
        (PNG, JPG oder WEBP, höchstens 1 MB) ersetzt es in der gesamten Anwendung.
      </p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      <ErrorAlert error={upload.error ?? reset.error} />
      <div style={{ width: 280, height: 64, marginBottom: 16 }}>
        <Logo />
      </div>
      <div className="row">
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          id="logo-file"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (
              file &&
              (await upload.mutateAsync(file).then(
                () => true,
                () => false,
              ))
            ) {
              setMsg("Logo übernommen.");
              reload();
            }
            e.target.value = "";
          }}
        />
        <label htmlFor="logo-file" className="btn">
          Eigenes Logo hochladen
        </label>
        {custom && (
          <button
            className="btn"
            onClick={async () => {
              if (await confirm("Eigenes Logo entfernen und das Original-Logo verwenden?"))
                if (
                  await reset.mutateAsync(undefined).then(
                    () => true,
                    () => false,
                  )
                )
                  reload();
            }}
          >
            Original-Logo wiederherstellen
          </button>
        )}
      </div>
    </section>
  );
}
