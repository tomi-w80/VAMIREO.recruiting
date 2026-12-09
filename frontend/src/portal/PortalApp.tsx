import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { portalApi } from "./api";
import { ApplyPage } from "./ApplyPage";
import { JobListPage } from "./JobListPage";
import { JobPage } from "./JobPage";

export function PortalApp() {
  const branding = useQuery({ queryKey: ["branding"], queryFn: portalApi.branding, staleTime: 300_000 });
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
        <span className="portal-title">Karriere</span>
      </header>
      <main id="inhalt" className="portal-main" tabIndex={-1}>
        <Routes>
          <Route index element={<JobListPage />} />
          <Route path="stellen/:slug" element={<JobPage />} />
          <Route path="stellen/:slug/bewerben" element={<ApplyPage />} />
          <Route path="initiativbewerbung" element={<ApplyPage initiative />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="portal-foot muted">
        <span>Bewerbungen werden ausschließlich von berechtigten Personen bearbeitet.</span>
      </footer>
    </div>
  );
}
