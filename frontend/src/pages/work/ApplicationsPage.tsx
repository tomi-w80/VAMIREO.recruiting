import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { ApplicationSummary } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { SOURCES, formatDateTime } from "../../components/format";
import { ErrorAlert, Loading } from "../../components/ui";

export function ApplicationsPage() {
  const { can } = useAuth();
  const [q, setQ] = useState("");
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  const apps = useQuery({
    queryKey: ["applications", q],
    queryFn: () => api.get<ApplicationSummary[]>(`/applications?${params}`),
  });
  const now = apps.dataUpdatedAt;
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
        <div className="row" style={{ marginBottom: 12 }}>
          <label className="sr-only" htmlFor="app-search">
            Suche
          </label>
          <input
            id="app-search"
            type="search"
            placeholder="Bewerbungsnummer oder Stelle"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            style={{ maxWidth: 360 }}
          />
        </div>
        <ErrorAlert error={apps.error} />
        {apps.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Nummer</th>
                  <th>Stelle</th>
                  <th>Status</th>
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
                    <td>{a.is_initiative ? <em>Initiativbewerbung</em> : a.job_title}</td>
                    <td>
                      <span className="badge">{a.status_label}</span>
                    </td>
                    <td>{formatDateTime(a.received_at)}</td>
                    <td>{SOURCES[a.source]}</td>
                    <td>
                      {a.due_at && new Date(a.due_at).getTime() < now ? (
                        <span className="badge err">überfällig</span>
                      ) : (
                        formatDateTime(a.due_at)
                      )}
                    </td>
                  </tr>
                ))}
                {apps.data?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Keine Bewerbungen gefunden.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
