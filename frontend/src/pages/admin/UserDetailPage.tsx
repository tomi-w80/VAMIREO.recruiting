import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction, useOrgUnits, useRoles, useUserOptions } from "../../api/hooks";
import type { UserDetail } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { MEMBER_FUNCTIONS, SCOPE_LABELS, formatDate, formatDateTime } from "../../components/format";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  fieldError,
  useConfirm,
} from "../../components/ui";

export function UserDetailPage() {
  const { id } = useParams();
  const { me, can } = useAuth();
  const key = ["user", id ?? ""];
  const user = useQuery({ queryKey: key, queryFn: () => api.get<UserDetail>(`/admin/users/${id}`) });
  const { confirm, element: confirmDialog } = useConfirm();
  const [message, setMessage] = useState<string | null>(null);
  const [roleOpen, setRoleOpen] = useState(false);
  const [deputyOpen, setDeputyOpen] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);

  const patch = useAction((body: object) => api.patch(`/admin/users/${id}`, body), [key, ["users"]]);
  const revoke = useAction((aid: string) => api.del(`/admin/users/${id}/roles/${aid}`), [key, ["users"]]);
  const removeDeputy = useAction((did: string) => api.del(`/admin/users/${id}/deputies/${did}`), [key]);
  const mfaReset = useAction(() => api.post(`/admin/users/${id}/mfa-reset`), [key]);

  if (user.isLoading) return <Loading />;
  if (!user.data) return <ErrorAlert error={user.error} />;
  const u = user.data;
  const self = me?.user.id === u.id;
  const activeAssignments = u.assignments.filter((a) => !a.revoked_at);
  const err = patch.error ?? revoke.error ?? removeDeputy.error ?? mfaReset.error;

  async function toggleActive() {
    const text = u.is_active
      ? "Konto deaktivieren? Bestehende Sitzungen werden sofort beendet – auch bei Unternehmenskonten."
      : "Konto wieder aktivieren?";
    if (!(await confirm(text))) return;
    await patch.mutateAsync({ version: u.version, is_active: !u.is_active }).catch(() => null);
  }

  return (
    <>
      {confirmDialog}
      <p>
        <Link to="/admin/benutzer">← Benutzerliste</Link>
      </p>
      <div className="page-head">
        <div>
          <h1>
            {u.first_name} {u.last_name}
          </h1>
          <p className="muted">
            {u.username} · {u.account_type === "ldap" ? "Unternehmenskonto (Verzeichnis)" : "Lokales Konto"} ·{" "}
            {u.is_active ? (
              <span className="badge ok">Aktiv</span>
            ) : (
              <span className="badge err">Deaktiviert</span>
            )}
          </p>
        </div>
        {!self && (
          <button className={`btn ${u.is_active ? "danger" : ""}`} onClick={() => void toggleActive()}>
            {u.is_active ? "Deaktivieren" : "Aktivieren"}
          </button>
        )}
      </div>
      {message && <Alert kind="ok">{message}</Alert>}
      <ErrorAlert error={err} />

      <div className="grid grid-2">
        <section className="card">
          <h2>Konto</h2>
          {u.account_type === "local" ? (
            <ProfileForm user={u} onSaved={() => setMessage("Gespeichert.")} queryKey={key} />
          ) : (
            <dl className="facts">
              <dt>E-Mail</dt>
              <dd>{u.email ?? "–"}</dd>
              <dt>Verzeichnis-DN</dt>
              <dd className="mono" style={{ wordBreak: "break-all" }}>
                {u.directory_dn ?? "–"}
              </dd>
              <dt>Letzter Abgleich</dt>
              <dd>{formatDateTime(u.ldap_last_sync_at)}</dd>
            </dl>
          )}
        </section>
        <section className="card">
          <h2>Sicherheit</h2>
          <dl className="facts">
            <dt>Angelegt</dt>
            <dd>{formatDateTime(u.created_at)}</dd>
            <dt>Letzte Anmeldung</dt>
            <dd>{formatDateTime(u.last_login_at)}</dd>
            <dt>Zwei-Faktor</dt>
            <dd>
              {u.mfa_enabled ? (
                <span className="badge ok">Aktiv</span>
              ) : (
                <span className="badge">Nicht eingerichtet</span>
              )}
            </dd>
            {u.locked_until && (
              <>
                <dt>Gesperrt bis</dt>
                <dd>{formatDateTime(u.locked_until)}</dd>
              </>
            )}
          </dl>
          <div className="row" style={{ marginTop: 16 }}>
            {u.account_type === "local" && !self && (
              <button className="btn small" onClick={() => setPwOpen(true)}>
                Passwort zurücksetzen
              </button>
            )}
            {u.mfa_enabled && !self && (
              <button
                className="btn small"
                onClick={async () => {
                  if (
                    await confirm("Zwei-Faktor-Anmeldung zurücksetzen? Die Person muss sie neu einrichten.")
                  )
                    await mfaReset.mutateAsync(undefined).then(
                      () => setMessage("Zwei-Faktor-Anmeldung zurückgesetzt."),
                      () => null,
                    );
                }}
              >
                Zwei-Faktor zurücksetzen
              </button>
            )}
          </div>
        </section>
      </div>

      <section className="card">
        <div className="page-head">
          <h2>Rollen</h2>
          {can("system.roles.manage") && !self && (
            <button className="btn primary small" onClick={() => setRoleOpen(true)}>
              Rolle zuweisen
            </button>
          )}
        </div>
        {self && <p className="muted">Eigene Rollen können nicht selbst geändert werden.</p>}
        {activeAssignments.length === 0 ? (
          <p className="muted">Keine Rollen zugewiesen – das Konto hat keine Rechte.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Rolle</th>
                  <th>Geltungsbereich</th>
                  <th>Gültig bis</th>
                  <th>Begründung</th>
                  <th>Vergeben am</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {activeAssignments.map((a) => (
                  <tr key={a.id}>
                    <td>
                      {a.role_name}
                      {a.admin_rights_ineffective && (
                        <div className="muted">
                          Administrationsrechte wirken nicht: Domänenkonto. Bitte ein lokales Konto verwenden.
                        </div>
                      )}
                    </td>
                    <td>
                      <ScopeLabel scope={a.scope_type} unitId={a.scope_org_unit_id} />
                    </td>
                    <td>{a.valid_until ? formatDate(a.valid_until) : "unbefristet"}</td>
                    <td>{a.reason ?? "–"}</td>
                    <td>{formatDateTime(a.granted_at)}</td>
                    <td className="actions">
                      {can("system.roles.manage") && !self && (
                        <button
                          className="btn small danger"
                          onClick={async () => {
                            if (
                              await confirm(`Rolle „${a.role_name}“ entziehen? Die Rechte entfallen sofort.`)
                            )
                              await revoke.mutateAsync(a.id).catch(() => null);
                          }}
                        >
                          Entziehen
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="grid grid-2">
        <section className="card">
          <div className="page-head">
            <h2>Stellvertretungen</h2>
            <button className="btn small" onClick={() => setDeputyOpen(true)}>
              Hinzufügen
            </button>
          </div>
          <p className="muted">Wer diese Person im Zeitraum vertritt, sieht deren zugewiesene Bewerbungen.</p>
          {u.deputies.length === 0 ? (
            <p className="muted">Keine Stellvertretung eingetragen.</p>
          ) : (
            <ul>
              {u.deputies.map((d) => (
                <li key={d.id}>
                  {d.deputy_name}: {formatDate(d.valid_from)} – {formatDate(d.valid_to)}{" "}
                  <button
                    className="btn link"
                    onClick={() => void removeDeputy.mutateAsync(d.id).catch(() => null)}
                  >
                    entfernen
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="card">
          <h2>Organisationszugehörigkeit</h2>
          {u.memberships.length === 0 ? (
            <p className="muted">Keiner Organisationseinheit zugeordnet.</p>
          ) : (
            <ul>
              {u.memberships.map((m) => (
                <li key={m.id}>
                  {m.org_unit_name} – {MEMBER_FUNCTIONS[m.function] ?? m.function}
                </li>
              ))}
            </ul>
          )}
          {can("system.org.manage") && <Link to="/admin/organisation">Organisation bearbeiten</Link>}
        </section>
      </div>

      <AssignRoleDialog open={roleOpen} onClose={() => setRoleOpen(false)} userId={u.id} queryKey={key} />
      <DeputyDialog open={deputyOpen} onClose={() => setDeputyOpen(false)} userId={u.id} queryKey={key} />
      <PasswordResetDialog
        open={pwOpen}
        onClose={() => setPwOpen(false)}
        userId={u.id}
        onDone={() =>
          setMessage("Passwort zurückgesetzt. Bei der nächsten Anmeldung muss es geändert werden.")
        }
      />
    </>
  );
}

function ScopeLabel({ scope, unitId }: { scope: string; unitId: string | null }) {
  const units = useOrgUnits(scope === "org_unit");
  const unit = units.data?.find((x) => x.id === unitId);
  return (
    <>
      {SCOPE_LABELS[scope] ?? scope}
      {unit && <>: {unit.name}</>}
    </>
  );
}

function ProfileForm({
  user,
  onSaved,
  queryKey,
}: {
  user: UserDetail;
  onSaved: () => void;
  queryKey: string[];
}) {
  const [form, setForm] = useState({
    first_name: user.first_name,
    last_name: user.last_name,
    email: user.email ?? "",
  });
  const save = useAction((body: object) => api.patch(`/admin/users/${user.id}`, body), [queryKey, ["users"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    await save
      .mutateAsync({ version: user.version, ...form, email: form.email || null })
      .then(onSaved, () => null);
  }
  return (
    <form onSubmit={submit}>
      <ErrorAlert error={save.error} />
      <div className="grid grid-2">
        <Field
          label="Vorname"
          value={form.first_name}
          onChange={(e) => setForm({ ...form, first_name: e.target.value })}
        />
        <Field
          label="Nachname"
          value={form.last_name}
          onChange={(e) => setForm({ ...form, last_name: e.target.value })}
        />
      </div>
      <Field
        label="E-Mail"
        type="email"
        value={form.email}
        onChange={(e) => setForm({ ...form, email: e.target.value })}
        error={fieldError(save.error, "email")}
      />
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}

function AssignRoleDialog(props: { open: boolean; onClose: () => void; userId: string; queryKey: string[] }) {
  const roles = useRoles(props.open);
  const units = useOrgUnits(props.open);
  const [form, setForm] = useState({
    role_id: "",
    scope_type: "org_unit",
    org_unit_id: "",
    valid_until: "",
    reason: "",
  });
  const assign = useAction(
    (body: object) => api.post(`/admin/users/${props.userId}/roles`, body),
    [props.queryKey, ["users"], ["roles"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const ok = await assign
      .mutateAsync({
        role_id: form.role_id,
        scope_type: form.scope_type,
        org_unit_id: form.scope_type === "org_unit" ? form.org_unit_id || null : null,
        valid_until: form.valid_until || null,
        reason: form.reason || null,
      })
      .then(
        () => true,
        () => false,
      );
    if (ok) {
      setForm({ role_id: "", scope_type: "org_unit", org_unit_id: "", valid_until: "", reason: "" });
      props.onClose();
    }
  }
  return (
    <Dialog open={props.open} title="Rolle zuweisen" onClose={props.onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={assign.error} />
        <SelectField
          label="Rolle"
          value={form.role_id}
          required
          error={fieldError(assign.error, "role_id")}
          onChange={(v) => setForm({ ...form, role_id: v })}
          options={[
            { value: "", label: "Bitte wählen" },
            ...(roles.data ?? []).map((r) => ({ value: r.id, label: r.name })),
          ]}
        />
        <SelectField
          label="Geltungsbereich"
          value={form.scope_type}
          onChange={(v) => setForm({ ...form, scope_type: v })}
          hint="Systemrechte (Administration) gelten unabhängig vom Geltungsbereich. „Beteiligung“: Zugriff nur, solange eine Beteiligungsanfrage an diese Rolle offen ist."
          options={["org_unit", "assigned", "participation", "global"].map((s) => ({
            value: s,
            label: SCOPE_LABELS[s] ?? s,
          }))}
        />
        {form.scope_type === "org_unit" && (
          <SelectField
            label="Organisationseinheit"
            value={form.org_unit_id}
            required
            error={fieldError(assign.error, "org_unit_id")}
            onChange={(v) => setForm({ ...form, org_unit_id: v })}
            options={[
              { value: "", label: "Bitte wählen" },
              ...(units.data ?? []).map((x) => ({ value: x.id, label: x.name })),
            ]}
          />
        )}
        <Field
          label="Gültig bis (optional)"
          type="date"
          value={form.valid_until}
          onChange={(e) => setForm({ ...form, valid_until: e.target.value })}
          error={fieldError(assign.error, "valid_until")}
        />
        <Field
          label="Begründung"
          value={form.reason}
          onChange={(e) => setForm({ ...form, reason: e.target.value })}
          hint="Pflicht bei Rollen mit Zugriff auf Bewerberdaten."
          error={fieldError(assign.error, "reason")}
        />
        <div className="row end">
          <button type="button" className="btn" onClick={props.onClose}>
            Abbrechen
          </button>
          <button type="submit" className="btn primary" disabled={!form.role_id || assign.isPending}>
            Zuweisen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function DeputyDialog(props: { open: boolean; onClose: () => void; userId: string; queryKey: string[] }) {
  const options = useUserOptions();
  const [form, setForm] = useState({ deputy_user_id: "", valid_from: "", valid_to: "" });
  const add = useAction(
    (body: object) => api.post(`/admin/users/${props.userId}/deputies`, body),
    [props.queryKey],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await add.mutateAsync(form).then(
        () => true,
        () => false,
      )
    )
      props.onClose();
  }
  return (
    <Dialog open={props.open} title="Stellvertretung hinzufügen" onClose={props.onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={add.error} />
        <SelectField
          label="Vertretende Person"
          value={form.deputy_user_id}
          required
          onChange={(v) => setForm({ ...form, deputy_user_id: v })}
          options={[
            { value: "", label: "Bitte wählen" },
            ...(options.data ?? [])
              .filter((o) => o.id !== props.userId)
              .map((o) => ({ value: o.id, label: o.label })),
          ]}
        />
        <div className="grid grid-2">
          <Field
            label="Von"
            type="date"
            value={form.valid_from}
            onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
            required
          />
          <Field
            label="Bis"
            type="date"
            value={form.valid_to}
            onChange={(e) => setForm({ ...form, valid_to: e.target.value })}
            required
          />
        </div>
        <div className="row end">
          <button type="button" className="btn" onClick={props.onClose}>
            Abbrechen
          </button>
          <button
            type="submit"
            className="btn primary"
            disabled={!form.deputy_user_id || !form.valid_from || !form.valid_to}
          >
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function PasswordResetDialog(props: {
  open: boolean;
  onClose: () => void;
  userId: string;
  onDone: () => void;
}) {
  const [password, setPassword] = useState("");
  const reset = useAction(
    (pw: string) => api.post(`/admin/users/${props.userId}/password-reset`, { password: pw }),
    [],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await reset.mutateAsync(password).then(
        () => true,
        () => false,
      )
    ) {
      setPassword("");
      props.onDone();
      props.onClose();
    }
  }
  return (
    <Dialog open={props.open} title="Passwort zurücksetzen" onClose={props.onClose}>
      <form onSubmit={submit}>
        <p className="muted">
          Bestehende Sitzungen werden beendet. Das Passwort muss bei der nächsten Anmeldung geändert werden.
        </p>
        <ErrorAlert error={reset.error} />
        <Field
          label="Neues Startpasswort"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          hint="Mindestens 12 Zeichen."
          required
        />
        <div className="row end">
          <button type="button" className="btn" onClick={props.onClose}>
            Abbrechen
          </button>
          <button type="submit" className="btn primary" disabled={!password}>
            Zurücksetzen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
