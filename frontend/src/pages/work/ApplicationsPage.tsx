import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { RUBRICS } from "../../api/rubrics";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { ApplicationSummary, SavedFilter } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { SOURCES, STATUS_LABELS, formatDateTime, unitLabel } from "../../components/format";
import { ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { KanbanBoard } from "./KanbanBoard";

const FILTER_KEYS = ["status", "q", "org_unit_id", "rubric", "responsible", "overdue", "view"] as const;

export function ApplicationsPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") === "tafel" ? "tafel" : "liste";
  const [filterName, setFilterName] = useState("");
  const units = useUnitOptions();
  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };
  const query = new URLSearchParams();
  for (const k of FILTER_KEYS) {
    const v = params.get(k);
    if (v && k !== "view") query.set(k, v);
  }
  // Abgeschlossene Bewerbungen nur bei ausdrücklicher Statusauswahl (Tafel zeigt aktive Bewerbungen).
  if (!query.get("status")) query.set("include_closed", view === "liste" ? "true" : "false");
  const apps = useQuery({
    queryKey: ["applications", query.toString()],
    queryFn: () => api.get<ApplicationSummary[]>(`/applications?${query}`),
  });
  const saved = useQuery({
    queryKey: ["saved-filters"],
    queryFn: () => api.get<SavedFilter[]>("/saved-filters"),
  });
  const save = useAction(
    (name: string) =>
      api.post("/saved-filters", {
        name,
        query: Object.fromEntries(FILTER_KEYS.filter((k) => params.get(k)).map((k) => [k, params.get(k)])),
      }),
    [["saved-filters"]],
  );
  const remove = useAction((id: string) => api.del(`/saved-filters/${id}`), [["saved-filters"]]);
  const refresh = () => qc.invalidateQueries({ queryKey: ["applications"] });

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Bewerbungen</h1>
          <p className="muted">Bewerbungen in Ihrem Zuständigkeitsbereich.</p>
        </div>
        {can("application.create_manual") && (
          <Link className="btn primary" to="/bewerbungen/erfassen">
            Bewerbung erfassen
          </Link>
        )}
      </div>
      <div className="card">
        <div className="filter-bar">
          <Field
            label="Suche"
            type="search"
            placeholder="Nummer, Name oder Stelle"
            value={params.get("q") ?? ""}
            onChange={(e) => setParam("q", e.target.value)}
          />
          <SelectField
            label="Status"
            value={params.get("status") ?? ""}
            onChange={(v) => setParam("status", v)}
            options={[
              { value: "", label: view === "liste" ? "Alle" : "Alle aktiven" },
              ...Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label })),
            ]}
          />
          <SelectField
            label="Organisationseinheit"
            value={params.get("org_unit_id") ?? ""}
            onChange={(v) => setParam("org_unit_id", v)}
            options={[
              { value: "", label: "Alle" },
              ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
            ]}
          />
          <SelectField
            label="Rubrik"
            value={params.get("rubric") ?? ""}
            onChange={(v) => setParam("rubric", v)}
            options={[
              { value: "", label: "Alle" },
              ...Object.entries(RUBRICS).map(([value, label]) => ({ value, label })),
              { value: "keine", label: "Ohne Rubrik" },
            ]}
          />
          <div className="field">
            <span className="label">Weitere Filter</span>
            <label className="check">
              <input
                type="checkbox"
                checked={params.get("responsible") === "me"}
                onChange={(e) => setParam("responsible", e.target.checked ? "me" : "")}
              />
              <span>Nur meine</span>
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={params.get("overdue") === "true"}
                onChange={(e) => setParam("overdue", e.target.checked ? "true" : "")}
              />
              <span>Nur überfällige</span>
            </label>
          </div>
          <div className="field">
            <span className="label" id="ansicht">
              Ansicht
            </span>
            <div className="segmented" role="group" aria-labelledby="ansicht">
              <button aria-pressed={view === "liste"} onClick={() => setParam("view", "")}>
                Liste
              </button>
              <button aria-pressed={view === "tafel"} onClick={() => setParam("view", "tafel")}>
                Tafel
              </button>
            </div>
          </div>
        </div>
        <div className="row saved-filters">
          {saved.data?.map((f) => (
            <span key={f.id} className="chip">
              <button className="link-btn" onClick={() => setParams(new URLSearchParams(f.query))}>
                {f.name}
              </button>
              <button
                className="link-btn"
                aria-label={`Filter „${f.name}“ löschen`}
                onClick={() => remove.mutate(f.id)}
              >
                ×
              </button>
            </span>
          ))}
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              if (filterName.trim()) save.mutate(filterName.trim(), { onSuccess: () => setFilterName("") });
            }}
          >
            <label className="sr-only" htmlFor="filter-name">
              Name für den Filter
            </label>
            <input
              id="filter-name"
              placeholder="Filter speichern als …"
              value={filterName}
              maxLength={100}
              onChange={(e) => setFilterName(e.target.value)}
            />
            <button className="btn small" type="submit" disabled={!filterName.trim()}>
              Speichern
            </button>
          </form>
        </div>
        <ErrorAlert error={apps.error ?? save.error ?? remove.error} />
      </div>
      {apps.isLoading ? (
        <Loading />
      ) : view === "tafel" ? (
        <KanbanBoard apps={apps.data ?? []} statusFilter={params.get("status")} onChanged={refresh} />
      ) : (
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Nummer</th>
                  <th>Name</th>
                  <th>Stelle</th>
                  <th>Status</th>
                  <th>Zuständig</th>
                  <th>Eingang</th>
                  <th>Herkunft</th>
                  <th>Bearbeitungsfrist</th>
                </tr>
              </thead>
              <tbody>
                {apps.data?.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <Link className="mono" to={`/bewerbungen/${a.id}`}>
                        {a.number}
                      </Link>
                    </td>
                    <td>{a.applicant_name ?? <span className="muted">–</span>}</td>
                    <td>
                      {a.is_initiative ? <em>Initiativbewerbung</em> : a.job_title}
                      {a.rubric_label && (
                        <>
                          {" "}
                          <span className="badge">{a.rubric_label}</span>
                        </>
                      )}
                    </td>
                    <td>
                      <span className="badge">{a.status_label}</span>
                      {a.pending && <span className="badge warn">Versand läuft</span>}
                    </td>
                    <td>{a.responsible_name ?? <span className="muted">–</span>}</td>
                    <td>{formatDateTime(a.received_at)}</td>
                    <td>{SOURCES[a.source]}</td>
                    <td>
                      {a.overdue ? <span className="badge err">überfällig</span> : formatDateTime(a.due_at)}
                    </td>
                  </tr>
                ))}
                {apps.data?.length === 0 && (
                  <tr>
                    <td colSpan={8} className="muted">
                      Keine Bewerbungen gefunden.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}
