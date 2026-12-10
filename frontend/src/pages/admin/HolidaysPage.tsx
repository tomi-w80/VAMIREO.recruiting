import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { Holiday } from "../../api/types";
import { formatDate } from "../../components/format";
import { ErrorAlert, Field, Loading, fieldError, useConfirm } from "../../components/ui";

const thisYear = Number(
  new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin", year: "numeric" }).format(new Date()),
);

/** Feiertagskalender für Werktagsfristen (Sachsen-Anhalt vorbelegt, ergänzbar). */
export function HolidaysPage() {
  const [year, setYear] = useState(thisYear);
  const list = useQuery({
    queryKey: ["holidays", year],
    queryFn: () => api.get<Holiday[]>(`/admin/workflow/holidays?year=${year}`),
  });
  const [date, setDate] = useState("");
  const [name, setName] = useState("");
  const add = useAction(
    () => api.post("/admin/workflow/holidays", { date, name }),
    [["holidays", String(year)], ["holidays"]],
  );
  const remove = useAction((id: string) => api.del(`/admin/workflow/holidays/${id}`), [["holidays"]]);
  const { confirm, element } = useConfirm();
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    await add.mutateAsync(undefined).then(
      () => {
        setDate("");
        setName("");
      },
      () => undefined,
    );
  };
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Feiertage</h1>
          <p className="muted">
            Feiertage zählen bei Bearbeitungsfristen, Rückmeldefristen und Eskalationen nicht als Werktag.
            Vorbelegt sind die gesetzlichen Feiertage in Sachsen-Anhalt; betriebliche freie Tage können
            ergänzt werden.
          </p>
        </div>
      </div>
      <div className="card">
        <div className="row space-between">
          <button className="btn" onClick={() => setYear(year - 1)}>
            ← {year - 1}
          </button>
          <h2 aria-live="polite">{year}</h2>
          <button className="btn" onClick={() => setYear(year + 1)}>
            {year + 1} →
          </button>
        </div>
        <ErrorAlert error={list.error ?? remove.error} />
        {list.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Datum</th>
                  <th>Bezeichnung</th>
                  <th>
                    <span className="sr-only">Aktionen</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.data?.map((h) => (
                  <tr key={h.id}>
                    <td>{formatDate(h.date)}</td>
                    <td>{h.name}</td>
                    <td>
                      <button
                        className="btn small"
                        aria-label={`${h.name} am ${formatDate(h.date)} entfernen`}
                        onClick={async () => {
                          if (await confirm(`„${h.name}“ am ${formatDate(h.date)} entfernen?`))
                            remove.mutate(h.id);
                        }}
                      >
                        Entfernen
                      </button>
                    </td>
                  </tr>
                ))}
                {list.data?.length === 0 && (
                  <tr>
                    <td colSpan={3} className="muted">
                      Keine Feiertage für {year} hinterlegt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <form className="card" onSubmit={submit}>
        <h2>Feiertag hinzufügen</h2>
        <ErrorAlert error={add.error} />
        <div className="row">
          <Field
            label="Datum"
            type="date"
            required
            value={date}
            onChange={(e) => setDate(e.target.value)}
            error={fieldError(add.error, "date")}
          />
          <Field
            label="Bezeichnung"
            required
            maxLength={200}
            value={name}
            onChange={(e) => setName(e.target.value)}
            error={fieldError(add.error, "name")}
          />
          <button className="btn primary" type="submit" disabled={add.isPending}>
            Hinzufügen
          </button>
        </div>
      </form>
      {element}
    </>
  );
}
