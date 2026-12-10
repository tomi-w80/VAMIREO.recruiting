import { useQuery } from "@tanstack/react-query";
import { useEffect, type CSSProperties } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { portalApi, type Company } from "./api";
import { ConsentPage } from "./ConsentPage";
import { LegalPage } from "./LegalPage";
import { ApplyPage } from "./ApplyPage";
import { JobListPage } from "./JobListPage";
import { JobPage } from "./JobPage";

/**
 * Rahmen des Karriereportals im Stil der Website der Gesellschaft (0.5.1): weißer Kopf mit Logo,
 * hellblaues Navigationsband, warmgrauer Inhaltsbereich, Fußzeile mit Rechtstexten.
 * Alle Farben und Schriften sind lokal; es werden keine Ressourcen der Website nachgeladen.
 */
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
  const style = info.data ? ({ "--portal-accent": info.data.accent_color } as CSSProperties) : undefined;
  return (
    <div className="portal" style={style}>
      <a className="skip-link" href="#inhalt">
        Zum Inhalt springen
      </a>
      <header className="portal-head">
        <div className="portal-head-inner">
          <Link to="/" className="portal-brand" aria-label="Zur Stellenübersicht">
            {info.data?.logo_url ? (
              <img className="portal-logo" src={info.data.logo_url} alt={company?.name ?? "Logo"} />
            ) : branding.data ? (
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
        </div>
        <nav className="portal-band" aria-label="Hauptnavigation">
          <ul>
            <li>
              <NavLink to="/" end>
                Stellenangebote
              </NavLink>
            </li>
            {info.data?.initiative_enabled && (
              <li>
                <NavLink to="/initiativbewerbung">Initiativbewerbung</NavLink>
              </li>
            )}
          </ul>
        </nav>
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
      <footer className="portal-foot">
        <nav aria-label="Rechtliches" className="portal-legal">
          <ul>
            <li>
              <Link to="/">Stellenangebote</Link>
            </li>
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
        <p className="portal-copy">
          {company ? `© ${company.name} · ` : ""}Bewerbungen werden ausschließlich von berechtigten Personen
          bearbeitet.
        </p>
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
