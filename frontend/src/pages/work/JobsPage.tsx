import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Job } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { formatDate } from "../../components/format";
import { ErrorAlert, Loading } from "../../components/ui";

const FILTERS: [string, string][] = [
  ["", "Aktuelle (ohne Archiv)"],
  ["entwurf", "Entwürfe"],
  ["geplant", "Geplant"],
  ["veroeffentlicht", "Veröffentlicht"],
  ["deaktiviert", "Deaktiviert"],
  ["abgelaufen", "Abgelaufen"],
  ["archiviert", "Archiviert"],
];

export function statusBadge(status: string) {
  return status === "veroeffentlicht" ? "ok" : status === "geplant" ? "warn" : "";
}

export function JobsPage() {
  const { can } = useAuth();
  const [status, setStatus] = useState("");
  const jobs = useQuery({
    queryKey: ["jobs", status],
    queryFn: () => api.get<Job[]>(`/jobs${status ? `?status=${status}` : ""}`),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Stellen</h1>
          <p className="muted">Stellenausschreibungen anlegen, veröffentlichen und verwalten.</p>
        </div>
        {can("job.manage") && (
          <Link className="btn primary" to="/stellen/neu">
            Neue Stelle
          </Link>
        )}
      </div>
      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <label htmlFor="job-status">Status</label>
          <select
            id="job-status"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            style={{ width: 240 }}
          >
            {FILTERS.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </div>
        <ErrorAlert error={jobs.error} />
        {jobs.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Stelle</th>
                  <th>Nummer</th>
                  <th>Fachbereich</th>
                  <th>Status</th>
                  <th>Frist</th>
                  <th>Bewerbungen</th>
                </tr>
              </thead>
              <tbody>
                {jobs.data?.map((j) => (
                  <tr key={j.id}>
                    <td>
                      <Link to={`/stellen/${j.id}`}>{j.title}</Link>
                    </td>
                    <td className="mono">{j.posting_number}</td>
                    <td>{j.responsible_department_name}</td>
                    <td>
                      <span className={`badge ${statusBadge(j.status)}`}>{j.status_label}</span>
                    </td>
                    <td>{formatDate(j.application_deadline)}</td>
                    <td>{j.application_count}</td>
                  </tr>
                ))}
                {jobs.data?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Keine Stellen in dieser Ansicht.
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
