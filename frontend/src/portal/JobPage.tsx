import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { RichText } from "../components/RichText";
import { ErrorAlert, Loading } from "../components/ui";
import { portalApi } from "./api";
import { JobFacts } from "./JobFacts";

export function JobPage() {
  const { slug = "" } = useParams();
  const job = useQuery({ queryKey: ["job", slug], queryFn: () => portalApi.job(slug) });
  if (job.isLoading) return <Loading />;
  if (job.error)
    return (
      <>
        <h1>Stelle nicht verfügbar</h1>
        {job.error instanceof ApiError && job.error.status === 404 ? (
          <p>Diese Stelle ist nicht (mehr) ausgeschrieben.</p>
        ) : (
          <ErrorAlert error={job.error} />
        )}
        <Link to="/">Zur Stellenübersicht</Link>
      </>
    );
  const j = job.data!;
  return (
    <article>
      <p>
        <Link to="/">← Alle Stellen</Link>
      </p>
      <h1>{j.title}</h1>
      <JobFacts job={j} className="facts wide" />
      <section aria-labelledby="aufgaben">
        <h2 id="aufgaben">Ihre Aufgaben</h2>
        <RichText html={j.description} />
      </section>
      {j.requirements && (
        <section aria-labelledby="profil">
          <h2 id="profil">Ihr Profil</h2>
          <RichText html={j.requirements} />
        </section>
      )}
      {j.contact_display && (
        <section aria-labelledby="kontakt">
          <h2 id="kontakt">Ansprechpartner</h2>
          <p className="pre-line">{j.contact_display}</p>
        </section>
      )}
      <p>
        <Link className="btn primary large" to={`/stellen/${j.slug}/bewerben`}>
          Jetzt bewerben
        </Link>
      </p>
    </article>
  );
}
