import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ADMIN_NAV } from "../components/shell/nav";
import { SCOPE_LABELS } from "../components/format";
import { Alert } from "../components/ui";
import { DashboardCards } from "./work/DashboardCards";
import { MailInboxNotice } from "./work/MailInboxPage";
import { WorkOverview } from "./work/WorkOverview";

export function HomePage() {
  const { me, can } = useAuth();
  if (!me) return null;
  const adminItems = ADMIN_NAV.filter((i) => !i.perm || can(i.perm));
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Willkommen, {me.user.first_name}</h1>
          <p className="muted">Digitales Bewerbermanagement</p>
        </div>
      </div>

      {me.grants.length === 0 && (
        <Alert kind="info">
          Ihrem Konto sind noch keine Rollen zugewiesen. Die Zuweisung erfolgt durch die Benutzerverwaltung
          von VAMIREO.recruiting. Bis dahin stehen Ihnen keine fachlichen Funktionen zur Verfügung.
        </Alert>
      )}

      {can("application.mail_intake") && <MailInboxNotice />}
      <DashboardCards />
      <WorkOverview />

      <div className="grid grid-2">
        <section className="card" aria-labelledby="rollen">
          <h2 id="rollen">Ihre Rollen</h2>
          {me.grants.length === 0 ? (
            <p className="muted">Keine Rollen zugewiesen.</p>
          ) : (
            <ul>
              {me.grants.map((g, i) => (
                <li key={i}>
                  <strong>{g.role_name}</strong> <span className="muted">– {SCOPE_LABELS[g.scope_type]}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {adminItems.length > 0 && (
          <section className="card" aria-labelledby="admin">
            <h2 id="admin">Administration</h2>
            <ul>
              {adminItems.map((i) => (
                <li key={i.to}>
                  <Link to={i.to}>{i.label}</Link>
                </li>
              ))}
            </ul>
            {!me.has_business_role && (
              <p className="muted">
                Administrationsrechte umfassen keinen Zugriff auf Bewerbungen oder Bewerberdaten.
              </p>
            )}
          </section>
        )}
      </div>
    </>
  );
}
