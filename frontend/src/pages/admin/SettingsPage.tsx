import { useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { SystemSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Logo } from "../../components/Logo";
import { Alert, ErrorAlert, Field, Loading, fieldError, useConfirm } from "../../components/ui";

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
  const [f, setF] = useState(s);
  const [saved, setSaved] = useState(false);
  const save = useAction((body: object) => api.put("/admin/settings", body), [["settings"]]);
  const num = (k: keyof SystemSettings) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setF({ ...f, [k]: Number(e.target.value) });
    setSaved(false);
  };
  const err = (k: string) => fieldError(save.error, k);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const { logo_custom: _l, version, ...values } = f;
    void _l;
    if (
      await save.mutateAsync({ version, values }).then(
        () => true,
        () => false,
      )
    ) {
      setSaved(true);
      document.documentElement.style.setProperty("--brand-override", f.branding_primary_color);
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
