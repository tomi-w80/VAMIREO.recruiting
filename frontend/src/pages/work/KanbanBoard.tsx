import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { ApplicationDetail, ApplicationSummary, TransitionOption } from "../../api/types";
import { CLOSED_STATUSES, STATUS_LABELS, formatDate } from "../../components/format";
import { Alert, Dialog, ErrorAlert, Loading } from "../../components/ui";
import { AssignDialog } from "./workflow/AssignDialog";
import { TransitionDialog } from "./workflow/TransitionDialog";

const ACTIVE = Object.keys(STATUS_LABELS).filter((s) => !CLOSED_STATUSES.includes(s));

type Pending = { app: ApplicationDetail; target: string | null } | null;

/**
 * Tafelansicht (WF-02). Statuswechsel per Ziehen oder – gleichwertig und tastaturbedienbar – über
 * „Status ändern“. Angeboten werden nur die serverseitig zulässigen Übergänge; der Server prüft erneut.
 */
export function KanbanBoard({
  apps,
  statusFilter,
  onChanged,
}: {
  apps: ApplicationSummary[];
  statusFilter: string | null;
  onChanged: () => void;
}) {
  const columns = statusFilter ? [statusFilter] : ACTIVE;
  const [menu, setMenu] = useState<Pending>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [transition, setTransition] = useState<{ app: ApplicationDetail; t: TransitionOption } | null>(null);
  const [assign, setAssign] = useState<ApplicationDetail | null>(null);
  const [dragId, setDragId] = useState<string | null>(null);
  const [over, setOver] = useState<string | null>(null);

  const load = async (id: string) => {
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      return await api.get<ApplicationDetail>(`/applications/${id}`);
    } catch (e) {
      setError(e);
      return null;
    } finally {
      setLoading(false);
    }
  };
  const actionable = (d: ApplicationDetail) =>
    d.workflow.transitions.filter((t) => ["status", "release", "assign"].includes(t.kind));
  const start = (d: ApplicationDetail, t: TransitionOption) => {
    setMenu(null);
    if (t.kind === "assign") setAssign(d);
    else setTransition({ app: d, t });
  };
  const openMenu = async (id: string) => {
    const d = await load(id);
    if (d) setMenu({ app: d, target: null });
  };
  const drop = async (id: string, target: string) => {
    setOver(null);
    setDragId(null);
    const card = apps.find((a) => a.id === id);
    if (!card || card.status === target) return;
    const d = await load(id);
    if (!d) return;
    const options = actionable(d).filter((t) => t.targets.includes(target));
    if (options.length === 1 && options[0]) start(d, options[0]);
    else if (options.length > 1) setMenu({ app: d, target });
    else
      setNotice(
        `Der Wechsel nach „${STATUS_LABELS[target]}“ ist für ${d.number} nicht direkt möglich. ` +
          "Entscheidungen des Fachbereichs werden in der Akte abgegeben.",
      );
  };
  const finish = () => {
    setTransition(null);
    setAssign(null);
    onChanged();
  };
  const menuOptions = menu
    ? actionable(menu.app).filter((t) => !menu.target || t.targets.includes(menu.target))
    : [];

  return (
    <>
      <ErrorAlert error={error} />
      {notice && <Alert kind="info">{notice}</Alert>}
      {loading && <Loading />}
      <div className="kanban" role="list" aria-label="Bewerbungen nach Status">
        {columns.map((status) => {
          const cards = apps.filter((a) => a.status === status);
          return (
            <div
              key={status}
              role="listitem"
              className={over === status ? "kanban-col over" : "kanban-col"}
              aria-labelledby={`col-${status}`}
              onDragOver={(e) => {
                if (dragId) {
                  e.preventDefault();
                  setOver(status);
                }
              }}
              onDragLeave={() => setOver(null)}
              onDrop={(e) => {
                e.preventDefault();
                const id = e.dataTransfer.getData("text/plain");
                if (id) void drop(id, status);
              }}
            >
              <h2 id={`col-${status}`} className="kanban-head">
                {STATUS_LABELS[status]} <span className="badge">{cards.length}</span>
              </h2>
              <ul className="plain">
                {cards.map((a) => (
                  <li
                    key={a.id}
                    className="kanban-card"
                    draggable
                    onDragStart={(e) => {
                      e.dataTransfer.setData("text/plain", a.id);
                      setDragId(a.id);
                    }}
                    onDragEnd={() => setDragId(null)}
                  >
                    <Link to={`/bewerbungen/${a.id}`} className="mono">
                      {a.number}
                    </Link>
                    {a.applicant_name && <div>{a.applicant_name}</div>}
                    <div className="muted">{a.is_initiative ? "Initiativbewerbung" : a.job_title}</div>
                    <div className="row">
                      {a.overdue && <span className="badge err">überfällig</span>}
                      {a.pending && <span className="badge warn">Versand läuft</span>}
                      {!a.overdue && a.due_at && <span className="muted">Frist {formatDate(a.due_at)}</span>}
                    </div>
                    {a.responsible_name && <div className="muted">Zuständig: {a.responsible_name}</div>}
                    <button
                      className="btn small"
                      onClick={() => void openMenu(a.id)}
                      aria-label={`Status ändern für ${a.number}`}
                    >
                      Status ändern
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
      {menu && (
        <Dialog
          open
          title={`${menu.app.number}: Status ändern`}
          onClose={() => setMenu(null)}
          footer={
            <button className="btn" onClick={() => setMenu(null)}>
              Schließen
            </button>
          }
        >
          <p>
            Aktueller Status: <strong>{menu.app.status_label}</strong>
          </p>
          {menuOptions.length === 0 ? (
            <p className="muted">
              Für Sie ist derzeit kein Statuswechsel möglich. Entscheidungen des Fachbereichs geben Sie in der{" "}
              <Link to={`/bewerbungen/${menu.app.id}`}>Akte</Link> ab.
            </p>
          ) : (
            <ul className="plain menu-list">
              {menuOptions.map((t) => (
                <li key={t.key}>
                  <button className="btn" onClick={() => start(menu.app, t)}>
                    {t.label}
                    <span className="muted"> → {t.targets.map((x) => STATUS_LABELS[x]).join(" / ")}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Dialog>
      )}
      {transition && (
        <TransitionDialog
          applicationId={transition.app.id}
          version={transition.app.version}
          transition={transition.t}
          onClose={() => setTransition(null)}
          onDone={finish}
        />
      )}
      {assign && (
        <AssignDialog
          applicationId={assign.id}
          version={assign.version}
          onClose={() => setAssign(null)}
          onDone={finish}
        />
      )}
    </>
  );
}
