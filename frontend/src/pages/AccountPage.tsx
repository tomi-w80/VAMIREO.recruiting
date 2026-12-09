import { useState, type FormEvent } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert, ErrorAlert, Field } from "../components/ui";
import { MfaSetup, PasswordForm } from "./LoginPage";

export function AccountPage() {
  const { me, refresh } = useAuth();
  const [setupOpen, setSetupOpen] = useState(false);
  const [code, setCode] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [done, setDone] = useState<string | null>(null);
  if (!me) return null;
  const u = me.user;

  async function disable(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/auth/mfa/disable", { code });
      setDone("Die Zwei-Faktor-Anmeldung wurde deaktiviert.");
      setCode("");
      await refresh();
    } catch (err) {
      setError(err);
    }
  }

  return (
    <>
      <div className="page-head">
        <h1>Mein Konto</h1>
      </div>
      <section className="card">
        <h2>Profil</h2>
        <dl className="facts">
          <dt>Name</dt>
          <dd>{u.display_name}</dd>
          <dt>Benutzername</dt>
          <dd>{u.username}</dd>
          <dt>E-Mail</dt>
          <dd>{u.email ?? "–"}</dd>
          <dt>Kontotyp</dt>
          <dd>{u.account_type === "ldap" ? "Unternehmenskonto (Active Directory)" : "Lokales Konto"}</dd>
        </dl>
        {u.account_type === "ldap" && (
          <p className="muted" style={{ marginTop: 12 }}>
            Name und E-Mail-Adresse werden aus dem Verzeichnisdienst übernommen.
          </p>
        )}
      </section>

      {u.account_type === "local" && (
        <section className="card">
          <h2>Passwort ändern</h2>
          <PasswordForm onDone={() => undefined} />
        </section>
      )}

      <section className="card">
        <h2>Zwei-Faktor-Anmeldung</h2>
        {done && <Alert kind="ok">{done}</Alert>}
        {u.mfa_enabled ? (
          <>
            <p>
              <span className="badge ok">Aktiv</span>
            </p>
            <ErrorAlert error={error} />
            <form onSubmit={disable}>
              <Field
                label="Code zum Deaktivieren"
                inputMode="numeric"
                autoComplete="one-time-code"
                value={code}
                onChange={(e) => setCode(e.target.value)}
              />
              <button className="btn danger" type="submit" disabled={code.length < 6}>
                Deaktivieren
              </button>
            </form>
          </>
        ) : setupOpen ? (
          <MfaSetup
            embedded
            onDone={() => {
              setSetupOpen(false);
              void refresh();
            }}
          />
        ) : (
          <>
            <p className="muted">
              Nicht eingerichtet. Wir empfehlen die Zwei-Faktor-Anmeldung für alle Konten.
            </p>
            <button className="btn primary" onClick={() => setSetupOpen(true)}>
              Einrichten
            </button>
          </>
        )}
      </section>
    </>
  );
}
