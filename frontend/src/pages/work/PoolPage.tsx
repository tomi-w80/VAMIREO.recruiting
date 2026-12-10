import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { PoolItem } from "../../api/types";
import { formatDate } from "../../components/format";
import { ErrorAlert, Loading } from "../../components/ui";

const PAGE = 50;

/** Bewerberpool (BP-01): nur Bewerbungen mit gültiger Einwilligung, im eigenen Geltungsbereich. */
export function PoolPage() {
  const [q, setQ] = useState("");
  const [tag, setTag] = useState("");
  const [offset, setOffset] = useState(0);
  const params = new URLSearchParams({ offset: String(offset), limit: String(PAGE) });
  if (q.trim()) params.set("q", q.trim());
  if (tag) params.set("tag", tag);
  const page = useQuery({
    queryKey: ["pool", q, tag, offset],
    queryFn: () => api.get<{ items: PoolItem[]; total: number; tags: string[] }>(`/pool?${params}`),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Bewerberpool</h1>
          <p className="muted">
            Bewerbungen mit gültiger Einwilligung in die Aufnahme in den Pool. Mit Widerruf oder Ablauf der
            Einwilligung endet die Zuordnung automatisch. Aufnahme und Pflege erfolgen in der jeweiligen Akte.
          </p>
        </div>
      </div>
      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <div style={{ flex: "2 1 240px" }}>
            <label htmlFor="pool-q" className="sr-only">
              Suche
            </label>
            <input
              id="pool-q"
              type="search"
              placeholder="Name, Nummer, Stelle, Schlagwort oder Bemerkung"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setOffset(0);
              }}
            />
          </div>
          <div style={{ flex: "1 1 180px" }}>
            <label htmlFor="pool-tag" className="sr-only">
              Schlagwort
            </label>
            <select
              id="pool-tag"
              value={tag}
              onChange={(e) => {
                setTag(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">Alle Schlagworte</option>
              {page.data?.tags.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
        </div>
        <ErrorAlert error={page.error} />
        {page.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Bewerberpool">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Bewerbung</th>
                  <th>Schlagworte</th>
                  <th>Im Pool seit</th>
                  <th>Einwilligung bis</th>
                  <th>Zugeordnete Stellen</th>
                </tr>
              </thead>
              <tbody>
                {page.data?.items.map((p) => (
                  <tr key={p.application_id}>
                    <td>
                      <Link to={`/bewerbungen/${p.application_id}`}>{p.name}</Link>
                      {p.remark && <div className="muted pre-line">{p.remark}</div>}
                    </td>
                    <td>
                      <span className="mono">{p.number}</span>
                      <div className="muted">{p.job_title ?? "Initiativbewerbung"}</div>
                    </td>
                    <td>{p.tags.length ? p.tags.join(", ") : "–"}</td>
                    <td>{formatDate(p.added_at)}</td>
                    <td>{formatDate(p.valid_until)}</td>
                    <td>{p.matches}</td>
                  </tr>
                ))}
                {page.data?.items.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Keine Einträge gefunden.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
        {page.data && page.data.total > PAGE && (
          <div className="row" style={{ marginTop: 12 }}>
            <span className="muted">{page.data.total} Einträge</span>
            <button className="btn small" disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>
              Zurück
            </button>
            <button
              className="btn small"
              disabled={offset + PAGE >= page.data.total}
              onClick={() => setOffset(offset + PAGE)}
            >
              Weiter
            </button>
          </div>
        )}
      </div>
    </>
  );
}
