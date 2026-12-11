import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction, useOrgUnits, useUserOptions } from "../../api/hooks";
import type { OrgUnit } from "../../api/types";
import { MEMBER_FUNCTIONS, UNIT_TYPES } from "../../components/format";
import { Alert, ErrorAlert, Field, Loading, SelectField, fieldError, useConfirm } from "../../components/ui";
import { LogoSection } from "./LogoSection";

const typeOptions = Object.entries(UNIT_TYPES).map(([value, label]) => ({ value, label }));

export function OrgPage() {
  const units = useOrgUnits();
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState<{ parent: string | null } | null>(null);
  const unit = units.data?.find((u) => u.id === selected);
  const missing = units.data?.filter((u) => u.missing_responsible && u.active) ?? [];

  function Tree({ parent }: { parent: string | null }) {
    const children = (units.data ?? []).filter((u) => u.parent_id === parent);
    if (children.length === 0) return null;
    return (
      <ul className="tree">
        {children.map((u) => (
          <li key={u.id}>
            <div
              className={`tree-item ${selected === u.id ? "selected" : ""}`}
              role="button"
              tabIndex={0}
              onClick={() => {
                setSelected(u.id);
                setCreating(null);
              }}
              onKeyDown={(e) => e.key === "Enter" && setSelected(u.id)}
            >
              <span style={{ flex: 1, opacity: u.active ? 1 : 0.55 }}>{u.name}</span>
              <span className="badge">{UNIT_TYPES[u.type]}</span>
              {u.missing_responsible && u.active && (
                <span className="badge warn" title="Keine verantwortliche Person">
                  !
                </span>
              )}
            </div>
            <Tree parent={u.id} />
          </li>
        ))}
      </ul>
    );
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Organisation</h1>
          <p className="muted">Gesellschaften, Standorte, Einrichtungen, Fachbereiche und Abteilungen.</p>
        </div>
        <button
          className="btn primary"
          onClick={() => {
            setCreating({ parent: null });
            setSelected(null);
          }}
        >
          Neue oberste Einheit
        </button>
      </div>
      {missing.length > 0 && (
        <Alert kind="warn">Ohne verantwortliche Person: {missing.map((u) => u.name).join(", ")}.</Alert>
      )}
      <ErrorAlert error={units.error} />
      <div className="grid" style={{ gridTemplateColumns: "minmax(260px, 380px) 1fr", alignItems: "start" }}>
        <div className="card" style={{ padding: 8 }}>
          {units.isLoading ? <Loading /> : <Tree parent={null} />}
          {units.data?.length === 0 && (
            <p className="muted" style={{ padding: 8 }}>
              Noch keine Einheiten angelegt.
            </p>
          )}
        </div>
        <div>
          {creating && (
            <UnitForm
              key={`new-${creating.parent}`}
              parentId={creating.parent}
              units={units.data ?? []}
              onDone={(id) => {
                setCreating(null);
                setSelected(id);
              }}
            />
          )}
          {unit && !creating && (
            <>
              <UnitForm
                key={unit.id + unit.version}
                unit={unit}
                units={units.data ?? []}
                onDone={setSelected}
              />
              <Members unit={unit} />
              <button className="btn" onClick={() => setCreating({ parent: unit.id })}>
                Untergeordnete Einheit anlegen
              </button>
            </>
          )}
          {!unit && !creating && <p className="muted">Wählen Sie eine Einheit aus.</p>}
        </div>
      </div>
      <LogoSection />
    </>
  );
}

function descendants(units: OrgUnit[], id: string): Set<string> {
  const out = new Set<string>([id]);
  let grew = true;
  while (grew) {
    grew = false;
    for (const u of units)
      if (u.parent_id && out.has(u.parent_id) && !out.has(u.id)) {
        out.add(u.id);
        grew = true;
      }
  }
  return out;
}

const CONTACT_FIELDS = [
  ["street", "Straße und Hausnummer", "text"],
  ["postal_code", "Postleitzahl", "text"],
  ["city", "Ort", "text"],
  ["phone", "Telefon", "tel"],
  ["email", "E-Mail", "email"],
  ["website", "Internetseite (https://…)", "url"],
] as const;

function UnitForm({
  unit,
  parentId,
  units,
  onDone,
}: {
  unit?: OrgUnit;
  parentId?: string | null;
  units: OrgUnit[];
  onDone: (id: string) => void;
}) {
  const people = useUserOptions();
  const [form, setForm] = useState({
    type: unit?.type ?? "einrichtung",
    name: unit?.name ?? "",
    code: unit?.code ?? "",
    parent_id: unit ? (unit.parent_id ?? "") : (parentId ?? ""),
    escalation_target_user_id: unit?.escalation_target_user_id ?? "",
    active: unit?.active ?? true,
    street: unit?.street ?? "",
    postal_code: unit?.postal_code ?? "",
    city: unit?.city ?? "",
    phone: unit?.phone ?? "",
    email: unit?.email ?? "",
    website: unit?.website ?? "",
  });
  const [saved, setSaved] = useState(false);
  const save = useAction(
    (body: object) =>
      unit
        ? api.patch<OrgUnit>(`/admin/org-units/${unit.id}`, body)
        : api.post<OrgUnit>("/admin/org-units", body),
    [["org-units"]],
  );
  const blocked = unit ? descendants(units, unit.id) : new Set<string>();
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      type: form.type,
      name: form.name,
      code: form.code || null,
      parent_id: form.parent_id || null,
      escalation_target_user_id: form.escalation_target_user_id || null,
      ...Object.fromEntries(CONTACT_FIELDS.map(([k]) => [k, form[k].trim() || null])),
      ...(unit ? { version: unit.version, active: form.active } : {}),
    };
    const r = await save.mutateAsync(body).catch(() => null);
    if (r) {
      setSaved(true);
      onDone(r.id);
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>{unit ? unit.name : "Neue Einheit"}</h2>
      {saved && <Alert kind="ok">Gespeichert.</Alert>}
      <ErrorAlert error={save.error} />
      <div className="grid grid-2">
        <SelectField
          label="Typ"
          value={form.type}
          onChange={(v) => setForm({ ...form, type: v })}
          options={typeOptions}
        />
        <Field
          label="Kürzel (optional)"
          value={form.code}
          onChange={(e) => setForm({ ...form, code: e.target.value })}
        />
      </div>
      <Field
        label="Name"
        value={form.name}
        onChange={(e) => setForm({ ...form, name: e.target.value })}
        required
      />
      <SelectField
        label="Übergeordnete Einheit"
        value={form.parent_id}
        onChange={(v) => setForm({ ...form, parent_id: v })}
        options={[
          { value: "", label: "– keine (oberste Ebene) –" },
          ...units.filter((u) => !blocked.has(u.id)).map((u) => ({ value: u.id, label: u.name })),
        ]}
      />
      <SelectField
        label="Eskalationsziel"
        value={form.escalation_target_user_id}
        hint="Person, an die überfällige Aufgaben dieser Einheit eskaliert werden."
        onChange={(v) => setForm({ ...form, escalation_target_user_id: v })}
        options={[
          { value: "", label: "– keines –" },
          ...(people.data ?? []).map((o) => ({ value: o.id, label: o.label })),
        ]}
      />
      <fieldset>
        <legend>Anschrift und Kontakt</legend>
        <p className="hint muted">
          Bei Gesellschaften erscheinen diese Angaben im Kopf des Karriereportals (siehe sys → Einstellungen →
          Karriereportal).
        </p>
        <div className="grid grid-2">
          {CONTACT_FIELDS.map(([k, label, type]) => (
            <Field
              key={k}
              label={label}
              type={type}
              value={form[k]}
              onChange={(e) => setForm({ ...form, [k]: e.target.value })}
              error={fieldError(save.error, k)}
            />
          ))}
        </div>
      </fieldset>
      {unit && (
        <label className="check">
          <input
            type="checkbox"
            checked={form.active}
            onChange={(e) => setForm({ ...form, active: e.target.checked })}
          />
          <span>Aktiv</span>
        </label>
      )}
      <button className="btn primary" type="submit" disabled={!form.name || save.isPending}>
        Speichern
      </button>
    </form>
  );
}

function Members({ unit }: { unit: OrgUnit }) {
  const people = useUserOptions();
  const [userId, setUserId] = useState("");
  const [fn, setFn] = useState("mitarbeiter");
  const { confirm, element } = useConfirm();
  const add = useAction(
    (body: object) => api.post(`/admin/org-units/${unit.id}/members`, body),
    [["org-units"]],
  );
  const remove = useAction(
    (mid: string) => api.del(`/admin/org-units/${unit.id}/members/${mid}`),
    [["org-units"]],
  );
  return (
    <section className="card">
      {element}
      <h3>Personen und Funktionen</h3>
      <ErrorAlert error={add.error ?? remove.error} />
      {unit.members.length === 0 ? (
        <p className="muted">Keine Personen zugeordnet.</p>
      ) : (
        <table>
          <tbody>
            {unit.members.map((m) => (
              <tr key={m.id}>
                <td>{m.user_name}</td>
                <td>{MEMBER_FUNCTIONS[m.function] ?? m.function}</td>
                <td className="actions">
                  <button
                    className="btn small danger"
                    onClick={async () => {
                      if (await confirm(`${m.user_name} aus „${unit.name}“ entfernen?`))
                        await remove.mutateAsync(m.id).catch(() => null);
                    }}
                  >
                    Entfernen
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <form
        className="row"
        style={{ marginTop: 12, alignItems: "flex-end" }}
        onSubmit={async (e) => {
          e.preventDefault();
          if (
            await add.mutateAsync({ user_id: userId, function: fn }).then(
              () => true,
              () => false,
            )
          )
            setUserId("");
        }}
      >
        <div style={{ flex: "2 1 220px" }}>
          <SelectField
            label="Person"
            value={userId}
            onChange={setUserId}
            options={[
              { value: "", label: "Bitte wählen" },
              ...(people.data ?? []).map((o) => ({ value: o.id, label: o.label })),
            ]}
          />
        </div>
        <div style={{ flex: "1 1 160px" }}>
          <SelectField
            label="Funktion"
            value={fn}
            onChange={setFn}
            options={Object.entries(MEMBER_FUNCTIONS).map(([value, label]) => ({ value, label }))}
          />
        </div>
        <div className="field">
          <button className="btn primary" disabled={!userId}>
            Hinzufügen
          </button>
        </div>
      </form>
    </section>
  );
}
