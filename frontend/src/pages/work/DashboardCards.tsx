import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Dashboard } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { CLOSED_STATUSES } from "../../components/format";
import { ErrorAlert } from "../../components/ui";

/** Kennzahlen im Zuständigkeitsbereich (DB-02); nur Zählwerte, keine Bewertung von Personen. */
export function DashboardCards() {
  const { can } = useAuth();
  const enabled = can("application.list_summary");
  const d = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.get<Dashboard>("/dashboard"),
    enabled,
    refetchInterval: 120_000,
  });
  if (!enabled) return null;
  if (d.error) return <ErrorAlert error={d.error} />;
  if (!d.data) return null;
  const x = d.data;
  const tiles: { label: string; value: number; to?: string; warn?: boolean }[] = [
    { label: "Aktive Bewerbungen", value: x.active_total, to: "/bewerbungen?view=tafel" },
    {
      label: "Neu in den letzten 7 Tagen",
      value: x.new_last_7_days,
      to: "/bewerbungen?status=neu_eingegangen",
    },
    { label: "Meine offenen Zuweisungen", value: x.my_open_assignments, to: "/bewerbungen?responsible=me" },
    { label: "Gespräche in den nächsten 7 Tagen", value: x.upcoming_interviews, to: "/kalender" },
    { label: "Offene Aufgaben", value: x.open_tasks },
    { label: "Überfällige Aufgaben", value: x.overdue_tasks, warn: x.overdue_tasks > 0 },
    { label: "Fällige Wiedervorlagen", value: x.due_follow_ups, to: "/kalender", warn: x.due_follow_ups > 0 },
    { label: "Fehlgeschlagene E-Mails", value: x.failed_messages, warn: x.failed_messages > 0 },
  ];
  if (x.open_jobs !== null)
    tiles.splice(1, 0, { label: "Veröffentlichte Stellen", value: x.open_jobs, to: "/stellen" });
  const active = x.status_counts.filter((s) => s.count > 0 && !CLOSED_STATUSES.includes(s.status));
  return (
    <>
      <section aria-labelledby="kennzahlen" className="stat-section">
        <h2 id="kennzahlen" className="sr-only">
          Kennzahlen
        </h2>
        <div className="stat-grid">
          {tiles.map((t) => {
            const inner = (
              <>
                <span className="stat-value">{t.value}</span>
                <span className="stat-label">{t.label}</span>
              </>
            );
            return t.to ? (
              <Link key={t.label} to={t.to} className={t.warn ? "stat warn" : "stat"}>
                {inner}
              </Link>
            ) : (
              <div key={t.label} className={t.warn ? "stat warn" : "stat"}>
                {inner}
              </div>
            );
          })}
        </div>
      </section>
      {active.length > 0 && (
        <section className="card" aria-labelledby="nach-status">
          <h2 id="nach-status">Aktive Bewerbungen nach Status</h2>
          <ul className="status-counts">
            {active.map((s) => (
              <li key={s.status}>
                <Link to={`/bewerbungen?status=${s.status}`}>
                  {s.label}: <strong>{s.count}</strong>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
