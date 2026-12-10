import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { TaskRule } from "../../api/types";
import { Alert, ErrorAlert, Loading } from "../../components/ui";

/** Bearbeitungsfristen und dreistufige Eskalation je Aufgabenart (AK-01). */
export function TaskRulesPage() {
  const q = useQuery({
    queryKey: ["task-rules"],
    queryFn: () => api.get<TaskRule[]>("/admin/workflow/task-rules"),
  });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Fristen und Eskalation</h1>
          <p className="muted">
            Angaben in Werktagen (ohne Wochenenden und Feiertage). Stufe 1 erinnert die zuständige Person,
            Stufe 2 zusätzlich die Personalabteilung, Stufe 3 die hinterlegte Eskalationsstelle der
            Organisationseinheit.
          </p>
        </div>
      </div>
      <RulesForm key={q.dataUpdatedAt} rules={q.data} />
    </>
  );
}

function RulesForm({ rules }: { rules: TaskRule[] }) {
  const [rows, setRows] = useState(rules);
  const [saved, setSaved] = useState(false);
  const save = useAction((body: TaskRule[]) => api.put("/admin/workflow/task-rules", body), [["task-rules"]]);
  const set = (i: number, patch: Partial<TaskRule>) => {
    setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
    setSaved(false);
  };
  const num = (i: number, k: keyof TaskRule, label: string, r: TaskRule) => (
    <td>
      <label className="sr-only" htmlFor={`${r.task_type}-${k}`}>
        {label} für {r.label}
      </label>
      <input
        id={`${r.task_type}-${k}`}
        type="number"
        min={k === "deadline_business_days" ? 0 : 1}
        max={120}
        className="num"
        value={r[k] as number}
        onChange={(e) => set(i, { [k]: Number(e.target.value) })}
      />
    </td>
  );
  return (
    <form
      className="card"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate(rows, { onSuccess: () => setSaved(true) });
      }}
    >
      {saved && (
        <Alert kind="ok">Gespeichert. Die Regeln gelten für künftige Fristen und Eskalationen.</Alert>
      )}
      <ErrorAlert error={save.error} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Aufgabe</th>
              <th>Frist</th>
              <th>Stufe 1 nach</th>
              <th>Stufe 2 nach</th>
              <th>Stufe 3 nach</th>
              <th>Eskalation aktiv</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.task_type}>
                <th scope="row">{r.label}</th>
                {num(i, "deadline_business_days", "Frist", r)}
                {num(i, "level1_business_days", "Stufe 1", r)}
                {num(i, "level2_business_days", "Stufe 2", r)}
                {num(i, "level3_business_days", "Stufe 3", r)}
                <td>
                  <input
                    type="checkbox"
                    aria-label={`Eskalation aktiv für ${r.label}`}
                    checked={r.escalation_active}
                    onChange={(e) => set(i, { escalation_active: e.target.checked })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Die Stufen zählen in Werktagen ab Anlage der Aufgabe und müssen aufsteigend sein.
      </p>
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Speichern
      </button>
    </form>
  );
}
