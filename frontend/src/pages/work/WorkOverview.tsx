import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { AppNotification, WorkTask } from "../../api/types";
import { formatDateTime } from "../../components/format";
import { ErrorAlert } from "../../components/ui";

/** Aufgaben und Benachrichtigungen der angemeldeten Person (DB-01). */
export function WorkOverview() {
  const tasks = useQuery({
    queryKey: ["tasks"],
    queryFn: () => api.get<WorkTask[]>("/tasks"),
    refetchInterval: 60_000,
  });
  const notes = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<AppNotification[]>("/notifications"),
    refetchInterval: 60_000,
  });
  const complete = useAction((id: string) => api.post(`/tasks/${id}/complete`), [["tasks"]]);
  const readAll = useAction(() => api.post("/notifications/read", []), [["notifications"]]);
  const unread = notes.data?.filter((n) => !n.read_at) ?? [];
  if (!tasks.data?.length && !notes.data?.length && !tasks.error && !notes.error) return null;
  return (
    <div className="grid grid-2">
      <section className="card" aria-labelledby="aufgaben">
        <h2 id="aufgaben">Offene Aufgaben ({tasks.data?.length ?? 0})</h2>
        <ErrorAlert error={tasks.error ?? complete.error} />
        {tasks.data?.length === 0 && <p className="muted">Keine offenen Aufgaben.</p>}
        <ul className="plain">
          {tasks.data?.map((t) => (
            <li key={t.id} className="message">
              <div className="row">
                <strong>{t.title}</strong>
                {t.overdue && <span className="badge err">überfällig</span>}
              </div>
              <div className="muted">
                {t.application_id && (
                  <>
                    <Link to={`/bewerbungen/${t.application_id}`}>{t.application_number}</Link> ·{" "}
                  </>
                )}
                {t.due_at ? `fällig ${formatDateTime(t.due_at)}` : `seit ${formatDateTime(t.created_at)}`}
              </div>
              {t.can_complete && (
                <button
                  className="btn small"
                  onClick={() => complete.mutate(t.id)}
                  disabled={complete.isPending}
                >
                  Als erledigt markieren
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
      <section className="card" aria-labelledby="hinweise">
        <h2 id="hinweise">Benachrichtigungen{unread.length > 0 && ` (${unread.length} neu)`}</h2>
        <ErrorAlert error={notes.error} />
        {notes.data?.length === 0 && <p className="muted">Keine Benachrichtigungen.</p>}
        <ul className="plain">
          {notes.data?.slice(0, 20).map((n) => (
            <li key={n.id} className={n.read_at ? "message muted" : "message"}>
              {!n.read_at && <span className="sr-only">Neu: </span>}
              {n.application_id ? <Link to={`/bewerbungen/${n.application_id}`}>{n.text}</Link> : n.text}
              <div className="muted">{formatDateTime(n.created_at)}</div>
            </li>
          ))}
        </ul>
        {unread.length > 0 && (
          <button className="btn small" onClick={() => readAll.mutate(undefined)}>
            Alle als gelesen markieren
          </button>
        )}
      </section>
    </div>
  );
}
