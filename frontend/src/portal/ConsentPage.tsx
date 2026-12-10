import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { formatDate } from "../components/format";
import { RichText } from "../components/RichText";
import { Alert, ErrorAlert, Loading } from "../components/ui";
import { portalApi, type ConsentView } from "./api";

/** Einwilligung in den Bewerberpool über den persönlichen Link aus der E-Mail (BP-01). */
export function ConsentPage() {
  const { token = "" } = useParams();
  const qc = useQueryClient();
  const [confirmed, setConfirmed] = useState(false);
  const key = ["pool-consent", token];
  const q = useQuery({ queryKey: key, queryFn: () => portalApi.consent(token), retry: false });
  const act = useMutation({
    mutationFn: (action: "grant" | "decline" | "withdraw") => portalApi.consentAction(token, action),
    onSuccess: (data) => qc.setQueryData(key, data),
  });

  if (q.isLoading) return <Loading />;
  if (q.error)
    return (
      <>
        <h1>Einwilligung Bewerberpool</h1>
        {q.error instanceof ApiError && q.error.status === 404 ? (
          <Alert kind="info">Dieser Link ist ungültig oder nicht mehr verfügbar.</Alert>
        ) : (
          <ErrorAlert error={q.error} />
        )}
        <p>
          <Link to="/">Zur Stellenübersicht</Link>
        </p>
      </>
    );
  const v: ConsentView = q.data!;
  const about = v.job_title ? `Ihre Bewerbung (${v.job_title})` : "Ihre Bewerbung";
  return (
    <article className="legal">
      <h1>Einwilligung Bewerberpool</h1>
      <p>
        {v.company ?? "Wir"} möchte {about} in den Bewerberpool aufnehmen, um Sie bei passenden künftigen
        Stellen ansprechen zu können. Die Aufnahme erfolgt nur mit Ihrer Einwilligung.
      </p>
      <ErrorAlert error={act.error} />
      {v.state === "angefordert" && (
        <>
          <section aria-labelledby="c-text">
            <h2 id="c-text">{v.notice.title}</h2>
            {v.notice.is_draft_text && (
              <Alert kind="warn">Entwurf – dieser Text ist noch nicht freigegeben.</Alert>
            )}
            <RichText html={v.notice.html} />
            <p className="muted legal-meta">
              Fassung {v.notice.version}. Die Einwilligung gilt {v.valid_months} Monate und ist jederzeit
              widerrufbar.
            </p>
          </section>
          <div className="check">
            <input
              id="c-confirm"
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
            />
            <label htmlFor="c-confirm">Ich habe den Text gelesen und willige ein.</label>
          </div>
          <div className="row">
            <button
              className="btn primary"
              disabled={!confirmed || act.isPending}
              onClick={() => act.mutate("grant")}
            >
              Einwilligen
            </button>
            <button className="btn" disabled={act.isPending} onClick={() => act.mutate("decline")}>
              Nicht einwilligen
            </button>
          </div>
        </>
      )}
      {v.state === "erteilt" && (
        <>
          <Alert kind="ok">
            Vielen Dank. Ihre Einwilligung ist erteilt
            {v.valid_until ? ` und gilt bis ${formatDate(v.valid_until)}` : ""}.
          </Alert>
          <p>Sie können die Einwilligung jederzeit mit Wirkung für die Zukunft widerrufen.</p>
          <button className="btn" disabled={act.isPending} onClick={() => act.mutate("withdraw")}>
            Einwilligung widerrufen
          </button>
        </>
      )}
      {v.state === "abgelehnt" && (
        <Alert kind="info">
          Sie haben nicht eingewilligt. Ihre Daten werden nicht in den Bewerberpool aufgenommen.
        </Alert>
      )}
      {v.state === "widerrufen" && (
        <Alert kind="info">
          Ihre Einwilligung ist widerrufen. Ihre Daten werden aus dem Bewerberpool entfernt.
        </Alert>
      )}
      {v.state === "abgelaufen" && (
        <Alert kind="info">Diese Anfrage ist abgelaufen und kann nicht mehr beantwortet werden.</Alert>
      )}
      <p>
        <Link to="/">Zur Stellenübersicht</Link>
      </p>
    </article>
  );
}
