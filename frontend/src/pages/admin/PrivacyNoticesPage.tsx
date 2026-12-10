import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import { formatDateTime } from "../../components/format";
import { RichText } from "../../components/RichText";
import { RichTextField } from "../../components/RichTextField";
import { Alert, ErrorAlert, Field, Loading, fieldError, useConfirm } from "../../components/ui";

interface Notice {
  id: string;
  scope: "portal" | "manual" | "pool_consent" | "imprint";
  version: number;
  title: string;
  text: string;
  /** Bereinigtes HTML (ältere Fassungen aus reinem Text umgewandelt). */
  html: string;
  is_draft_text: boolean;
  published_at: string | null;
  current: boolean;
}

const SCOPES = {
  portal: "Datenschutzhinweise im Karriereportal",
  manual: "Datenschutzhinweise bei schriftlichen und persönlichen Bewerbungen",
  imprint: "Impressum des Karriereportals",
} as const;

const DEFAULT_TITLES: Record<keyof typeof SCOPES, string> = {
  portal: "Datenschutzhinweise für Bewerberinnen und Bewerber",
  manual: "Datenschutzhinweise bei manuell erfassten Bewerbungen",
  imprint: "Impressum",
};

export function PrivacyNoticesPage() {
  const q = useQuery({
    queryKey: ["privacy-notices"],
    queryFn: () => api.get<Notice[]>("/admin/privacy-notices"),
  });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Datenschutz und Impressum</h1>
          <p className="muted">
            Jede Änderung wird als neue Fassung veröffentlicht. Frühere Fassungen bleiben erhalten; zu jeder
            Bewerbung ist dokumentiert, welche Datenschutzfassung bereitgestellt wurde. Impressum und
            Datenschutzhinweise sind im Karriereportal über die Fußzeile jeder Seite erreichbar.
          </p>
        </div>
      </div>
      {(Object.keys(SCOPES) as (keyof typeof SCOPES)[]).map((scope) => {
        const list = q.data.filter((n) => n.scope === scope);
        const current = list.find((n) => n.current);
        return (
          <ScopeCard
            key={`${scope}-${current?.version ?? 0}`}
            scope={scope}
            current={current}
            history={list}
          />
        );
      })}
    </>
  );
}

function ScopeCard({
  scope,
  current,
  history,
}: {
  scope: keyof typeof SCOPES;
  current?: Notice;
  history: Notice[];
}) {
  const initialText = current?.html ?? "";
  const [title, setTitle] = useState(current?.title ?? DEFAULT_TITLES[scope]);
  const [text, setText] = useState(initialText);
  const [draft, setDraft] = useState(current?.is_draft_text ?? scope !== "imprint");
  const { confirm, element } = useConfirm();
  const publish = useAction((b: object) => api.post("/admin/privacy-notices", b), [["privacy-notices"]]);
  const changed =
    !current || title !== current.title || text !== initialText || draft !== current.is_draft_text;
  return (
    <section className="card" aria-labelledby={`ds-${scope}`}>
      {element}
      <h2 id={`ds-${scope}`}>{SCOPES[scope]}</h2>
      {current ? (
        <p className="muted">
          Aktuelle Fassung {current.version}, veröffentlicht {formatDateTime(current.published_at)}
        </p>
      ) : (
        <Alert kind="warn">
          Noch keine Fassung veröffentlicht.
          {scope === "imprint" && " Bis dahin zeigt das Karriereportal keinen Link zum Impressum."}
        </Alert>
      )}
      {current?.is_draft_text && (
        <Alert kind="warn">
          Die aktuelle Fassung ist als Entwurf gekennzeichnet. Im Portal erscheint ein deutlicher Hinweis,
          dass der Text nicht freigegeben ist. Der endgültige Text ist vom Auftraggeber bzw. der
          Datenschutzbeauftragten zu liefern.
        </Alert>
      )}
      <ErrorAlert error={publish.error} />
      <Field
        label="Überschrift"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        error={fieldError(publish.error, "title")}
      />
      <RichTextField
        label="Text"
        rows={14}
        value={text}
        onChange={setText}
        error={fieldError(publish.error, "text")}
        hint="Mindestens 50 Zeichen. Formatierung über die Werkzeugleiste; Bilder und Tabellen sind nicht möglich."
      />
      <label className="check">
        <input type="checkbox" checked={draft} onChange={(e) => setDraft(e.target.checked)} />
        <span>Als Entwurf kennzeichnen (nicht freigegebener Text)</span>
      </label>
      <button
        className="btn primary"
        disabled={!changed || publish.isPending}
        onClick={async () => {
          if (await confirm("Neue Fassung veröffentlichen? Sie gilt sofort für neue Bewerbungen."))
            publish.mutate({ scope, title, text, is_draft_text: draft });
        }}
      >
        Als neue Fassung veröffentlichen
      </button>
      {history.length > 1 && (
        <details>
          <summary>Frühere Fassungen ({history.length - 1})</summary>
          <ul>
            {history
              .filter((n) => !n.current)
              .map((n) => (
                <li key={n.id}>
                  <details>
                    <summary>
                      Fassung {n.version} – {formatDateTime(n.published_at)}
                      {n.is_draft_text && " (Entwurf)"}
                    </summary>
                    <h3>{n.title}</h3>
                    <RichText html={n.html} />
                  </details>
                </li>
              ))}
          </ul>
        </details>
      )}
    </section>
  );
}
