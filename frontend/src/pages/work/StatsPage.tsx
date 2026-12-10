import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { useUnitOptions } from "../../api/hooks";
import type { Job, StatsCell, StatsData } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { unitLabel } from "../../components/format";
import { ErrorAlert, Field, Loading, SelectField } from "../../components/ui";

const nf = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });

function shown(c: StatsCell, k: number) {
  return c.count === null ? `< ${k}` : nf.format(c.count);
}

/** Einreihige Balken als Tabelle: Bezeichnung, Balken, Wert (zugleich Tabellenansicht, ST-02). */
function BarTable({ title, cells, k, id }: { title: string; cells: StatsCell[]; k: number; id: string }) {
  const max = Math.max(1, ...cells.map((c) => c.count ?? 0));
  return (
    <section className="card" aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      {cells.length === 0 ? (
        <p className="muted">Keine Daten im gewählten Zeitraum.</p>
      ) : (
        <div className="table-wrap" tabIndex={0} role="region" aria-labelledby={id}>
          <table className="bar-table">
            <thead>
              <tr>
                <th scope="col">Bezeichnung</th>
                <th scope="col" className="bar-col">
                  <span className="sr-only">Balken</span>
                </th>
                <th scope="col" className="num">
                  Anzahl
                </th>
              </tr>
            </thead>
            <tbody>
              {cells.map((c, i) => (
                <tr key={`${c.label}-${i}`}>
                  <th scope="row">{c.label}</th>
                  <td className="bar-col" aria-hidden="true">
                    {c.count !== null && c.count > 0 && (
                      <span className="bar" style={{ width: `${(c.count / max) * 100}%` }} />
                    )}
                  </td>
                  <td className="num">{shown(c, k)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** Säulen je Monat (SVG); Werte stehen auf den Säulen, unterdrückte Werte als „< k“. */
function MonthChart({ cells, k }: { cells: StatsCell[]; k: number }) {
  if (cells.length === 0) return <p className="muted">Keine Daten im gewählten Zeitraum.</p>;
  const max = Math.max(1, ...cells.map((c) => c.count ?? 0));
  const slot = 56;
  const width = Math.max(cells.length * slot, 280);
  const top = 22;
  const plot = 150;
  const height = top + plot + 26;
  const barW = 24;
  return (
    <div className="chart-scroll" tabIndex={0} role="region" aria-label="Eingang nach Monat, Diagramm">
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Säulendiagramm: Bewerbungseingang je Monat. Die Werte stehen auch in der Tabelle darunter."
      >
        <line x1={0} x2={width} y1={top + plot} y2={top + plot} className="chart-axis" />
        {cells.map((c, i) => {
          const x = i * slot + (slot - barW) / 2;
          const h = c.count ? (c.count / max) * plot : 0;
          const y = top + plot - h;
          const r = Math.min(4, h);
          return (
            <g key={c.label}>
              <title>{`${c.label}: ${shown(c, k)}`}</title>
              <rect x={i * slot} y={top} width={slot} height={plot} fill="transparent" />
              {h > 0 && (
                <path
                  className="chart-bar"
                  d={`M${x},${top + plot} V${y + r} Q${x},${y} ${x + r},${y} H${x + barW - r} Q${x + barW},${y} ${x + barW},${y + r} V${top + plot} Z`}
                />
              )}
              <text x={x + barW / 2} y={y - 6} textAnchor="middle" className="chart-value">
                {shown(c, k)}
              </text>
              <text x={x + barW / 2} y={top + plot + 18} textAnchor="middle" className="chart-tick">
                {c.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function StatsPage() {
  const { can } = useAuth();
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [unit, setUnit] = useState("");
  const [job, setJob] = useState("");
  const units = useUnitOptions();
  const jobs = useQuery({
    queryKey: ["jobs", "alle"],
    queryFn: () => api.get<Job[]>("/jobs?status=alle"),
    enabled: can("job.read"),
  });
  const params = new URLSearchParams();
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  if (unit) params.set("org_unit_id", unit);
  if (job) params.set("job_posting_id", job);
  const stats = useQuery({
    queryKey: ["stats", params.toString()],
    queryFn: () => api.get<StatsData>(`/stats?${params}`),
  });
  const d = stats.data;
  const exportUrl = (format: string) => {
    const p = new URLSearchParams(params);
    p.set("format", format);
    return `/api/internal/v1/stats/export?${p}`;
  };
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Auswertungen</h1>
          <p className="muted">
            Kennzahlen zu Bewerbungen in Ihrem Zuständigkeitsbereich. Zum Schutz einzelner Personen werden
            Werte unter {d?.k ?? 5} nicht ausgewiesen; Durchschnittswerte erst ab {d?.k ?? 5} Fällen.
          </p>
        </div>
        {can("stats.export") && (
          <div className="row">
            <a className="btn" href={exportUrl("csv")}>
              Export CSV
            </a>
            <a className="btn" href={exportUrl("xlsx")}>
              Export Excel
            </a>
          </div>
        )}
      </div>
      <section className="card" aria-label="Filter">
        <div className="row">
          <Field label="Eingang ab" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          <Field label="Eingang bis" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
          <SelectField
            label="Organisationseinheit"
            value={unit}
            onChange={setUnit}
            options={[
              { value: "", label: "Alle" },
              ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
            ]}
          />
          {can("job.read") && (
            <SelectField
              label="Stelle"
              value={job}
              onChange={setJob}
              options={[
                { value: "", label: "Alle" },
                ...(jobs.data ?? []).map((j) => ({ value: j.id, label: `${j.title} (${j.posting_number})` })),
              ]}
            />
          )}
        </div>
      </section>
      <ErrorAlert error={stats.error} />
      {stats.isLoading || !d ? (
        stats.isLoading && <Loading />
      ) : (
        <>
          <section aria-labelledby="st-kennzahlen" className="stat-section">
            <h2 id="st-kennzahlen" className="sr-only">
              Kennzahlen
            </h2>
            <div className="stat-grid">
              {d.totals.map((c) => (
                <div key={c.label} className="stat">
                  <span className="stat-value">{shown(c, d.k)}</span>
                  <span className="stat-label">{c.label}</span>
                </div>
              ))}
              {d.averages.map((a) => (
                <div key={a.label} className="stat">
                  <span className="stat-value">{a.value === null ? "–" : nf.format(a.value)}</span>
                  <span className="stat-label">
                    {a.label}
                    {a.value === null ? ` (weniger als ${d.k} Fälle)` : ""}
                  </span>
                </div>
              ))}
            </div>
            <p className="muted">
              Stand {d.generated_at}.
              {d.includes_deleted !== 0 &&
                ` Enthält ${d.includes_deleted === null ? `weniger als ${d.k}` : d.includes_deleted} bereits gelöschte Bewerbung(en) als anonyme Kennzahlen.`}
            </p>
          </section>
          <section className="card" aria-labelledby="st-monat">
            <h2 id="st-monat">Bewerbungseingang je Monat</h2>
            <MonthChart cells={d.by_month} k={d.k} />
            <details>
              <summary>Als Tabelle anzeigen</summary>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Monat</th>
                    <th scope="col" className="num">
                      Anzahl
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {d.by_month.map((c) => (
                    <tr key={c.label}>
                      <th scope="row">{c.label}</th>
                      <td className="num">{shown(c, d.k)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          </section>
          <div className="grid grid-2">
            <BarTable id="st-einrichtung" title="Nach Einrichtung" cells={d.by_facility} k={d.k} />
            <BarTable id="st-einheit" title="Nach Fachbereich bzw. Einheit" cells={d.by_unit} k={d.k} />
            <BarTable id="st-stelle" title="Nach Stelle" cells={d.by_job} k={d.k} />
            <BarTable id="st-herkunft" title="Nach Herkunft" cells={d.by_source} k={d.k} />
          </div>
          <BarTable id="st-status" title="Nach Status" cells={d.by_status} k={d.k} />
        </>
      )}
    </>
  );
}
