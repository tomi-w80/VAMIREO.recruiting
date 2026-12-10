import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { RetentionRule } from "../../api/types";
import { formatDateTime } from "../../components/format";
import { Alert, ErrorAlert, Field, Loading, fieldError } from "../../components/ui";

function RuleRow({ rule }: { rule: RetentionRule }) {
  const [months, setMonths] = useState(String(rule.months));
  const [description, setDescription] = useState(rule.description);
  const [saved, setSaved] = useState(false);
  const save = useAction(
    () =>
      api.put(`/admin/retention-rules/${rule.closure_type}`, {
        months: Number(months),
        description,
        expected_version: rule.version,
      }),
    [["retention-rules"]],
  );
  const changed = Number(months) !== rule.months || description !== rule.description;
  return (
    <form
      className="card"
      onSubmit={async (e) => {
        e.preventDefault();
        setSaved(false);
        await save.mutateAsync(undefined).then(
          () => setSaved(true),
          () => undefined,
        );
      }}
    >
      <h2>{rule.label}</h2>
      <ErrorAlert error={save.error} />
      {saved && <Alert kind="ok">Gespeichert.</Alert>}
      <div className="row">
        <Field
          label="Frist in Monaten"
          type="number"
          min={1}
          max={120}
          required
          value={months}
          onChange={(e) => setMonths(e.target.value)}
          error={fieldError(save.error, "months")}
        />
        <div style={{ flex: "3 1 320px" }}>
          <Field
            label="Beschreibung"
            value={description}
            maxLength={500}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>
      </div>
      <div className="row space-between">
        <span className="muted">Zuletzt geändert {formatDateTime(rule.updated_at)}</span>
        <button className="btn primary" type="submit" disabled={!changed || save.isPending}>
          Speichern
        </button>
      </div>
    </form>
  );
}

/** Aufbewahrungsregeln (DS-01). Änderungen gelten für künftige Abschlüsse. */
export function RetentionRulesPage() {
  const rules = useQuery({
    queryKey: ["retention-rules"],
    queryFn: () => api.get<RetentionRule[]>("/admin/retention-rules"),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Aufbewahrung und Löschung</h1>
          <p className="muted">
            Fristen ab Abschluss des Verfahrens (bei Einstellung ab Eintritt). Eine Änderung gilt für
            Verfahren, die danach abgeschlossen werden; bereits festgelegte Löschdaten bleiben unverändert.
            Die Löschroutine läuft täglich um 02:17 Uhr.
          </p>
        </div>
      </div>
      <ErrorAlert error={rules.error} />
      {rules.isLoading ? (
        <Loading />
      ) : (
        rules.data?.map((r) => <RuleRow key={`${r.closure_type}-${r.version}`} rule={r} />)
      )}
    </>
  );
}
