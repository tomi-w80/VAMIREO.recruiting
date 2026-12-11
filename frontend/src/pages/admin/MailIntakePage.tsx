import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import { Alert, ErrorAlert, Field, Loading, SelectField, fieldError } from "../../components/ui";
import { formatDateTime } from "../../components/format";

interface Imap {
  enabled: boolean;
  host: string;
  port: number;
  security: "tls" | "starttls";
  username: string;
  password_set: boolean;
  folder: string;
  processed_action: "move" | "delete";
  processed_folder: string;
  ca_certificates_pem: string;
  timeout_seconds: number;
  last_fetch_at: string | null;
  last_fetch_ok: boolean | null;
  last_fetch_message: string | null;
  last_fetch_count: number | null;
  open_count: number;
  version: number;
}

type Result = { ok: boolean; message: string };

/** sys → E-Mail-Eingang: Postfach für Bewerbungen per E-Mail (IMAP). Zeigt keine Nachrichten. */
export function MailIntakeConfigPage() {
  // Außerhalb des Formulars, das nach dem Speichern mit neuer Version neu aufgebaut wird
  const [saved, setSaved] = useState(false);
  const q = useQuery({
    queryKey: ["mail-intake-config"],
    queryFn: () => api.get<Imap>("/admin/mail-intake"),
  });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>E-Mail-Eingang</h1>
          <p className="muted">
            VAMIREO.recruiting ruft das Bewerbungspostfach alle zwei Minuten ab. Die Personalabteilung
            übernimmt die Nachrichten unter „Bewerbungen → E-Mail-Eingang“ per Klick; automatisch entsteht
            keine Bewerbung.
          </p>
        </div>
      </div>
      {/* Neu aufbauen, sobald gespeichert wurde: alte Testergebnisse gelten nicht mehr. */}
      <StatusCard key={`status-${q.data.version}`} s={q.data} />
      <ImapForm key={`form-${q.data.version}`} s={q.data} saved={saved} setSaved={setSaved} />
    </>
  );
}

function StatusCard({ s }: { s: Imap }) {
  const test = useAction(() => api.post<Result>("/admin/mail-intake/test", {}), []);
  const fetchNow = useAction(
    () => api.post<Result>("/admin/mail-intake/fetch", {}),
    [["mail-intake-config"]],
  );
  // Es zählt die zuletzt ausgelöste Aktion, nicht die erste mit Ergebnis.
  const [last, setLast] = useState<"test" | "fetch" | null>(null);
  const action = last === "fetch" ? fetchNow : last === "test" ? test : null;
  const result = action?.data;
  return (
    <section className="card" aria-labelledby="imap-status">
      <h2 id="imap-status">Status</h2>
      <dl className="facts">
        <div>
          <dt>Abruf</dt>
          <dd>{s.enabled ? "eingeschaltet" : "ausgeschaltet"}</dd>
        </div>
        <div>
          <dt>Letzter Abruf</dt>
          <dd>{s.last_fetch_at ? formatDateTime(s.last_fetch_at) : "noch keiner"}</dd>
        </div>
        <div>
          <dt>Ergebnis</dt>
          <dd>{s.last_fetch_message ?? "–"}</dd>
        </div>
        <div>
          <dt>Offene Nachrichten</dt>
          <dd>{s.open_count}</dd>
        </div>
      </dl>
      {s.last_fetch_ok === false && (
        <Alert kind="error">Der letzte Abruf ist fehlgeschlagen: {s.last_fetch_message}</Alert>
      )}
      <ErrorAlert error={action?.error ?? null} />
      {result && <Alert kind={result.ok ? "ok" : "error"}>{result.message}</Alert>}
      <div className="row">
        <button
          className="btn"
          type="button"
          onClick={() => {
            setLast("test");
            test.mutate(undefined);
          }}
          disabled={test.isPending}
        >
          Verbindung testen
        </button>
        <button
          className="btn"
          type="button"
          onClick={() => {
            setLast("fetch");
            fetchNow.mutate(undefined);
          }}
          disabled={!s.enabled || fetchNow.isPending}
        >
          Jetzt abrufen
        </button>
      </div>
      <p className="hint">
        Der Test meldet sich mit der gespeicherten Konfiguration an und zählt die Nachrichten im Ordner, ohne
        etwas abzurufen.
      </p>
    </section>
  );
}

function ImapForm({ s, saved, setSaved }: { s: Imap; saved: boolean; setSaved: (v: boolean) => void }) {
  const [f, setF] = useState(s);
  const [password, setPassword] = useState("");
  const [removePassword, setRemovePassword] = useState(false);
  const save = useAction(
    (body: object) => api.put<Imap>("/admin/mail-intake", body),
    [["mail-intake-config"]],
  );
  const err = (k: string) => fieldError(save.error, k);
  const upd = (patch: Partial<Imap>) => {
    setF({ ...f, ...patch });
    setSaved(false);
  };
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      version: s.version,
      enabled: f.enabled,
      host: f.host,
      port: f.port,
      security: f.security,
      username: f.username,
      password: removePassword ? "" : password ? password : null,
      folder: f.folder,
      processed_action: f.processed_action,
      processed_folder: f.processed_folder,
      ca_certificates_pem: f.ca_certificates_pem,
      timeout_seconds: f.timeout_seconds,
    };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      setSaved(true);
  }
  return (
    <form className="card" onSubmit={submit} aria-labelledby="imap-config">
      <h2 id="imap-config">Postfach</h2>
      {saved && <Alert kind="ok">Gespeichert.</Alert>}
      <ErrorAlert error={save.error} />
      {err("_") && <Alert kind="error">{err("_")}</Alert>}
      <label className="check">
        <input type="checkbox" checked={f.enabled} onChange={(e) => upd({ enabled: e.target.checked })} />
        <span>Bewerbungspostfach abrufen</span>
      </label>
      <fieldset>
        <legend>Mailserver (IMAP)</legend>
        <div className="grid grid-2">
          <Field
            label="Server"
            value={f.host}
            onChange={(e) => upd({ host: e.target.value })}
            error={err("host")}
            hint="z. B. der interne Name des Kopano-Servers"
          />
          <Field
            label="Port"
            type="number"
            value={f.port}
            onChange={(e) => upd({ port: Number(e.target.value) })}
            error={err("port")}
          />
          <SelectField
            label="Verbindungssicherheit"
            value={f.security}
            onChange={(v) => upd({ security: v as Imap["security"], port: v === "tls" ? 993 : 143 })}
            error={err("security")}
            options={[
              { value: "tls", label: "IMAPS – TLS ab Verbindungsbeginn (Port 993, empfohlen)" },
              { value: "starttls", label: "STARTTLS (Port 143)" },
            ]}
            hint="Eine unverschlüsselte Verbindung ist nicht möglich."
          />
          <Field
            label="Zeitlimit (Sekunden)"
            type="number"
            value={f.timeout_seconds}
            onChange={(e) => upd({ timeout_seconds: Number(e.target.value) })}
            error={err("timeout_seconds")}
          />
        </div>
        <div className="field">
          <label htmlFor="imap-ca">Eigene Zertifizierungsstelle (PEM, optional)</label>
          <textarea
            id="imap-ca"
            rows={4}
            className="mono"
            value={f.ca_certificates_pem}
            onChange={(e) => upd({ ca_certificates_pem: e.target.value })}
            aria-describedby="imap-ca-hint"
          />
          <span id="imap-ca-hint" className="hint">
            Nur nötig, wenn das Serverzertifikat von einer internen Zertifizierungsstelle stammt. Zertifikat
            und Hostname werden immer geprüft.
          </span>
          {err("ca_certificates_pem") && <span className="error">{err("ca_certificates_pem")}</span>}
        </div>
      </fieldset>
      <fieldset>
        <legend>Anmeldung</legend>
        <div className="grid grid-2">
          <Field
            label="Benutzername"
            value={f.username}
            onChange={(e) => upd({ username: e.target.value })}
            error={err("username")}
            autoComplete="off"
          />
          <Field
            label="Passwort"
            type="password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              setRemovePassword(false);
              setSaved(false);
            }}
            error={err("password")}
            autoComplete="new-password"
            hint={
              s.password_set
                ? "Ein Passwort ist gespeichert. Leer lassen, um es beizubehalten."
                : "Kein Passwort gespeichert."
            }
          />
        </div>
        {s.password_set && (
          <label className="check">
            <input
              type="checkbox"
              checked={removePassword}
              onChange={(e) => setRemovePassword(e.target.checked)}
            />
            <span>Gespeichertes Passwort löschen</span>
          </label>
        )}
      </fieldset>
      <fieldset>
        <legend>Ordner</legend>
        <div className="grid grid-2">
          <Field
            label="Eingangsordner"
            value={f.folder}
            onChange={(e) => upd({ folder: e.target.value })}
            error={err("folder")}
            hint="Standard: INBOX"
          />
          <SelectField
            label="Nach dem Abruf"
            value={f.processed_action}
            onChange={(v) => upd({ processed_action: v as Imap["processed_action"] })}
            error={err("processed_action")}
            options={[
              { value: "move", label: "In einen Ordner verschieben (empfohlen)" },
              { value: "delete", label: "Im Postfach löschen" },
            ]}
          />
          {f.processed_action === "move" && (
            <Field
              label="Ordner für abgerufene Nachrichten"
              value={f.processed_folder}
              onChange={(e) => upd({ processed_folder: e.target.value })}
              error={err("processed_folder")}
              hint="Wird bei Bedarf angelegt. Nur Buchstaben ohne Umlaute, Ziffern, Leerzeichen, . _ - /"
            />
          )}
        </div>
        {f.processed_action === "delete" && (
          <Alert kind="warn">
            Beim Löschen bleiben nicht übernommene Anhänge (z. B. ZIP-Dateien) nirgends erhalten. Zu große
            Nachrichten bleiben unverändert im Postfach.
          </Alert>
        )}
      </fieldset>
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}
