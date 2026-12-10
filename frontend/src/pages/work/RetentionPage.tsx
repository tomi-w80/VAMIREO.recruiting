import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import type { DeletionLogEntry, UpcomingDeletion } from "../../api/types";
import { formatDate, formatDateTime } from "../../components/format";
import { Dialog, ErrorAlert, Loading } from "../../components/ui";
import { DataProtectionPanel } from "./privacy/PrivacyPanels";

const PAGE = 50;
const KIND_LABELS: Record<string, string> = {
  frist: "Löschfrist",
  vorzeitig: "Vorzeitig",
  journal: "Nach Wiederherstellung",
};

/** Löschübersicht (DS-01): anstehende Löschungen und Löschnachweise – für Datenschutz und Personalabteilung. */
export function RetentionPage() {
  const [days, setDays] = useState(60);
  const [open, setOpen] = useState<UpcomingDeletion | null>(null);
  const [offset, setOffset] = useState(0);
  const qc = useQueryClient();
  const upcoming = useQuery({
    queryKey: ["retention-upcoming", days],
    queryFn: () => api.get<UpcomingDeletion[]>(`/retention/upcoming?days=${days}`),
  });
  const log = useQuery({
    queryKey: ["deletion-log", offset],
    queryFn: () =>
      api.get<{ items: DeletionLogEntry[]; total: number }>(
        `/retention/deletion-log?offset=${offset}&limit=${PAGE}`,
      ),
    retry: false,
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Löschübersicht</h1>
          <p className="muted">
            Abgeschlossene Bewerbungen werden zum Löschdatum täglich automatisch gelöscht, sofern keine
            Löschsperre und keine gültige Pool-Einwilligung besteht.
          </p>
        </div>
      </div>
      <section className="card" aria-labelledby="anstehend">
        <div className="row space-between">
          <h2 id="anstehend">Anstehende Löschungen</h2>
          <label className="row">
            <span>Zeitraum</span>
            <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
              <option value={30}>30 Tage</option>
              <option value={60}>60 Tage</option>
              <option value={180}>180 Tage</option>
              <option value={365}>1 Jahr</option>
            </select>
          </label>
        </div>
        <ErrorAlert error={upcoming.error} />
        {upcoming.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="anstehend">
            <table>
              <thead>
                <tr>
                  <th>Bewerbung</th>
                  <th>Status</th>
                  <th>Löschdatum</th>
                  <th>Regel</th>
                  <th>Aufgeschoben durch</th>
                  <th>
                    <span className="sr-only">Aktionen</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {upcoming.data?.map((u) => (
                  <tr key={u.application_id}>
                    <td className="mono">{u.number}</td>
                    <td>
                      {u.status_label}
                      {u.restricted ? " (eingeschränkt)" : ""}
                    </td>
                    <td>{formatDate(u.retention_until)}</td>
                    <td>{u.retention_rule_label ?? "–"}</td>
                    <td>{u.blockers.length ? u.blockers.join("; ") : "–"}</td>
                    <td>
                      <button
                        className="btn small"
                        aria-label={`Datenschutz zu ${u.number} öffnen`}
                        onClick={() => setOpen(u)}
                      >
                        Öffnen
                      </button>
                    </td>
                  </tr>
                ))}
                {upcoming.data?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Keine Löschungen im gewählten Zeitraum.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {!log.error && (
        <section className="card" aria-labelledby="nachweise">
          <h2 id="nachweise">Löschnachweise</h2>
          <p className="muted">
            Nachweise enthalten nur Bewerbungsnummer, Zeitpunkt, Regel und Anzahl der gelöschten Bestandteile
            – keine Personendaten.
          </p>
          {log.isLoading ? (
            <Loading />
          ) : (
            <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="nachweise">
              <table>
                <thead>
                  <tr>
                    <th>Zeitpunkt</th>
                    <th>Bewerbung</th>
                    <th>Anlass</th>
                    <th>Regel</th>
                    <th>Ausgeführt von</th>
                    <th>Gelöscht</th>
                  </tr>
                </thead>
                <tbody>
                  {log.data?.items.map((e) => (
                    <tr key={e.id}>
                      <td>{formatDateTime(e.deleted_at)}</td>
                      <td className="mono">{e.application_number}</td>
                      <td>{KIND_LABELS[e.kind] ?? e.kind}</td>
                      <td>{e.rule_label ?? e.rule}</td>
                      <td>{e.executed_by_name ?? "–"}</td>
                      <td>
                        {e.items.documents ?? 0} Dokument(e), {e.items.messages ?? 0} Nachricht(en),{" "}
                        {e.items.notes ?? 0} Notiz(en)
                      </td>
                    </tr>
                  ))}
                  {log.data?.items.length === 0 && (
                    <tr>
                      <td colSpan={6} className="muted">
                        Noch keine Löschungen.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
          {log.data && log.data.total > PAGE && (
            <div className="row" style={{ marginTop: 12 }}>
              <button className="btn small" disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>
                Zurück
              </button>
              <button
                className="btn small"
                disabled={offset + PAGE >= log.data.total}
                onClick={() => setOffset(offset + PAGE)}
              >
                Weiter
              </button>
            </div>
          )}
        </section>
      )}
      {open && (
        <Dialog
          open
          title={`Datenschutz: ${open.number}`}
          onClose={() => setOpen(null)}
          footer={
            <button className="btn" onClick={() => setOpen(null)}>
              Schließen
            </button>
          }
        >
          <DataProtectionPanel
            id={open.application_id}
            afterDelete={() => {
              setOpen(null);
              qc.invalidateQueries({ queryKey: ["deletion-log"] });
            }}
          />
        </Dialog>
      )}
    </>
  );
}
