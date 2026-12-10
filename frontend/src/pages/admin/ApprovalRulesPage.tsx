import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { ApprovalRuleItem, ApprovalRulesData } from "../../api/types";
import { UNIT_TYPES } from "../../components/format";
import {
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  TextArea,
  fieldError,
  useConfirm,
} from "../../components/ui";

type Form = {
  name: string;
  approver_role_id: string;
  org_unit_id: string;
  required: boolean;
  active: boolean;
  description: string;
};

const EMPTY: Form = {
  name: "",
  approver_role_id: "",
  org_unit_id: "",
  required: true,
  active: true,
  description: "",
};

/** Beteiligungs- und Freigaberegeln (BET-01): wer vor der Zusage zu beteiligen ist. */
export function ApprovalRulesPage() {
  const data = useQuery({
    queryKey: ["approval-rules"],
    queryFn: () => api.get<ApprovalRulesData>("/admin/approval-rules"),
  });
  const [editing, setEditing] = useState<ApprovalRuleItem | "new" | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const save = useAction(() => {
    const body = { ...form, org_unit_id: form.org_unit_id || null, trigger_transition: "T21" };
    return editing && editing !== "new"
      ? api.put(`/admin/approval-rules/${editing.id}`, { ...body, expected_version: editing.version })
      : api.post("/admin/approval-rules", body);
  }, [["approval-rules"]]);
  const remove = useAction((id: string) => api.del(`/admin/approval-rules/${id}`), [["approval-rules"]]);
  const { confirm, element } = useConfirm();
  const d = data.data;
  const open = (r: ApprovalRuleItem | "new") => {
    save.reset();
    setForm(
      r === "new"
        ? { ...EMPTY, approver_role_id: d?.roles[0]?.id ?? "" }
        : {
            name: r.name,
            approver_role_id: r.approver_role_id,
            org_unit_id: r.org_unit_id ?? "",
            required: r.required,
            active: r.active,
            description: r.description,
          },
    );
    setEditing(r);
  };
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Beteiligung und Freigaben</h1>
          <p className="muted">
            Regeln legen fest, welche Rolle (z. B. Betriebsrat, Schwerbehindertenvertretung, Geschäftsführung)
            vor der Zusage zu beteiligen ist. Die Anfrage entsteht, sobald die Entscheidungsfindung beginnt.
            Personen der Rolle mit dem Geltungsbereich „Beteiligung“ sehen die Bewerbung nur, solange ihre
            Anfrage offen ist. Erforderliche Freigaben müssen vor der Zusage erteilt sein.
          </p>
        </div>
        <button className="btn primary" onClick={() => open("new")} disabled={!d?.roles.length}>
          Regel anlegen
        </button>
      </div>
      <ErrorAlert error={data.error ?? remove.error} />
      {d && d.roles.length === 0 && (
        <p className="muted">
          Es gibt noch keine Rolle mit dem Recht „Beteiligungs- und Freigabeanfragen entscheiden“.
        </p>
      )}
      {data.isLoading ? (
        <Loading />
      ) : (
        <div className="card">
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Beteiligungsregeln">
            <table>
              <thead>
                <tr>
                  <th>Bezeichnung</th>
                  <th>Beteiligte Rolle</th>
                  <th>Gilt für</th>
                  <th>Art</th>
                  <th>Status</th>
                  <th>
                    <span className="sr-only">Aktionen</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {d?.rules.map((r) => (
                  <tr key={r.id}>
                    <td>
                      {r.name}
                      {r.description && <div className="muted">{r.description}</div>}
                    </td>
                    <td>{r.approver_role_name}</td>
                    <td>{r.org_unit_name ?? "Gesamte Organisation"}</td>
                    <td>{r.required ? "Erforderlich vor der Zusage" : "Zur Kenntnis (optional)"}</td>
                    <td>
                      <span className={`badge ${r.active ? "ok" : ""}`}>
                        {r.active ? "Aktiv" : "Inaktiv"}
                      </span>
                      {r.open_requests > 0 && (
                        <div className="muted">{r.open_requests} offene Anfrage(n)</div>
                      )}
                    </td>
                    <td>
                      <div className="row">
                        <button
                          className="btn small"
                          onClick={() => open(r)}
                          aria-label={`${r.name} bearbeiten`}
                        >
                          Bearbeiten
                        </button>
                        <button
                          className="btn small"
                          aria-label={`${r.name} löschen`}
                          onClick={async () => {
                            if (await confirm(`Regel „${r.name}“ löschen?`)) remove.mutate(r.id);
                          }}
                        >
                          Löschen
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {d?.rules.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Keine Regeln angelegt – es werden keine Beteiligungen angefragt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {element}
      {editing && d && (
        <Dialog
          open
          title={editing === "new" ? "Regel anlegen" : "Regel bearbeiten"}
          onClose={() => setEditing(null)}
          footer={
            <>
              <button className="btn" onClick={() => setEditing(null)}>
                Abbrechen
              </button>
              <button
                className="btn primary"
                type="submit"
                form="approval-rule-form"
                disabled={save.isPending}
              >
                Speichern
              </button>
            </>
          }
        >
          <form
            id="approval-rule-form"
            onSubmit={async (e) => {
              e.preventDefault();
              await save.mutateAsync(undefined).then(
                () => setEditing(null),
                () => undefined,
              );
            }}
          >
            <ErrorAlert error={save.error} />
            <Field
              label="Bezeichnung"
              required
              maxLength={200}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              error={fieldError(save.error, "name")}
              hint="z. B. „Anhörung Betriebsrat“"
            />
            <SelectField
              label="Beteiligte Rolle"
              required
              value={form.approver_role_id}
              onChange={(v) => setForm({ ...form, approver_role_id: v })}
              options={d.roles.map((r) => ({ value: r.id, label: r.name }))}
              hint="Nur Rollen mit dem Recht, Freigaben zu entscheiden"
            />
            <SelectField
              label="Gilt für"
              value={form.org_unit_id}
              onChange={(v) => setForm({ ...form, org_unit_id: v })}
              options={[
                { value: "", label: "Gesamte Organisation" },
                ...d.units.map((u) => ({
                  value: u.id,
                  label: `${u.name} (${UNIT_TYPES[u.type] ?? u.type})`,
                })),
              ]}
              hint="Gilt auch für alle untergeordneten Einheiten"
            />
            <label className="check">
              <input
                type="checkbox"
                checked={form.required}
                onChange={(e) => setForm({ ...form, required: e.target.checked })}
              />
              <span>Erforderlich: Zusage erst nach erteilter Freigabe</span>
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={form.active}
                onChange={(e) => setForm({ ...form, active: e.target.checked })}
              />
              <span>Aktiv</span>
            </label>
            <TextArea
              label="Beschreibung (optional)"
              value={form.description}
              onChange={(v) => setForm({ ...form, description: v })}
              maxLength={1000}
            />
          </form>
        </Dialog>
      )}
    </>
  );
}
