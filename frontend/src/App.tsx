import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { AccountPage } from "./pages/AccountPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage, MfaSetupPage, MfaVerifyPage, PasswordChangePage } from "./pages/LoginPage";
import { AuditPage } from "./pages/admin/AuditPage";
import { LdapPage } from "./pages/admin/LdapPage";
import { OrgPage } from "./pages/admin/OrgPage";
import { RolesPage } from "./pages/admin/RolesPage";
import { SettingsPage } from "./pages/admin/SettingsPage";
import { SystemPage } from "./pages/admin/SystemPage";
import { UserDetailPage } from "./pages/admin/UserDetailPage";
import { UsersPage } from "./pages/admin/UsersPage";
import { FormFieldsPage } from "./pages/admin/FormFieldsPage";
import { PrivacyNoticesPage } from "./pages/admin/PrivacyNoticesPage";
import { SmtpPage } from "./pages/admin/SmtpPage";
import { MailIntakeConfigPage } from "./pages/admin/MailIntakePage";
import { TemplatesPage } from "./pages/admin/TemplatesPage";
import { HolidaysPage } from "./pages/admin/HolidaysPage";
import { TaskRulesPage } from "./pages/admin/TaskRulesPage";
import { ApplicationDetailPage } from "./pages/work/ApplicationDetailPage";
import { ContactSignaturesPage } from "./pages/work/ContactSignaturesPage";
import { CalendarPage } from "./pages/work/CalendarPage";
import { ApplicationsPage } from "./pages/work/ApplicationsPage";
import { JobDetailPage } from "./pages/work/JobDetailPage";
import { JobEditPage } from "./pages/work/JobEditPage";
import { JobsPage } from "./pages/work/JobsPage";
import { ManualIntakePage } from "./pages/work/ManualIntakePage";
import { MailDetailPage, MailInboxPage } from "./pages/work/MailInboxPage";
import { PoolPage } from "./pages/work/PoolPage";
import { RetentionPage } from "./pages/work/RetentionPage";
import { StatsPage } from "./pages/work/StatsPage";
import { ApprovalRulesPage } from "./pages/admin/ApprovalRulesPage";
import { RetentionRulesPage } from "./pages/admin/RetentionRulesPage";

// Software-Info und Handbuch enthalten umfangreiche Texte und werden erst bei Bedarf geladen.
const SoftwareInfoPage = lazy(() => import("./pages/info/SoftwareInfoPage"));
const HandbookPage = lazy(() => import("./pages/info/HandbookPage"));

function Guard({ perm, children }: { perm: string; children: React.ReactElement }) {
  const { can } = useAuth();
  return can(perm) ? children : <Navigate to="/" replace />;
}

export function App() {
  const { me, loading } = useAuth();
  if (loading)
    return (
      <div className="auth-page">
        <Loading />
      </div>
    );
  if (!me) return <LoginPage />;
  if (me.session_stage === "password_change_required") return <PasswordChangePage />;
  if (me.session_stage === "mfa_setup_required") return <MfaSetupPage />;
  if (me.session_stage === "mfa_required") return <MfaVerifyPage />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="konto" element={<AccountPage />} />
        <Route
          path="admin/software-info"
          element={
            <Suspense fallback={<Loading />}>
              <SoftwareInfoPage />
            </Suspense>
          }
        />
        <Route
          path="admin/handbuch/:book?"
          element={
            <Suspense fallback={<Loading />}>
              <HandbookPage />
            </Suspense>
          }
        />
        <Route
          path="admin/benutzer"
          element={
            <Guard perm="system.users.manage">
              <UsersPage />
            </Guard>
          }
        />
        <Route
          path="admin/benutzer/:id"
          element={
            <Guard perm="system.users.manage">
              <UserDetailPage />
            </Guard>
          }
        />
        <Route
          path="admin/rollen"
          element={
            <Guard perm="system.roles.manage">
              <RolesPage />
            </Guard>
          }
        />
        <Route
          path="admin/organisation"
          element={
            <Guard perm="system.org.manage">
              <OrgPage />
            </Guard>
          }
        />
        <Route
          path="admin/ldap"
          element={
            <Guard perm="system.ldap.manage">
              <LdapPage />
            </Guard>
          }
        />
        <Route
          path="admin/einstellungen"
          element={
            <Guard perm="system.settings.manage">
              <SettingsPage />
            </Guard>
          }
        />
        <Route
          path="admin/protokoll"
          element={
            <Guard perm="audit.read">
              <AuditPage />
            </Guard>
          }
        />
        <Route
          path="admin/system"
          element={
            <Guard perm="system.info.read">
              <SystemPage />
            </Guard>
          }
        />
        <Route
          path="kalender"
          element={
            <Guard perm="application.list_summary">
              <CalendarPage />
            </Guard>
          }
        />
        <Route
          path="admin/feiertage"
          element={
            <Guard perm="system.holidays.manage">
              <HolidaysPage />
            </Guard>
          }
        />
        <Route
          path="admin/fristen"
          element={
            <Guard perm="config.escalation.manage">
              <TaskRulesPage />
            </Guard>
          }
        />
        <Route
          path="bewerbungen"
          element={
            <Guard perm="application.list_summary">
              <ApplicationsPage />
            </Guard>
          }
        />
        <Route
          path="e-mail-eingang"
          element={
            <Guard perm="application.mail_intake">
              <MailInboxPage />
            </Guard>
          }
        />
        <Route
          path="e-mail-eingang/:id"
          element={
            <Guard perm="application.mail_intake">
              <MailDetailPage />
            </Guard>
          }
        />
        <Route
          path="bewerbungen/erfassen"
          element={
            <Guard perm="application.create_manual">
              <ManualIntakePage />
            </Guard>
          }
        />
        <Route
          path="bewerbungen/:id"
          element={
            <Guard perm="application.read">
              <ApplicationDetailPage />
            </Guard>
          }
        />
        <Route
          path="stellen"
          element={
            <Guard perm="job.read">
              <JobsPage />
            </Guard>
          }
        />
        <Route
          path="stellen/neu"
          element={
            <Guard perm="job.manage">
              <JobEditPage />
            </Guard>
          }
        />
        <Route
          path="stellen/signaturen"
          element={
            <Guard perm="job.contact_signatures">
              <ContactSignaturesPage />
            </Guard>
          }
        />
        <Route
          path="stellen/:id"
          element={
            <Guard perm="job.read">
              <JobDetailPage />
            </Guard>
          }
        />
        <Route
          path="stellen/:id/bearbeiten"
          element={
            <Guard perm="job.manage">
              <JobEditPage />
            </Guard>
          }
        />
        <Route
          path="admin/e-mail"
          element={
            <Guard perm="system.smtp.manage">
              <SmtpPage />
            </Guard>
          }
        />
        <Route
          path="admin/e-mail-eingang"
          element={
            <Guard perm="system.mail_intake.manage">
              <MailIntakeConfigPage />
            </Guard>
          }
        />
        <Route
          path="admin/vorlagen"
          element={
            <Guard perm="config.templates.manage">
              <TemplatesPage />
            </Guard>
          }
        />
        <Route
          path="admin/formularfelder"
          element={
            <Guard perm="config.form.manage">
              <FormFieldsPage />
            </Guard>
          }
        />
        <Route
          path="admin/datenschutz"
          element={
            <Guard perm="config.privacy_notices.manage">
              <PrivacyNoticesPage />
            </Guard>
          }
        />
        <Route
          path="pool"
          element={
            <Guard perm="pool.read">
              <PoolPage />
            </Guard>
          }
        />
        <Route
          path="auswertungen"
          element={
            <Guard perm="stats.read">
              <StatsPage />
            </Guard>
          }
        />
        <Route
          path="loeschuebersicht"
          element={
            <Guard perm="retention.read">
              <RetentionPage />
            </Guard>
          }
        />
        <Route
          path="admin/aufbewahrung"
          element={
            <Guard perm="config.retention.manage">
              <RetentionRulesPage />
            </Guard>
          }
        />
        <Route
          path="admin/beteiligung"
          element={
            <Guard perm="config.approvals.manage">
              <ApprovalRulesPage />
            </Guard>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
