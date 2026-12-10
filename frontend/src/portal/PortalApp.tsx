import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { portalApi, type Company } from "./api";
import { ConsentPage } from "./ConsentPage";
import { LegalPage } from "./LegalPage";
import { ApplyPage } from "./ApplyPage";
import { JobListPage } from "./JobListPage";
import { JobPage } from "./JobPage";

export function PortalApp() {
  const branding = useQuery({ queryKey: ["branding"], queryFn: portalApi.branding, staleTime: 300_000 });
  const info = useQuery({ queryKey: ["info"], queryFn: portalApi.info, staleTime: 60_000 });
  const company = info.data?.company ?? null;
  const location = useLocation();
  useEffect(() => {
    if (branding.data)
      document.documentElement.style.setProperty("--brand-override", branding.data.primary_color);
  }, [branding.data]);
  useEffect(() => {
    // Nach jedem Seitenwechsel den Fokus auf den Inhalt setzen (Screenreader, Tastatur).
    document.getElementById("inhalt")?.focus({ preventScroll: false });
  }, [location.pathname]);
  return (
    <div className="portal">
      <a className="skip-link" href="#inhalt">
        Zum Inhalt springen
      </a>
      <header className="portal-head">
        <Link to="/" className="portal-brand" aria-label="Zur Stellenübersicht">
          {branding.data ? (
            <span className={`logo-frame ${branding.data.logo_custom ? "custom" : "original"}`}>
              <img src={branding.data.logo_url} alt={branding.data.product_name} />
            </span>
          ) : (
            <span className="logo-frame" aria-hidden="true" />
          )}
        </Link>
        <div className="portal-company">
          {company && <span className="portal-company-name">{company.name}</span>}
          <span className="portal-title">Karriere</span>
        </div>
        {company && <CompanyContact company={company} />}
      </header>
      <main id="inhalt" className="portal-main" tabIndex={-1}>
        <Routes>
          <Route index element={<JobListPage />} />
          <Route path="stellen/:slug" element={<JobPage />} />
          <Route path="stellen/:slug/bewerben" element={<ApplyPage />} />
          <Route path="initiativbewerbung" element={<ApplyPage initiative />} />
          <Route path="impressum" element={<LegalPage kind="impressum" />} />
          <Route path="datenschutz" element={<LegalPage kind="datenschutz" />} />
          <Route path="einwilligung/:token" element={<ConsentPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="portal-foot muted">
        <span>
          {company ? `© ${company.name} · ` : ""}Bewerbungen werden ausschließlich von berechtigten Personen
          bearbeitet.
        </span>
        <nav aria-label="Rechtliches" className="portal-legal">
          <ul>
            {info.data?.imprint_available && (
              <li>
                <Link to="/impressum">Impressum</Link>
              </li>
            )}
            {info.data?.privacy_available && (
              <li>
                <Link to="/datenschutz">Datenschutz</Link>
              </li>
            )}
          </ul>
        </nav>
      </footer>
    </div>
  );
}

/** Anschrift und Kontakt der Gesellschaft (Organisation → Gesellschaft, siehe sys → Organisation). */
function CompanyContact({ company }: { company: Company }) {
  const place = [company.postal_code, company.city].filter(Boolean).join(" ");
  const address = [company.street, place].filter(Boolean).join(", ");
  if (!address && !company.phone && !company.email && !company.website) return null;
  return (
    <address className="portal-contact">
      {address && <span>{address}</span>}
      {company.phone && (
        <span>
          Telefon <a href={`tel:${company.phone.replace(/[^+0-9]/g, "")}`}>{company.phone}</a>
        </span>
      )}
      {company.email && (
        <span>
          <a href={`mailto:${company.email}`}>{company.email}</a>
        </span>
      )}
      {company.website && (
        <span>
          <a href={company.website} rel="noopener noreferrer">
            {company.website.replace(/^https?:\/\//, "")}
          </a>
        </span>
      )}
    </address>
  );
}
