import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { CalendarEntry } from "../../api/types";
import { formatDate } from "../../components/format";
import { ErrorAlert, Loading } from "../../components/ui";

const monthName = new Intl.DateTimeFormat("de-DE", {
  month: "long",
  year: "numeric",
  timeZone: "Europe/Berlin",
});
const weekday = new Intl.DateTimeFormat("de-DE", { weekday: "long", timeZone: "Europe/Berlin" });

function berlinMonth() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Berlin",
    year: "numeric",
    month: "2-digit",
  })
    .format(new Date())
    .split("-");
  return { y: Number(parts[0]), m: Number(parts[1]) };
}

/** Fristen und Wiedervorlagen eines Monats (DB-01), als Liste nach Tagen – auch per Tastatur gut nutzbar. */
const KIND: Record<string, { label: string; kind: string }> = {
  wiedervorlage: { label: "Wiedervorlage", kind: "" },
  aufgabe: { label: "Frist", kind: "warn" },
  gespraech: { label: "Gespräch", kind: "ok" },
};

export function CalendarPage() {
  const [cur, setCur] = useState(berlinMonth);
  const key = `${cur.y}-${String(cur.m).padStart(2, "0")}`;
  const entries = useQuery({
    queryKey: ["calendar", key],
    queryFn: () => api.get<CalendarEntry[]>(`/calendar?month=${key}`),
  });
  const shift = (d: number) => {
    const m = cur.m + d;
    setCur({ y: cur.y + Math.floor((m - 1) / 12), m: ((m - 1 + 12) % 12) + 1 });
  };
  const byDay = new Map<string, CalendarEntry[]>();
  for (const e of entries.data ?? []) byDay.set(e.date, [...(byDay.get(e.date) ?? []), e]);
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Kalender</h1>
          <p className="muted">Wiedervorlagen und Aufgabenfristen in Ihrem Zuständigkeitsbereich.</p>
        </div>
      </div>
      <div className="card">
        <div className="row space-between">
          <button className="btn" onClick={() => shift(-1)}>
            ← Vormonat
          </button>
          <h2 aria-live="polite">{monthName.format(new Date(Date.UTC(cur.y, cur.m - 1, 15)))}</h2>
          <button className="btn" onClick={() => shift(1)}>
            Folgemonat →
          </button>
        </div>
        <ErrorAlert error={entries.error} />
        {entries.isLoading ? (
          <Loading />
        ) : byDay.size === 0 ? (
          <p className="muted">Keine Termine in diesem Monat.</p>
        ) : (
          <ul className="plain calendar-list">
            {[...byDay.entries()].map(([day, list]) => (
              <li key={day}>
                <h3>
                  {weekday.format(new Date(`${day}T12:00:00Z`))}, {formatDate(day)}
                </h3>
                <ul>
                  {list.map((e, i) => (
                    <li key={i}>
                      <span className={`badge ${KIND[e.kind]?.kind ?? ""}`}>
                        {KIND[e.kind]?.label ?? e.kind}
                      </span>{" "}
                      {e.application_id ? (
                        <Link to={`/bewerbungen/${e.application_id}`}>
                          {e.application_number}: {e.title}
                        </Link>
                      ) : (
                        e.title
                      )}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
