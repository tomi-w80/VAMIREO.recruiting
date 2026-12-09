import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Logo } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";

export const ADMIN_NAV: { to: string; label: string; perm: string }[] = [
  { to: "/admin/benutzer", label: "Benutzer", perm: "system.users.manage" },
  { to: "/admin/rollen", label: "Rollen und Rechte", perm: "system.roles.manage" },
  { to: "/admin/organisation", label: "Organisation", perm: "system.org.manage" },
  { to: "/admin/ldap", label: "LDAP / Active Directory", perm: "system.ldap.manage" },
  { to: "/admin/einstellungen", label: "Einstellungen", perm: "system.settings.manage" },
  { to: "/admin/e-mail", label: "E-Mail-Versand", perm: "system.smtp.manage" },
  { to: "/admin/vorlagen", label: "E-Mail-Vorlagen", perm: "config.templates.manage" },
  { to: "/admin/formularfelder", label: "Formularfelder", perm: "config.form.manage" },
  { to: "/admin/datenschutz", label: "Datenschutzhinweise", perm: "config.privacy_notices.manage" },
  { to: "/admin/protokoll", label: "Audit-Protokoll", perm: "audit.read" },
  { to: "/admin/system", label: "Systeminformationen", perm: "system.info.read" },
];

export const WORK_NAV: { to: string; label: string; perm: string }[] = [
  { to: "/bewerbungen", label: "Bewerbungen", perm: "application.list_summary" },
  { to: "/bewerbungen/erfassen", label: "Bewerbung erfassen", perm: "application.create_manual" },
  { to: "/stellen", label: "Stellen", perm: "job.read" },
];

export function Layout() {
  const { me, logout, can, branding } = useAuth();
  const adminItems = ADMIN_NAV.filter((i) => can(i.perm));
  const workItems = WORK_NAV.filter((i) => can(i.perm));
  return (
    <div className="shell">
      <a className="skip-link" href="#inhalt">
        Zum Inhalt springen
      </a>
      <aside className="sidebar">
        <div className="brand">
          <Logo />
        </div>
        <nav className="nav" aria-label="Hauptnavigation">
          <NavLink to="/" end>
            Übersicht
          </NavLink>
          <NavLink to="/konto">Mein Konto</NavLink>
          {workItems.length > 0 && <div className="nav-section">Arbeitsbereich</div>}
          {workItems.map((i) => (
            <NavLink key={i.to} to={i.to} end>
              {i.label}
            </NavLink>
          ))}
          {adminItems.length > 0 && <div className="nav-section">Administration</div>}
          {adminItems.map((i) => (
            <NavLink key={i.to} to={i.to}>
              {i.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot muted">
          {branding?.product_name} {branding?.version}
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <span className="muted">
            Angemeldet als <strong>{me?.user.display_name}</strong>
            {me?.user.account_type === "ldap" ? " (Verzeichnis)" : " (lokal)"}
          </span>
          <ThemeToggle />
          <button className="btn small" onClick={() => void logout()}>
            Abmelden
          </button>
        </header>
        <main id="inhalt" className="content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
