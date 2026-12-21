import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import {
  Link,
  Navigate,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import { portalPath, type PortalIcon, type PortalLink } from "../api/portalLinks";
import { portalApi, type Company, type PortalInfo } from "./api";
import { ConsentPage } from "./ConsentPage";
import { LegalPage } from "./LegalPage";
import { ApplyPage } from "./ApplyPage";
import { JobListPage } from "./JobListPage";
import { JobPage } from "./JobPage";

/**
 * Rahmen des Karriereportals wie die Website der Gesellschaft (0.5.1, ausgebaut 0.5.7): weißer Kopf mit
 * Logo, hellblaues Band mit Verweisen und Suche, linke Seitennavigation, warmgrauer Inhalt, Fußzeile
 * in Braun und Grün. Die Verweise pflegt die Administration unter sys → Einstellungen → Karriereportal.
 * Schriften und Bilder sind lokal; es werden keine Ressourcen der Website nachgeladen.
 */
export function PortalApp() {
  const branding = useQuery({ queryKey: ["branding"], queryFn: portalApi.branding, staleTime: 300_000 });
  const info = useQuery({ queryKey: ["info"], queryFn: portalApi.info, staleTime: 60_000 });
  const d = info.data;
  const company = d?.company ?? null;
  const location = useLocation();
  useEffect(() => {
    if (branding.data)
      document.documentElement.style.setProperty("--brand-override", branding.data.primary_color);
  }, [branding.data]);
  useEffect(() => {
    // Nach jedem Seitenwechsel den Fokus auf den Inhalt setzen (Screenreader, Tastatur).
    document.getElementById("inhalt")?.focus({ preventScroll: false });
  }, [location.pathname]);
  const style = d ? ({ "--portal-accent": d.accent_color } as CSSProperties) : undefined;
  const hasSidebar =
    !!d &&
    (d.sidebar_links.length > 0 ||
      d.sidebar_box_links.length > 0 ||
      !!d.sidebar_image_url ||
      !!d.sidebar_heading);
  return (
    <div className="portal" style={style}>
      <a className="skip-link" href="#inhalt">
        Zum Inhalt springen
      </a>
      <div className="portal-page">
        <header className="portal-head">
          <div className="portal-head-inner">
            <Link to="/" className="portal-brand" aria-label="Zur Stellenübersicht">
              {d?.logo_url ? (
                <img className="portal-logo" src={d.logo_url} alt={company?.name ?? "Logo"} />
              ) : branding.data ? (
                <span className={`logo-frame ${branding.data.logo_custom ? "custom" : "original"}`}>
                  <img src={branding.data.logo_url} alt={branding.data.product_name} />
                </span>
              ) : (
                <span className="logo-frame" aria-hidden="true" />
              )}
            </Link>
            {d?.header_contact && (
              <>
                <div className="portal-company">
                  {company && <span className="portal-company-name">{company.name}</span>}
                  <span className="portal-title">Karriere</span>
                </div>
                {company && <CompanyContact company={company} />}
              </>
            )}
          </div>
          <nav className="portal-band" aria-label="Hauptnavigation">
            {d?.home_url && (
              <a className="portal-home" href={d.home_url}>
                <span className="portal-home-dots" aria-hidden="true" />
                Startseite
              </a>
            )}
            <ul>
              {d && d.band_links.length > 0 ? (
                d.band_links.map((l, i) => (
                  <li key={i}>
                    <SiteLink link={l} />
                  </li>
                ))
              ) : (
                <>
                  <li>
                    <NavLink to="/" end>
                      Stellenangebote
                    </NavLink>
                  </li>
                  {d?.initiative_enabled && (
                    <li>
                      <NavLink to="/initiativbewerbung">Initiativbewerbung</NavLink>
                    </li>
                  )}
                </>
              )}
            </ul>
            <PortalSearch />
          </nav>
        </header>
        <div className={hasSidebar ? "portal-body with-side" : "portal-body"}>
          {hasSidebar && d && <PortalSidebar info={d} />}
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
        </div>
        <footer className="portal-foot">
          <nav aria-label="Weitere Verweise" className="portal-legal">
            <ul>
              {d && d.footer_links.length > 0 ? (
                d.footer_links.map((l, i) => (
                  <li key={i}>
                    <SiteLink link={l}>
                      {l.icon && <PortalIconSvg icon={l.icon} />}
                      {l.label}
                    </SiteLink>
                  </li>
                ))
              ) : (
                <li>
                  <Link to="/">Stellenangebote</Link>
                </li>
              )}
              {d?.imprint_available && (
                <li>
                  <Link to="/impressum">
                    <PortalIconSvg icon="info" />
                    Impressum
                  </Link>
                </li>
              )}
              {d?.privacy_available && (
                <li>
                  <Link to="/datenschutz">
                    <PortalIconSvg icon="paragraf" />
                    Datenschutz
                  </Link>
                </li>
              )}
            </ul>
          </nav>
          {company && <p className="portal-copy">© {company.name}</p>}
        </footer>
      </div>
    </div>
  );
}

/** Verweis aus den Einstellungen: Ziele im Portal selbst werden intern geöffnet und hervorgehoben. */
function SiteLink({ link, children }: { link: PortalLink; children?: ReactNode }) {
  const path = portalPath(link.url);
  if (path !== null)
    return (
      <NavLink to={path} end={path !== "/"}>
        {children ?? link.label}
      </NavLink>
    );
  return <a href={link.url}>{children ?? link.label}</a>;
}

/** Linke Seitennavigation wie auf der Website (Bild, Überschrift, Verweise, hervorgehobene Kästen). */
function PortalSidebar({ info }: { info: PortalInfo }) {
  return (
    <nav className="portal-side" aria-label={info.sidebar_heading || "Seitennavigation"}>
      {info.sidebar_image_url && <img className="portal-side-image" src={info.sidebar_image_url} alt="" />}
      {info.sidebar_heading && (
        <p className="portal-side-heading" aria-hidden="true">
          {info.sidebar_heading}
        </p>
      )}
      {info.sidebar_links.length > 0 && (
        <ul className="portal-side-links">
          {info.sidebar_links.map((l, i) => (
            <li key={i}>
              <SiteLink link={l} />
            </li>
          ))}
        </ul>
      )}
      {info.sidebar_box_links.length > 0 && (
        <ul className="portal-side-box">
          {info.sidebar_box_links.map((l, i) => (
            <li key={i}>
              <SiteLink link={l} />
            </li>
          ))}
        </ul>
      )}
    </nav>
  );
}

/**
 * Suche im grünen Kasten des Bands. Auf der Stellenübersicht filtert sie sofort (Parameter q in der
 * Adresse), auf anderen Seiten führt Enter zur gefilterten Übersicht.
 */
function PortalSearch() {
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const onList = location.pathname === "/";
  const [draft, setDraft] = useState("");
  const value = onList ? (params.get("q") ?? "") : draft;
  return (
    <form
      className="portal-search"
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        if (!onList) navigate(value.trim() ? `/?q=${encodeURIComponent(value.trim())}` : "/");
      }}
    >
      <label htmlFor="portal-suche">
        <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d="M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5L21 21" />
        </svg>
        Suche
      </label>
      <input
        id="portal-suche"
        type="search"
        value={value}
        autoComplete="off"
        onChange={(e) => {
          const v = e.target.value;
          if (onList) setParams(v ? { q: v } : {}, { replace: true });
          else setDraft(v);
        }}
      />
    </form>
  );
}

const ICON_PATHS: Record<Exclude<PortalIcon, "paragraf">, string> = {
  frage:
    "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17.5h.01",
  telefon: "M5 4h3l2 5-2.5 1.5a11 11 0 0 0 6 6L15 14l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z",
  auto: "M5 16v-5l2-5h10l2 5v5M3 16h18v3H3zM7 19v1M17 19v1M5 11h14M7.5 13.5h.01M16.5 13.5h.01",
  fahne: "M5 21V4M5 4h11l-2 4 2 4H5",
  dokument: "M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8zM14 3v5h5M9 13h6M9 17h4",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5h.01",
  brief: "M3 6h18v12H3zM3 6l9 7 9-7",
  haus: "M3 11l9-7 9 7M5 9.5V20h5v-6h4v6h5V9.5",
};

/** Schmückendes Symbol vor Verweisen der Fußzeile (wie auf der Website); für Screenreader verborgen. */
function PortalIconSvg({ icon }: { icon: PortalIcon }) {
  return (
    <svg className="portal-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      {icon === "paragraf" ? (
        <text x="12" y="19" textAnchor="middle" fontSize="20" fontWeight="700">
          §
        </text>
      ) : (
        <path d={ICON_PATHS[icon]} />
      )}
    </svg>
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
