import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ApiError } from "../api/client";
import { formatDate } from "../components/format";
import { RichText } from "../components/RichText";
import { Alert, ErrorAlert, Loading } from "../components/ui";
import { portalApi } from "./api";

const TITLES = { impressum: "Impressum", datenschutz: "Datenschutzhinweise" } as const;

/** Impressum bzw. Datenschutzhinweise, frei gepflegt unter sys → Datenschutz und Impressum. */
export function LegalPage({ kind }: { kind: keyof typeof TITLES }) {
  const q = useQuery({ queryKey: ["legal", kind], queryFn: () => portalApi.legal(kind), retry: false });
  if (q.isLoading) return <Loading />;
  if (q.error)
    return (
      <>
        <h1>{TITLES[kind]}</h1>
        {q.error instanceof ApiError && q.error.status === 404 ? (
          <Alert kind="info">Dieser Text ist derzeit nicht verfügbar.</Alert>
        ) : (
          <ErrorAlert error={q.error} />
        )}
        <p>
          <Link to="/">Zur Stellenübersicht</Link>
        </p>
      </>
    );
  const t = q.data!;
  return (
    <article className="legal">
      <h1>{t.title}</h1>
      {t.is_draft_text && <Alert kind="warn">Entwurf – dieser Text ist noch nicht freigegeben.</Alert>}
      <RichText html={t.html} />
      <p className="muted legal-meta">
        Fassung {t.version}, Stand {formatDate(t.published_at)}
      </p>
      <p>
        <Link to="/">Zur Stellenübersicht</Link>
      </p>
    </article>
  );
}
