import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../../api/client";
import type { AssignmentTargets } from "../../../api/types";
import { Dialog, ErrorAlert, Field, Loading, TextArea, fieldError } from "../../../components/ui";
import { UNIT_TYPES } from "../../../components/format";
import { PersonChip } from "./PersonChip";

/** Weiterleitung an Fachbereiche und/oder Personen (T05, T11; WF-03). */
export function AssignDialog({
  applicationId,
  version,
  onClose,
  onDone,
}: {
  applicationId: string;
  version: number;
  onClose: () => void;
  onDone: () => void;
}) {
  const targets = useQuery({
    queryKey: ["assignment-targets"],
    queryFn: () => api.get<AssignmentTargets>("/lookups/assignment-targets"),
    staleTime: 60_000,
  });
  const [units, setUnits] = useState<Set<string>>(new Set());
  const [people, setPeople] = useState<Set<string>>(new Set());
  const [filter, setFilter] = useState("");
  const [due, setDue] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const toggle = (set: Set<string>, id: string, apply: (s: Set<string>) => void) => {
    const next = new Set(set);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    apply(next);
  };
  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/applications/${applicationId}/assignments`, {
        expected_version: version,
        targets: [
          ...[...units].map((id) => ({ org_unit_id: id })),
          ...[...people].map((id) => ({ user_id: id })),
        ],
        due_date: due || null,
        note: note.trim() || null,
      });
      onDone();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  const f = filter.trim().toLowerCase();
  const unitList = (targets.data?.units ?? []).filter((u) => !f || u.name.toLowerCase().includes(f));
  const peopleList = (targets.data?.people ?? []).filter((p) => !f || p.label.toLowerCase().includes(f));
  return (
    <Dialog
      open
      title="Weiterleiten"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" onClick={submit} disabled={busy || units.size + people.size === 0}>
            Weiterleiten ({units.size + people.size})
          </button>
        </>
      }
    >
      <ErrorAlert error={error} />
      <Field label="Suche" type="search" value={filter} onChange={(e) => setFilter(e.target.value)} />
      {targets.isLoading ? (
        <Loading />
      ) : (
        <div className="grid grid-2">
          <fieldset className="subform pick-list">
            <legend>Organisationseinheiten</legend>
            {unitList.length === 0 && <p className="muted">Keine Treffer.</p>}
            {unitList.map((u) => (
              <label key={u.id} className="check">
                <input
                  type="checkbox"
                  checked={units.has(u.id)}
                  onChange={() => toggle(units, u.id, setUnits)}
                />
                <span>
                  {u.name} <span className="muted">({UNIT_TYPES[u.type] ?? u.type})</span>
                </span>
              </label>
            ))}
          </fieldset>
          <fieldset className="subform pick-list">
            <legend>Personen</legend>
            {peopleList.length === 0 && <p className="muted">Keine Treffer.</p>}
            {peopleList.map((p) => (
              <label key={p.id} className="check">
                <input
                  type="checkbox"
                  checked={people.has(p.id)}
                  onChange={() => toggle(people, p.id, setPeople)}
                />
                <PersonChip person={p} size={24} />
              </label>
            ))}
          </fieldset>
        </div>
      )}
      {fieldError(error, "targets") && <p className="error">{fieldError(error, "targets")}</p>}
      <Field
        label="Rückmeldung bis (optional)"
        type="date"
        value={due}
        onChange={(e) => setDue(e.target.value)}
        hint="Ohne Angabe gilt die konfigurierte Frist für die Sichtung."
        error={fieldError(error, "due_date")}
      />
      <TextArea label="Hinweis an die Empfänger (intern)" maxLength={2000} value={note} onChange={setNote} />
    </Dialog>
  );
}
