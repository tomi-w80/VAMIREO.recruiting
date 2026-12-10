import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../api/client";
import type { ApprovalInfo, ConsentInfo, Job, PrivacyInfo } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { APPROVAL_STATES, CONSENT_STATES, formatDate, formatDateTime } from "../../../components/format";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  TextArea,
  fieldError,
  useConfirm,
} from "../../../components/ui";

const todayBerlin = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin" }).format(new Date());

export function usePrivacy(id: string, enabled = true) {
  return useQuery({
    queryKey: ["privacy", id],
    queryFn: () => api.get<PrivacyInfo>(`/applications/${id}/privacy`),
    enabled,
  });
}

/** Führt eine Aktion aus und aktualisiert danach Datenschutzangaben und Akte. */
function useRun(id: string, onChanged?: () => void) {
  const qc = useQueryClient();
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => {
    setError(null);
    setBusy(true);
    try {
      const result = await fn();
      if (result && typeof result === "object" && "number" in result && "can" in result)
        qc.setQueryData(["privacy", id], result);
      qc.invalidateQueries({ queryKey: ["privacy", id] });
      qc.invalidateQueries({ queryKey: ["application", id] });
      qc.invalidateQueries({ queryKey: ["pool"] });
      qc.invalidateQueries({ queryKey: ["retention-upcoming"] });
      onChanged?.();
      return true;
    } catch (e) {
      setError(e);
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { run, error, busy, setError };
}

function Badge({ map, value }: { map: Record<string, { label: string; kind: string }>; value: string }) {
  const s = map[value] ?? { label: value, kind: "" };
  return <span className={`badge ${s.kind}`}>{s.label}</span>;
}

function FormDialog({
  title,
  open,
  onClose,
  onSubmit,
  submitLabel,
  busy,
  error,
  children,
  danger,
}: {
  title: string;
  open: boolean;
  onClose: () => void;
  onSubmit: () => void;
  submitLabel: string;
  busy: boolean;
  error: unknown;
  children: ReactNode;
  danger?: boolean;
}) {
  const formId = `f-${title.replace(/\W+/g, "-")}`;
  return (
    <Dialog
      open={open}
      title={title}
      onClose={onClose}
      footer={
        <>
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className={`btn ${danger ? "danger" : "primary"}`}
            type="submit"
            form={formId}
            disabled={busy}
          >
            {submitLabel}
          </button>
        </>
      }
    >
      <form
        id={formId}
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          onSubmit();
        }}
      >
        <ErrorAlert error={error} />
        {children}
      </form>
    </Dialog>
  );
}

// --------------------------------------------------------------------------- Beteiligung und Freigaben

export function ApprovalsPanel({ id, onChanged }: { id: string; onChanged?: () => void }) {
  const q = usePrivacy(id);
  const [deciding, setDeciding] = useState<{ req: ApprovalInfo; decision: "erteilt" | "verweigert" } | null>(
    null,
  );
  const [comment, setComment] = useState("");
  const { run, error, busy, setError } = useRun(id, onChanged);
  const approvals = q.data?.approvals ?? [];
  if (!approvals.length) return null;
  return (
    <section className="card" aria-labelledby="beteiligung">
      <h2 id="beteiligung">Beteiligung und Freigaben</h2>
      <p className="muted">
        Erforderliche Freigaben müssen vor der Zusage erteilt sein. Beteiligte sehen die Bewerbung nur,
        solange ihre Anfrage offen ist.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Beteiligung</th>
              <th>Rolle</th>
              <th>Status</th>
              <th>Entscheidung</th>
              <th>
                <span className="sr-only">Aktionen</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {approvals.map((r) => (
              <tr key={r.id}>
                <td>
                  {r.rule_name}
                  {r.required ? "" : " (optional)"}
                </td>
                <td>{r.role_name ?? "–"}</td>
                <td>
                  <Badge map={APPROVAL_STATES} value={r.status} />
                </td>
                <td>
                  {r.decided_at ? (
                    <>
                      {formatDateTime(r.decided_at)}
                      {r.decided_by_name ? `, ${r.decided_by_name}` : ""}
                      {r.comment && <div className="muted pre-line">{r.comment}</div>}
                    </>
                  ) : (
                    `angefragt ${formatDateTime(r.requested_at)}`
                  )}
                </td>
                <td>
                  {r.can_decide && (
                    <div className="row">
                      <button
                        className="btn small primary"
                        onClick={() => {
                          setComment("");
                          setError(null);
                          setDeciding({ req: r, decision: "erteilt" });
                        }}
                      >
                        Erteilen
                      </button>
                      <button
                        className="btn small"
                        onClick={() => {
                          setComment("");
                          setError(null);
                          setDeciding({ req: r, decision: "verweigert" });
                        }}
                      >
                        Verweigern
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {deciding && (
        <FormDialog
          open
          title={`${deciding.req.rule_name}: ${deciding.decision === "erteilt" ? "erteilen" : "verweigern"}`}
          submitLabel={deciding.decision === "erteilt" ? "Freigabe erteilen" : "Freigabe verweigern"}
          busy={busy}
          error={error}
          onClose={() => setDeciding(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              api.post(`/applications/${id}/approvals/${deciding.req.id}/decide`, {
                decision: deciding.decision,
                comment: comment || null,
              }),
            );
            if (ok) setDeciding(null);
          }}
        >
          <TextArea
            label={deciding.decision === "verweigert" ? "Begründung" : "Bemerkung (optional)"}
            value={comment}
            onChange={setComment}
            required={deciding.decision === "verweigert"}
            maxLength={2000}
            error={fieldError(error, "comment")}
          />
        </FormDialog>
      )}
    </section>
  );
}

// --------------------------------------------------------------------------- Bewerberpool

const CHANNELS = [
  { value: "schriftlich", label: "Schriftlich" },
  { value: "email", label: "E-Mail" },
  { value: "persoenlich", label: "Persönlich" },
  { value: "telefon", label: "Telefon" },
  { value: "sonstige", label: "Sonstige" },
];

function ConsentRow({ c }: { c: ConsentInfo }) {
  let detail = "";
  if (c.state === "angefordert") detail = `Link gültig bis ${formatDateTime(c.request_expires_at)}`;
  else if (c.state === "erteilt") detail = `gültig bis ${formatDate(c.valid_until)}`;
  else if (c.state === "widerrufen") detail = `widerrufen am ${formatDateTime(c.withdrawn_at)}`;
  else if (c.state === "abgelehnt") detail = `abgelehnt am ${formatDateTime(c.declined_at)}`;
  else if (c.state === "abgelaufen")
    detail = c.expired_at ? `abgelaufen am ${formatDateTime(c.expired_at)}` : "";
  return (
    <>
      <Badge map={CONSENT_STATES} value={c.state} /> {detail}
      {c.channel_label ? ` · ${c.channel_label}` : ""}
      {c.notice_version ? ` · Einwilligungstext Fassung ${c.notice_version}` : ""}
    </>
  );
}

export function PoolPanel({ id, onChanged }: { id: string; onChanged?: () => void }) {
  const q = usePrivacy(id);
  const { can } = useAuth();
  const { run, error, busy, setError } = useRun(id, onChanged);
  const [dialog, setDialog] = useState<"record" | "withdraw" | "add" | "edit" | "match" | null>(null);
  const [channel, setChannel] = useState("schriftlich");
  const [grantedOn, setGrantedOn] = useState(todayBerlin());
  const [reference, setReference] = useState("");
  const [tags, setTags] = useState("");
  const [remark, setRemark] = useState("");
  const [jobId, setJobId] = useState("");
  const jobs = useQuery({
    queryKey: ["jobs", "veroeffentlicht"],
    queryFn: () => api.get<Job[]>("/jobs?status=veroeffentlicht"),
    enabled: dialog === "match",
  });
  const { confirm, element } = useConfirm();
  const p = q.data;
  if (!p) return null;
  const consents = p.consents;
  const active = consents.find((c) => c.state === "erteilt" || c.state === "angefordert");
  const valid = consents.find((c) => c.state === "erteilt");
  const manage = p.can.pool_manage && !p.restricted_at;
  if (!p.pool_possible && !consents.length && !p.pool_entry) return null;
  const open = (d: typeof dialog) => {
    setError(null);
    if (d === "add" || d === "edit") {
      setTags((p.pool_entry?.tags ?? []).join(", "));
      setRemark(p.pool_entry?.remark ?? "");
    }
    if (d === "record") {
      setChannel("schriftlich");
      setGrantedOn(todayBerlin());
      setReference("");
    }
    if (d === "withdraw") setChannel("email");
    setDialog(d);
  };
  const tagList = () =>
    tags
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
  return (
    <section className="card" aria-labelledby="pool">
      <h2 id="pool">Bewerberpool</h2>
      <p className="muted">
        Aufnahme nur mit gesonderter, freiwilliger Einwilligung. Ohne gültige Einwilligung wird die Bewerbung
        zum Löschdatum gelöscht.
      </p>
      <ErrorAlert error={dialog ? null : error} />
      {consents.length > 0 ? (
        <ul className="plain">
          {consents.map((c) => (
            <li key={c.id}>
              <ConsentRow c={c} />
            </li>
          ))}
        </ul>
      ) : (
        <p>Es liegt keine Einwilligung vor.</p>
      )}
      {p.pool_entry && (
        <dl className="facts">
          <dt>Im Pool seit</dt>
          <dd>
            {formatDateTime(p.pool_entry.added_at)}
            {p.pool_entry.added_by_name ? `, ${p.pool_entry.added_by_name}` : ""}
          </dd>
          <dt>Schlagworte</dt>
          <dd>{p.pool_entry.tags.length ? p.pool_entry.tags.join(", ") : "–"}</dd>
          <dt>Bemerkung</dt>
          <dd className="pre-line">{p.pool_entry.remark ?? "–"}</dd>
          <dt>Zugeordnete Stellen</dt>
          <dd>
            {p.pool_entry.matches.length
              ? p.pool_entry.matches.map((m) => `${m.job_title} (${formatDate(m.matched_at)})`).join("; ")
              : "–"}
          </dd>
        </dl>
      )}
      {manage && (
        <div className="row">
          {!active && p.pool_possible && (
            <button
              className="btn"
              disabled={busy}
              onClick={async () => {
                if (
                  await confirm(
                    "Der Bewerberin bzw. dem Bewerber eine E-Mail mit persönlichem Link zur Einwilligung senden?",
                  )
                )
                  run(() => api.post(`/applications/${id}/pool/consent-request`));
              }}
            >
              Einwilligung per Link anfordern
            </button>
          )}
          {!valid && p.pool_possible && (
            <button className="btn" onClick={() => open("record")}>
              Erteilte Einwilligung erfassen
            </button>
          )}
          {valid && !p.pool_entry && (
            <button className="btn primary" onClick={() => open("add")}>
              In den Pool aufnehmen
            </button>
          )}
          {p.pool_entry && (
            <>
              <button className="btn" onClick={() => open("edit")}>
                Schlagworte bearbeiten
              </button>
              {can("job.read") && (
                <button className="btn" onClick={() => open("match")}>
                  Stelle zuordnen
                </button>
              )}
              <button
                className="btn subtle"
                onClick={async () => {
                  if (await confirm("Die Bewerbung aus dem Pool nehmen? Die Einwilligung bleibt bestehen."))
                    run(() => api.post(`/applications/${id}/pool/entry/end`, { reason: "manuell" }));
                }}
              >
                Aus dem Pool nehmen
              </button>
            </>
          )}
          {active && (
            <button className="btn subtle" onClick={() => open("withdraw")}>
              {active.state === "erteilt" ? "Widerruf erfassen" : "Ablehnung erfassen"}
            </button>
          )}
        </div>
      )}
      {element}
      {dialog === "record" && (
        <FormDialog
          open
          title="Erteilte Einwilligung erfassen"
          submitLabel="Einwilligung erfassen"
          busy={busy}
          error={error}
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              api.post(`/applications/${id}/pool/consents`, {
                channel,
                granted_on: grantedOn,
                reference: reference || null,
              }),
            );
            if (ok) setDialog(null);
          }}
        >
          <p className="muted">
            Erfasst wird eine außerhalb des Portals erteilte Einwilligung zum aktuell veröffentlichten
            Einwilligungstext. Den Nachweis (z. B. das unterschriebene Formular) bitte gesondert aufbewahren.
          </p>
          <SelectField label="Form" value={channel} onChange={setChannel} options={CHANNELS} />
          <Field
            label="Erteilt am"
            type="date"
            required
            value={grantedOn}
            max={todayBerlin()}
            onChange={(e) => setGrantedOn(e.target.value)}
            error={fieldError(error, "granted_on")}
          />
          <Field
            label="Nachweis (optional)"
            value={reference}
            maxLength={200}
            hint="z. B. „Formular vom 03.12., Personalakte“ – keine weiteren personenbezogenen Angaben"
            onChange={(e) => setReference(e.target.value)}
          />
        </FormDialog>
      )}
      {dialog === "withdraw" && active && (
        <FormDialog
          open
          title={active.state === "erteilt" ? "Widerruf erfassen" : "Ablehnung erfassen"}
          submitLabel="Erfassen"
          busy={busy}
          error={error}
          danger
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              api.post(`/applications/${id}/pool/consents/${active.id}/withdraw`, { channel }),
            );
            if (ok) setDialog(null);
          }}
        >
          <p>
            Die Einwilligung endet sofort, ein Pool-Eintrag wird beendet. Ohne anderen Speichergrund wird die
            Bewerbung zum Löschdatum ({formatDate(p.retention_until)}) gelöscht.
          </p>
          <SelectField label="Mitgeteilt per" value={channel} onChange={setChannel} options={CHANNELS} />
        </FormDialog>
      )}
      {(dialog === "add" || dialog === "edit") && (
        <FormDialog
          open
          title={dialog === "add" ? "In den Bewerberpool aufnehmen" : "Pool-Eintrag bearbeiten"}
          submitLabel="Speichern"
          busy={busy}
          error={error}
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const body = { tags: tagList(), remark: remark || null };
            const ok = await run(() =>
              dialog === "add"
                ? api.post(`/applications/${id}/pool/entry`, body)
                : api.patch(`/applications/${id}/pool/entry`, body),
            );
            if (ok) setDialog(null);
          }}
        >
          <Field
            label="Schlagworte"
            value={tags}
            hint="Durch Komma getrennt, z. B. Pflege, Nachtdienst, Teilzeit"
            onChange={(e) => setTags(e.target.value)}
          />
          <TextArea label="Bemerkung (optional)" value={remark} onChange={setRemark} maxLength={2000} />
        </FormDialog>
      )}
      {dialog === "match" && (
        <FormDialog
          open
          title="Stelle zuordnen"
          submitLabel="Zuordnen"
          busy={busy || !jobId}
          error={error}
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              api.post(`/applications/${id}/pool/entry/matches`, { job_posting_id: jobId }),
            );
            if (ok) setDialog(null);
          }}
        >
          {jobs.isLoading ? (
            <Loading />
          ) : (
            <SelectField
              label="Veröffentlichte Stelle"
              value={jobId}
              required
              onChange={setJobId}
              options={[
                { value: "", label: "Bitte wählen" },
                ...(jobs.data ?? []).map((j) => ({ value: j.id, label: `${j.title} (${j.posting_number})` })),
              ]}
            />
          )}
          <p className="muted">
            Die Zuordnung ist ein Hinweis für die Personalabteilung. Eine Kontaktaufnahme erfolgt gesondert.
          </p>
        </FormDialog>
      )}
    </section>
  );
}

// --------------------------------------------------------------------------- Datenschutz (Löschung, Sperren, Einschränkung, Auskunft)

export function DataProtectionPanel({
  id,
  onChanged,
  afterDelete,
}: {
  id: string;
  onChanged?: () => void;
  afterDelete?: () => void;
}) {
  const q = usePrivacy(id);
  const navigate = useNavigate();
  const { run, error, busy, setError } = useRun(id, onChanged);
  const [dialog, setDialog] = useState<"hold" | "restrict" | "delete" | null>(null);
  const [holdAction, setHoldAction] = useState<{ id: string; kind: "release" | "extend" } | null>(null);
  const [reason, setReason] = useState("");
  const [reviewAt, setReviewAt] = useState("");
  const [confirmNumber, setConfirmNumber] = useState("");
  const { confirm, element } = useConfirm();
  if (q.isLoading) return null;
  const p = q.data;
  if (!p) return null;
  const c = p.can;
  const open = (d: typeof dialog) => {
    setError(null);
    setReason("");
    setReviewAt("");
    setConfirmNumber("");
    setDialog(d);
  };
  return (
    <section className="card" aria-labelledby="datenschutz">
      <h2 id="datenschutz">Datenschutz und Löschung</h2>
      <ErrorAlert error={dialog || holdAction ? null : error} />
      {p.restricted_at && (
        <Alert kind="warn">
          Die Verarbeitung ist seit {formatDateTime(p.restricted_at)} eingeschränkt
          {p.restriction_reason ? `: ${p.restriction_reason}` : ""}. Statuswechsel, Notizen, Bewertungen und
          Versand sind gesperrt; Berichtigungen bleiben möglich.
        </Alert>
      )}
      <dl className="facts">
        <dt>Löschdatum</dt>
        <dd>
          {p.retention_until
            ? `${formatDate(p.retention_until)} (${p.retention_rule_label ?? p.retention_rule})`
            : "wird beim Abschluss des Verfahrens festgelegt"}
        </dd>
        {p.blockers.length > 0 && (
          <>
            <dt>Löschung aufgeschoben</dt>
            <dd>{p.blockers.join("; ")}</dd>
          </>
        )}
      </dl>
      {p.holds.length > 0 && (
        <>
          <h3>Aktive Löschsperren</h3>
          <ul className="plain">
            {p.holds.map((h) => (
              <li key={h.id}>
                Überprüfung am <strong>{formatDate(h.review_at)}</strong>, angelegt{" "}
                {formatDateTime(h.created_at)}
                {h.created_by_name ? ` von ${h.created_by_name}` : ""}
                {h.reason && <div className="muted pre-line">{h.reason}</div>}
                {c.manage_holds && (
                  <div className="row" style={{ marginTop: 4 }}>
                    <button
                      className="btn small"
                      onClick={() => {
                        setError(null);
                        setReviewAt("");
                        setHoldAction({ id: h.id, kind: "extend" });
                      }}
                    >
                      Prüfdatum ändern
                    </button>
                    <button
                      className="btn small"
                      onClick={() => {
                        setError(null);
                        setReason("");
                        setHoldAction({ id: h.id, kind: "release" });
                      }}
                    >
                      Sperre aufheben
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="row">
        {c.manage_holds && (
          <button className="btn" onClick={() => open("hold")}>
            Löschsperre anlegen
          </button>
        )}
        {c.restrict &&
          (p.restricted_at ? (
            <button
              className="btn"
              disabled={busy}
              onClick={async () => {
                if (await confirm("Die Einschränkung der Verarbeitung aufheben?"))
                  run(() => api.del(`/applications/${id}/restriction`));
              }}
            >
              Einschränkung aufheben
            </button>
          ) : (
            <button className="btn" onClick={() => open("restrict")}>
              Verarbeitung einschränken
            </button>
          ))}
        {c.export && (
          <a className="btn" href={`/api/internal/v1/applications/${id}/dsr-export`}>
            Datenauskunft herunterladen
          </a>
        )}
        {c.delete && (
          <button className="btn danger" onClick={() => open("delete")}>
            Vorzeitig löschen
          </button>
        )}
      </div>
      {element}
      {dialog === "hold" && (
        <FormDialog
          open
          title="Löschsperre anlegen"
          submitLabel="Sperre anlegen"
          busy={busy}
          error={error}
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              api.post(`/applications/${id}/holds`, { reason, review_at: reviewAt }),
            );
            if (ok) setDialog(null);
          }}
        >
          <p className="muted">
            Eine Löschsperre verhindert die Löschung, z. B. bei einem Rechtsstreit. Am Prüfdatum erhalten die
            Zuständigen eine Aufgabe zur Überprüfung.
          </p>
          <TextArea
            label="Grund"
            value={reason}
            onChange={setReason}
            required
            maxLength={2000}
            error={fieldError(error, "reason")}
          />
          <Field
            label="Überprüfen am"
            type="date"
            required
            value={reviewAt}
            min={todayBerlin()}
            onChange={(e) => setReviewAt(e.target.value)}
            error={fieldError(error, "review_at")}
            hint="Spätestens nach drei Jahren"
          />
        </FormDialog>
      )}
      {holdAction && (
        <FormDialog
          open
          title={holdAction.kind === "release" ? "Löschsperre aufheben" : "Prüfdatum ändern"}
          submitLabel={holdAction.kind === "release" ? "Sperre aufheben" : "Speichern"}
          busy={busy}
          error={error}
          onClose={() => setHoldAction(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              holdAction.kind === "release"
                ? api.post(`/applications/${id}/holds/${holdAction.id}/release`, { reason })
                : api.post(`/applications/${id}/holds/${holdAction.id}/extend`, { review_at: reviewAt }),
            );
            if (ok) setHoldAction(null);
          }}
        >
          {holdAction.kind === "release" ? (
            <>
              <p>
                Nach dem Aufheben wird die Bewerbung gelöscht, sobald das Löschdatum erreicht ist und kein
                anderer Speichergrund besteht.
              </p>
              <TextArea label="Grund" value={reason} onChange={setReason} required maxLength={2000} />
            </>
          ) : (
            <Field
              label="Neues Prüfdatum"
              type="date"
              required
              value={reviewAt}
              min={todayBerlin()}
              onChange={(e) => setReviewAt(e.target.value)}
              error={fieldError(error, "review_at")}
            />
          )}
        </FormDialog>
      )}
      {dialog === "restrict" && (
        <FormDialog
          open
          title="Verarbeitung einschränken"
          submitLabel="Einschränken"
          busy={busy}
          error={error}
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const ok = await run(() => api.post(`/applications/${id}/restriction`, { reason }));
            if (ok) setDialog(null);
          }}
        >
          <p className="muted">
            Z. B. wenn die Richtigkeit der Daten bestritten wird (Art. 18 DSGVO). Die Bewerbung bleibt
            gespeichert, wird aber nicht weiterbearbeitet.
          </p>
          <TextArea
            label="Grund"
            value={reason}
            onChange={setReason}
            required
            maxLength={2000}
            error={fieldError(error, "reason")}
          />
        </FormDialog>
      )}
      {dialog === "delete" && (
        <FormDialog
          open
          danger
          title="Bewerbung vorzeitig löschen"
          submitLabel="Endgültig löschen"
          busy={busy}
          error={error}
          onClose={() => setDialog(null)}
          onSubmit={async () => {
            const ok = await run(() =>
              api.post(`/applications/${id}/delete`, { reason, confirm_number: confirmNumber }),
            );
            if (ok) {
              setDialog(null);
              if (afterDelete) afterDelete();
              else navigate("/bewerbungen", { replace: true });
            }
          }}
        >
          <Alert kind="error">
            Die Bewerbung wird mit allen Unterlagen, Notizen und Nachrichten endgültig gelöscht. Zurück bleibt
            nur ein Löschnachweis ohne Personendaten.
          </Alert>
          <TextArea
            label="Grund"
            value={reason}
            onChange={setReason}
            required
            maxLength={2000}
            hint="z. B. Löschverlangen der betroffenen Person"
            error={fieldError(error, "reason")}
          />
          <Field
            label={`Zur Bestätigung die Bewerbungsnummer ${p.number} eingeben`}
            value={confirmNumber}
            required
            autoComplete="off"
            onChange={(e) => setConfirmNumber(e.target.value)}
            error={fieldError(error, "confirm_number")}
          />
        </FormDialog>
      )}
    </section>
  );
}
