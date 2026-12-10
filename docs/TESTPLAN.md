# Testplan – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.4.0 (Phasen 1 bis 4) |
| Stand | 10.12.2026 |
| Bezug | Pflichtenheft §30, `ANFORDERUNGSMATRIX.md` |
| Ergebnisse | `TESTREPORT.md` |

## 1. Grundsätze

- **Nur fiktive Daten.** Fixtures, Demodaten und Test-AD enthalten ausschließlich erfundene Personen. E-Mail-Adressen liegen unter `example.invalid` (interne Konten) bzw. `example.org` (Bewerberadressen; die E-Mail-Prüfung lehnt die reservierte Endung `.invalid` als nicht zustellbar ab). Mails verlassen die Testumgebung nicht: Mailpit bzw. ein lokaler SMTP-Testserver nimmt sie an. Es gibt keinen Import realer Daten.
- **Echte Dienste statt Mocks.** Integrations- und API-Tests laufen gegen PostgreSQL 17, ein Samba-AD mit TLS und ab 0.2.0 gegen einen echten ClamAV (`clamd`) mit EICAR-Testdatei. Datenbank, Rechteprüfung und LDAP-Protokoll werden nicht durch Attrappen ersetzt.
- **Simulation kennzeichnen.** Tests gegen den Samba-Testcontainer, Mailpit und den lokalen SMTP-Testserver (`tests/smtp_server.py`, aiosmtpd) gelten als **Simulation** (§30.1). ClamAV ist keine Simulation, läuft in den Tests aber ohne Signaturaktualisierung. Für die Abnahme sind die mit „R“ markierten Fälle zusätzlich in der Testumgebung des Auftraggebers auszuführen (OE-24).
- **Kein Test gilt als bestanden, der nicht ausgeführt wurde.** Übersprungene Tests (z. B. Test-AD nicht erreichbar) erscheinen im Report als *nicht ausgeführt*. In der CI sind Test-AD und ClamAV Pflicht (`RECRUITING_TEST_REQUIRE_LDAP=1`, `RECRUITING_TEST_REQUIRE_CLAMAV=1`): Fehlt einer der Dienste, schlagen die Tests fehl statt übersprungen zu werden.
- **Abnahmetests sind markiert.** Backend-Tests tragen `@pytest.mark.at("AT-xx")`, Playwright-Tests nennen die AT-Nummer im Titel.

## 2. Testebenen und Werkzeuge

| Ebene | Werkzeug | Ort | Umgebung |
|---|---|---|---|
| Unit (U) | pytest | `backend/tests/unit` | ohne Dienste bzw. mit Test-DB |
| API (A) | pytest + FastAPI-TestClient | `backend/tests/api` | PostgreSQL (eigene Datenbank je Testlauf) |
| Integration LDAP (I) | pytest + ldap3 | `backend/tests/ldap` | Samba-AD-Testcontainer mit Test-CA (Simulation) |
| Integration ClamAV, SMTP | pytest | `backend/tests/api/test_intake.py`, `test_mail.py` | `clamd` auf Port 13310; SMTP-Testserver mit eigener Test-CA (Simulation) |
| Frontend-Unit | Vitest | `frontend/src/**/*.test.ts` | Node |
| End-to-End (E) | Playwright (Chromium) | `e2e/tests` | vollständiger Compose-Stack mit `compose.test.yaml` (Test-AD, Mailpit) über den Proxy |
| Barrierefreiheit | @axe-core/playwright 4.14.1 (WCAG 2.0/2.1/2.2 A und AA) und Tastaturtest | `e2e/tests/phase2.spec.ts` | E2E-Stack |
| Parallelbetrieb | `scripts/check-parallel.sh` | CI-Job `e2e` | E2E-Stack plus Fremdprojekt `scripts/parallel/fremdprojekt.compose.yaml` |
| Statische Prüfung | ruff, mypy, ESLint, Prettier, tsc | – | – |
| Abhängigkeiten / Images | pip-audit, npm audit, Trivy | CI | – |
| Policy-Abdeckung | pytest | `backend/tests/api/test_policy_coverage.py` | – |

**Policy-Abdeckungstest:** Er durchläuft alle registrierten Routen. Jeder interne Endpunkt muss eine Berechtigungsprüfung aus `app/authz` tragen. Verwaltungsendpunkte müssen Systemrechte verlangen, Bewerbungsendpunkte objektbezogene Rechte. Ein neuer Endpunkt ohne Prüfung lässt den Test fehlschlagen.

## 3. Testumgebung

### 3.1 Backend

```bash
docker compose -f compose.dev.yaml up -d db test-ad
```

```bash
docker run -d --name vr-clamav -e CLAMAV_NO_FRESHCLAMD=true -p 127.0.0.1:13310:3310 clamav/clamav:1.4
```

```bash
cd backend && pip install -e ".[dev]" && pytest -q -rs
```

- `RECRUITING_TEST_DB_ADMIN_URL` zeigt auf einen PostgreSQL-Superuser (Standard `postgresql+psycopg://postgres:postgres@127.0.0.1:15432/postgres`). Jeder Lauf legt eine eigene Datenbank an, führt alle Migrationen aus und verwendet die eingeschränkte Anwendungsrolle `recruiting_app` wie in Produktion.
- Das Test-AD (`deploy/test-ad`) erzeugt beim Start eine Test-CA, ein Serverzertifikat für `test-ad`/`localhost` und eine fremde CA für Negativtests. Fiktive Konten: `erika.musterfrau`, `lena.beispiel` (Gruppe), `ohne.gruppe`, `gesperrt.konto` (deaktiviert), `verschachtelt.konto` (über Untergruppe).

- ClamAV braucht nach dem Start ein bis zwei Minuten, bis `clamd` bereit ist. Ohne erreichbaren ClamAV werden die Virenprüfungstests übersprungen, in der CI schlagen sie fehl.

### 3.2 End-to-End

```bash
docker compose -f compose.yaml -f compose.test.yaml up -d --wait
```

```bash
docker compose -f compose.yaml -f compose.test.yaml exec -T backend recruiting-cli create-admin --username admin --first-name Test --last-name Administrator --password-stdin
```

```bash
cd e2e && npm ci && E2E_ADMIN_PASSWORD='<Passwort>' npx playwright test --trace off
```

- Die Suite braucht einen **leeren** Stack (frische Volumes) und einen Administrator **ohne** eingerichtete Zwei-Faktor-Anmeldung. Sie richtet diese selbst ein.
- Die Dateien laufen in fester Reihenfolge: `phase1.spec.ts` richtet die Zwei-Faktor-Anmeldung ein und speichert das TOTP-Geheimnis und die unbenutzten Wiederherstellungscodes in `e2e/.state/admin.json` (nicht versioniert); `phase2.spec.ts` meldet sich damit an.
- `compose.test.yaml` ergänzt Test-AD und Mailpit (Simulation) und schaltet die Signaturaktualisierung von ClamAV ab. Die Mailpit-API ist unter `127.0.0.1:18025` erreichbar.
- `E2E_BASE_URL` (Standard `http://127.0.0.1:8480`) zeigt auf den Proxy.

### 3.3 Parallelbetrieb (AT-35)

```bash
scripts/check-parallel.sh -f compose.yaml -f compose.test.yaml
```

Das Skript prüft, dass alle Container, Netze und Volumes projektbezogen benannt sind und kein `container_name` gesetzt ist. Danach startet es ein Fremdprojekt mit eigener Datenbank und eigenem Redis, startet VAMIREO.recruiting neu und prüft, dass die Fremdcontainer nicht neu gestartet wurden und ihre Daten erhalten sind.

## 4. Abnahmetests Phase 1

| AT | Inhalt | Automatisierte Tests | Umgebung |
|---|---|---|---|
| AT-18 | Anmeldung mit Domänen-Zugangsdaten | `test_first_login_creates_profile_without_rights`, `test_ldap_login_with_internal_role` | S, R |
| AT-19 | Deaktiviertes AD-Konto abgewiesen | `test_disabled_ad_account_is_rejected` | S, R |
| AT-38 | Lokale Konten mit gleicher Rechteprüfung | `test_local_login_and_internal_rights`, `test_new_local_user_has_no_rights_and_must_change_password`, E2E „Benutzer anlegen …“ | S |
| AT-42 | Administrator ohne fachliche Rolle sieht keine Bewerberdaten | `test_admin_without_business_role_has_no_applicant_access`, E2E „Administrator: Pflicht zur Zwei-Faktor-Anmeldung …“ | S |
| AT-46 | Verschlüsselte Verbindung, Verbindungs-/Benutzer-/Gruppentest | `test_connection_test_is_encrypted_and_successful`, `test_user_test_checks_group` | S, R |
| AT-47 | Gruppenmitglied kann sich anmelden | `test_first_login_creates_profile_without_rights` | S, R |
| AT-48 | Kein Gruppenmitglied → abgewiesen | `test_user_without_group_is_rejected` | S, R |
| AT-49 | Profil bei Erstanmeldung, ohne Rechte | `test_first_login_creates_profile_without_rights` | S, R |
| AT-50 | Rollen nur intern, keine AD-Rollenzuordnung | `test_ldap_login_with_internal_role`, `test_role_grant_and_revoke_effective_on_next_request`, E2E „Benutzer anlegen …“ | S |
| AT-51 | Entfernung aus der Gruppe wirkt nach Prüfintervall | `test_removed_from_group_loses_access_after_interval` (Intervallablauf simuliert), `test_background_job_revokes_sessions` | S, R |
| AT-52 | Deaktivierung im AD: keine neue Anmeldung, Sitzung endet | `test_disabled_account_new_login_denied_and_session_ended` | S, R |
| AT-53 | AD nicht erreichbar: lokaler Admin weiter möglich, LDAP gesperrt | `test_ldap_unreachable` (Nichterreichbarkeit über falschen Port simuliert) | S, R |
| AT-54 | LDAP-Konfiguration ohne Neustart wirksam | `test_config_change_takes_effect_without_restart` | S |
| AT-55 | Unabhängig von VAMIREO.erp/doku | `test_ldap_login_needs_no_other_vamireo_application` (Teilnachweis) | R |
| AT-56 | Ungültige Zertifikate abgewiesen | `test_untrusted_certificate_is_rejected`, `test_hostname_mismatch_is_rejected`, `test_ldap_has_no_option_to_disable_certificate_check`, ab 0.2.0 `test_expired_server_certificate_is_rejected` | S, R |
| AT-57 | Mehrere Rollen, Einheiten, Stellvertretungen | `test_multiple_roles_combine_per_scope`, `test_deputy_sees_assignments_of_represented_person`, `test_assigned_scope_via_org_unit_membership` | S |
| AT-58 | Attributsync überschreibt keine internen Daten | `test_attribute_sync_keeps_internal_roles` | S |
| AT-59 | Entzug wirkt bei der nächsten Anfrage | `test_role_grant_and_revoke_effective_on_next_request`, E2E „Benutzer anlegen …“ | S |
| AT-60 | Kein Zugriff ohne Recht, auch nicht per API | `test_user_without_role_has_no_access_even_via_api`, `test_every_internal_endpoint_is_authorized`, `test_foreign_application_by_url_is_not_disclosed` | S |
| AT-61 | Interne Deaktivierung hat Vorrang | `test_internal_deactivation_ends_session`, `test_internal_deactivation_beats_ad_group` | S |
| AT-10 (Basis) | Fremde Bewerbung per URL nicht abrufbar | `test_foreign_application_by_url_is_not_disclosed`, `test_assigned_scope_only_sees_active_assignments` | S |
| AT-33 (vorab) | Installation in leerer Umgebung | Manuell: Stack aus leerem Zustand gebaut und gestartet, alle Dienste `healthy` | S |
| AT-35 (vorab) | Parallelbetrieb ohne Konflikte | ab 0.2.0 `scripts/check-parallel.sh`, siehe §4a | S, R |
| AT-36 (Teil) | Original-Logo unverändert | `test_branding_returns_original_logo`, E2E „Anmeldeseite zeigt das Original-Logo …“ (Bytevergleich) | – |

## 4a. Abnahmetests Phase 2

| AT | Inhalt | Automatisierte Tests | Umgebung |
|---|---|---|---|
| AT-01 | Onlinebewerbung vollständig | `test_full_online_intake`, E2E „Online-Bewerbung mobil …“ | S (Mailpit) |
| AT-02 | Pflichtfelder, Lebenslauf, Fehlerübersicht | `test_required_fields_and_cv`, `test_custom_form_field_required`, E2E „Online-Bewerbung mobil …“ | – |
| AT-03 | Dateityp am Inhalt, Größenlimits | `test_upload_content_validation`, `test_upload_size_limits` | – |
| AT-04 | Virenprüfung und Quarantäne | `test_virus_scan_quarantine_and_download` (EICAR, echter ClamAV) | – |
| AT-05 | Doppelabsendung erzeugt keine zweite Bewerbung | `test_idempotent_submission` | – |
| AT-06 | Eingangsbestätigung innerhalb von 60 s, Aufgabe und Benachrichtigung HR | `test_full_online_intake`, `test_confirmation_handed_over_within_60_seconds`, E2E „Online-Bewerbung mobil …“, E2E „Personalabteilung: Aufgabe …“ | S, R |
| AT-07 | SMTP-Ausfall: Bewerbung bleibt, Versand wird wiederholt | `test_smtp_outage_keeps_application_and_retries` | S, R |
| AT-08 | Manuelle Erfassung | `test_manual_intake`, E2E „Personalabteilung: Aufgabe …“ | – |
| AT-20 | Stellen: zeitgesteuert, Frist, keine Bewerbung auf inaktive Stellen | `test_scheduler_publishes_and_expires`, `test_publish_with_past_deadline_is_rejected`, `test_job_not_accepting_rejects_application` | – |
| AT-28 | Mobile Nutzung des Portals | E2E „Online-Bewerbung mobil …“ (Ansicht 390 × 844 px, axe) | – |
| AT-41 | Barrierefreiheit (WCAG 2.2 AA) | axe in allen Portal-E2E-Tests, E2E „Initiativbewerbung vollständig per Tastatur …“ | Screenreader-Test manuell, R |
| AT-43 | SMTP-Konfiguration, Testversand, Passwort nie in Antworten | `test_smtp_admin_never_returns_password`, E2E „Einrichtung durch die Administration …“ | S, R |
| AT-44 | Unterlagen nur mit Recht abrufbar | `test_download_requires_scope`, `test_virus_scan_quarantine_and_download`, E2E „Personalabteilung: Aufgabe …“ (anonymer Abruf 401) | – |
| AT-18 (Browser) | LDAP-Anmeldung im Browser | E2E „LDAP-Anmeldung im Browser …“ | S, R |
| AT-56 (Ergänzung) | Abgelaufenes Serverzertifikat | `test_expired_server_certificate_is_rejected` (lokaler TLS-Server mit abgelaufenem Zertifikat einer vertrauten CA) | S, R |
| AT-35 | Parallelbetrieb | `scripts/check-parallel.sh` (CI-Job `e2e`) | S, R |
| UI-01.2 (Teil) | Kopfzeile und Navigation im VAMIREO-Design, eigenes Profilbild | `test_workspace.py` (Organisationsname, App-Links nur wenn konfiguriert, Profilbild nur eigenes, Dateityp und Größe geprüft, CSRF), E2E „Kopfzeile: Benutzereinstellungen …“, E2E „Administrator: … Bereich „sys““ | – |

## 4b. Abnahmetests Phase 3

Alle API-Tests in `backend/tests/api/test_workflow.py`, Browser-Tests in `e2e/tests/phase3.spec.ts`.

| AT | Inhalt | Automatisierte Tests | Umgebung |
|---|---|---|---|
| AT-09 | Weiterleitung an Fachbereich | `test_assignment_decision_and_release_flow`, E2E „Personalabteilung: Kennzahlen, Tafel …“ | S (E-Mail), R |
| AT-10 | Fremde Bewerbung | `test_illegal_transitions_are_rejected` (404 ohne Zuweisung), `test_revoked_assignment_removes_access` | – |
| AT-11 | Fachbereich wählt Einladung | `test_assignment_decision_and_release_flow`, E2E „Fachbereich: Entscheidung …“ | – |
| AT-12 | Ablehnung ohne Versandrecht | `test_rejection_proposal_sends_nothing`, `test_direct_send_without_right_is_forbidden` | – |
| AT-13 | Vertagung nur mit Datum, Grund, Verantwortlichem | `test_deferral_requires_future_date_reason_and_responsible` | – |
| AT-14 | Wiedervorlage genau einmal | `test_due_follow_up_notifies_exactly_once` | – |
| AT-15 | Eskalation nach Werktagen | `test_escalation_levels_fire_once_per_level`, `test_business_days_skip_weekends_and_holidays` | – |
| AT-16 | Freigabe Einladung, Status erst nach Übergabe | `test_assignment_decision_and_release_flow`, `test_failed_rejection_keeps_status_and_can_be_cancelled`, E2E „Personalabteilung: Einladung mit Vorschau …“ | S, R |
| AT-17 | Freigabe Absage | `test_rejection_closes_procedure_after_handover` (Löschdatum ab Phase 5) | S, R |
| AT-26 | Gleichzeitige Änderungen | `test_optimistic_lock_reports_conflict` | – |
| AT-27 | Unzulässiger Statuswechsel | `test_every_illegal_status_transition_pair_is_rejected`, `test_matrix_document_matches_code`, `test_illegal_transitions_are_rejected` | – |
| AT-39 | Direktversand nur mit Recht | `test_direct_send_requires_right_and_uniform_decisions`, `test_direct_send_without_right_is_forbidden` | – |
| AT-40 | Entzug der Zuweisung | `test_revoked_assignment_removes_access` | – |
| AT-45 | Keine Erinnerung nach Abschluss | `test_closing_cancels_tasks_follow_ups_and_escalations` | – |
| WF-04.6 | Keine automatische Ablehnung bei Widerspruch | `test_conflicting_decisions_never_reject_automatically` | – |
| DB-01 | Kennzahlen, Kalender, Filter, Tafel | `test_dashboard_calendar_and_saved_filters`, `test_mine_filter_covers_unit_assignments`, E2E (Tafel per Tastatur, axe) | – |

## 4c. Abnahmetests Phase 4

Backend: `tests/api/test_phase4.py` (13 Tests). Browser: `e2e/tests/phase4.spec.ts` (5 Tests, Mailpit als SMTP-Simulation).

| AT | Inhalt | Test | Simulation (S) / real ausstehend (R) |
|---|---|---|---|
| AT-16 | Einladung freigegeben, an SMTP übergeben, mit Kalenderdatei; Status erst nach Übergabe | `test_invitation_with_calendar_file_and_participants`, `test_reschedule_sends_updated_calendar_file`, E2E „Einladung enthält Kalenderdatei …“, E2E „Termin verschieben …“ | S, R |
| AT-17 | Absage freigegeben | unverändert aus Phase 3 (`test_rejection_closes_procedure_after_handover`); Löschdatum folgt mit Phase 5 | S, R |
| AT-39 | Direktversand durch Fachbereich nur mit ausdrücklichem Recht (Regression) | `test_direct_send_requires_right_and_uniform_decisions`, `test_direct_send_without_right_is_forbidden` | – |
| AT-43 | SMTP-Konfiguration und Testversand (Regression) | `test_smtp_admin_never_returns_password`, E2E „Einrichtung durch die Administration …“ | S, R |

Ergänzende Tests Phase 4:

| ID | Prüfung | Test |
|---|---|---|
| ZT-VG-01.1 | Termin: Zeitpunkt in der Zukunft, Ende nach Beginn, Ort oder Videolink, gültige Teilnehmende | `test_appointment_validation` |
| ZT-VG-01.2 | Verschieben: gleiche UID, höhere SEQUENCE, Mail an Bewerbende und interne Teilnehmende; interne Datei ohne Bewerbernamen | `test_reschedule_sends_updated_calendar_file`, E2E „Termin verschieben …“ |
| ZT-VG-01.3 | Absage des Termins (T18) mit `METHOD:CANCEL`; Rückzug sagt geplante Termine ab | `test_cancel_appointment_returns_to_review`, `test_withdrawal_cancels_planned_interview`, E2E „Termin absagen: zurück in die Prüfung …“ |
| ZT-VG-01.4 | Gespräch dokumentieren erst nach Beginn (T17), Zweitgespräch (T20), Zusage mit Eintrittsdatum (T21), Einstellung (T22) | `test_interview_to_hire`, `test_second_interview_from_decision` |
| ZT-EM-01.5 | Einzelnachricht (Zwischenbescheid) mit Vorschau, erneutes Senden als protokollierte Kopie, nur mit Recht | `test_manual_message_and_resend`, `test_communication_needs_permission`, E2E „Zwischenbescheid …“ |
| ZT-EM-01.6 | Vorlagenvorschau mit fiktiven Beispieldaten | `test_template_preview_with_sample_data`, E2E „Vorlagenvorschau …“ |
| ZT-EX-07 | E-Mail an neu zuständige Personen (P4-06); ohne öffentliche Adresse nur Benachrichtigung in der Anwendung | `test_new_responsible_person_is_informed`, `test_responsible_without_base_url_gets_notification_only` |
| ZT-NF-ICS | ICS nach RFC 5545: Maskierung, Zeilenfaltung, UTC-Zeitstempel | `test_ics_escaping_and_folding` |

Hinweis zur lokalen Ausführung: Läuft neben dem Compose-Stack ein eigener Test-AD-Container auf Port 16636, bekommt das Test-AD des Stacks keinen Port, und die LDAP-Tests im Browser schlagen mit „Verzeichnisdienst nicht erreichbar“ fehl. Den separaten Container vor dem E2E-Lauf stoppen.

## 4d. Abnahmetests Phase 5

Backend: `tests/api/test_phase5.py` (19 Tests; E-Mails über den lokalen SMTP-Testserver). Browser: `e2e/tests/release-0.5.0.spec.ts` (4 Tests, Mailpit als SMTP-Simulation, axe auf allen neuen Seiten und Dialogen).

| AT | Inhalt | Test | Simulation (S) / real ausstehend (R) |
|---|---|---|---|
| AT-17 | Absage freigegeben: Absage und Löschdatum dokumentiert | `test_rejection_documents_deletion_date` (6 Monate), dazu `test_rejection_closes_procedure_after_handover` | S, R |
| AT-21 | Bewerberpool ohne Einwilligung: Aufnahme verhindert | `test_pool_requires_consent`; E2E „Rückzug, Einwilligung per Link …“ (Aufnahme erst nach Einwilligung) | – |
| AT-22 | Einwilligung widerrufen: Pool-Zuordnung beendet, Löschung | `test_withdrawal_ends_pool_and_allows_deletion`, `test_pool_consent_expires`; E2E „Widerruf im Portal …“ | S |
| AT-23 | Löschfrist erreicht: Daten, Dokumente, Kommunikation gelöscht | `test_due_application_is_deleted_completely` (alle abhängigen Tabellen, Datei im Volume, Löschnachweis, anonymisierter Fakt, Journal, Audit ohne Namen) | – |
| AT-24 | Aktive Löschsperre verhindert Löschung, nachvollziehbar | `test_legal_hold_prevents_deletion_and_is_traceable` (inkl. Prüfaufgabe) | – |
| AT-29 | Statistik nach Fachbereich, berechtigungskonform | `test_statistics_filter_and_scope`, `test_statistics_export_and_deleted_facts`; E2E „Auswertungen …“ | – |
| AT-31 (Teil) | Löschungen nach Wiederherstellung erneut angewendet | `test_deletion_journal_is_reapplied_after_restore` (Datensatz wird nach Löschung wieder eingespielt und über das Journal erneut gelöscht); vollständiger Ablauf mit Backup und Restore in Phase 6 | R |

Ergänzende Tests Phase 5:

| ZT | Inhalt | Test |
|---|---|---|
| ZT-DS-01.1 | Regeländerung gilt für künftige Abschlüsse; Einstellung zählt ab Eintritt | `test_retention_rule_change_applies_to_new_closures`, `test_hired_retention_counts_from_start_date` |
| ZT-DS-02.1 | Vorzeitige Löschung nur mit Bestätigung; Einschränkung sperrt Bearbeitung, erlaubt Berichtigung; Datenauskunft vollständig, ohne Hashes und technische Schlüssel | `test_manual_deletion_requires_confirmation`, `test_restriction_blocks_processing_but_allows_correction`, `test_data_subject_export`; E2E „Datenschutz: … vorzeitige Löschung“ |
| ZT-BP-01.2 | Einwilligung über Portal-Link mit Textfassung, Ablauf und Widerruf | `test_pool_consent_via_portal_link`, E2E (axe auf der Portalseite) |
| ZT-BET-01 | Erforderliche Freigabe sperrt die Zusage; Zugriff der Beteiligten nur bei offener Anfrage; Rückzug beendet offene Anfragen | `test_approval_rule_gates_offer_and_limits_access`, `test_open_approvals_end_with_the_procedure`; E2E „… Beteiligungsregel anlegen“ |
| ZT-SI-02.4 | Audit-Filter nach Zeitraum, Export nur mit `audit.export`; Bereinigung hält die Hash-Kette gültig | `test_audit_view_filters_and_export`, `test_purge_audit_log_keeps_chain_valid` |
| ZT-AUTH-02.6 | Jeder neue Endpunkt hat eine Policy | `test_policy_coverage.py` (erweitert um Pool-, Freigabe-, Datenschutz- und Statistikrechte) |

## 5. Ergänzende Tests Phase 1 (Auswahl)

| ZT | Inhalt | Test |
|---|---|---|
| ZT-AUTH-01.8 | Geheimnisse nie in API-Antworten | `test_ldap_config_never_returns_secret`, `test_no_secrets_in_me_response`, `test_system_info_shows_version_without_secrets` |
| ZT-AUTH-01.22 | Letzter Administrator geschützt | `test_last_admin_is_protected` |
| ZT-AUTH-01.24 | Kein Rückfall LDAP → lokal | `test_local_and_ldap_accounts_are_separate` |
| ZT-AUTH-02.2 | Individuelle Rollen | `test_custom_role_lifecycle` |
| ZT-AUTH-02.4 | Rollenvergabe und -entzug protokolliert | `test_role_grant_and_revoke_are_audited` |
| ZT-AUTH-02.6 | Jeder Endpunkt hat eine Policy | `test_policy_coverage.py` (5 Tests) |
| ZT-ORG-01.3 | Hinweis auf fehlende Zuständige, Zyklusschutz | `test_org_tree_cycle_and_missing_responsible` |
| ZT-SI-01.2 | MFA: Pflicht für Admins, kein Code-Replay, Wiederherstellungscodes einmalig | `test_admin_without_mfa_must_set_it_up`, `test_totp_code_cannot_be_replayed`, `test_recovery_code_single_use` |
| ZT-SI-01.4 | CSRF, Sperre, neutrale Fehlermeldung | `test_csrf_required_for_state_changes`, `test_local_lockout_after_threshold`, `test_wrong_password_and_unknown_user_give_same_message` |
| ZT-SI-01.5 | Argon2id, Cookie-Flags, Inaktivitätsablauf, serverseitige Abmeldung | `test_password_hash_is_argon2id`, `test_session_cookie_flags`, `test_idle_timeout`, `test_logout_invalidates_session_server_side` |
| ZT-SI-01.9 | API-Dokumentation nicht öffentlich | `test_openapi_not_public` |
| ZT-SI-02.3 | Audit-Hash-Kette, keine Änderungsrechte, Manipulation erkannt | `test_audit_chain_and_immutability`, `test_audit_tampering_detected` |
| ZT-NF-12 | Sommer-/Winterzeit Europe/Berlin | `test_berlin_time_dst` |
| ZT-WF-06.4 (Basis) | Optimistische Sperre | `test_optimistic_locking_on_user_update` |
| ZT-UI-01.5 | Logo konfigurierbar, dunkles Design | `test_settings_and_custom_logo`, E2E „Abmelden … dunkles Design“ |
| ZT-DS-02.5 | Demodaten fiktiv, in Produktion gesperrt | `test_seed_demo_only_fictitious_and_idempotent`, `test_seed_demo_refused_in_production` |

## 5.1 Ergänzende Tests 0.3.1

| ID | Prüfung | Test |
|---|---|---|
| ZT-EX-01 | Software-Info zeigt Version, Projektstatus und Changelog aus dem Repository | `info.test.ts`, E2E „Administration: … Software-Info und Handbuch“ |
| ZT-EX-02 | Editor-HTML wird serverseitig per Positivliste bereinigt (Skripte, Ereignisattribute, Stile, Bilder, `javascript:`-Links entfernt); Pflichttext braucht sichtbaren Inhalt; Portal-Eingaben werden maskiert | `test_sanitize_allowlist`, `test_plain_to_html_escapes`, `test_job_texts_are_sanitized_internally_and_in_portal`, `test_job_description_needs_visible_text`, `test_portal_motivation_is_plain_text_and_escaped`, `test_manual_motivation_is_sanitized`; E2E Stellenformular und Impressum mit Werkzeugleiste (axe) |
| ZT-EX-03 | Handbuch mit Inhaltsverzeichnis und Sprungmarken | `info.test.ts`, E2E (axe) |
| ZT-EX-04 | Impressum versioniert, nur mit Recht pflegbar, öffentlich abrufbar; Datenschutzseite; Altfassungen unverändert | `test_imprint_lifecycle_and_public_pages`, `test_legal_unknown_kind`; E2E Portal mobil (axe) |
| ZT-EX-05 | Firmenkopf aus der Organisation, Auswahl der Gesellschaft, URL-Prüfung | `test_portal_company_from_organisation`, `test_portal_company_setting`; E2E Portal mobil |
| ZT-EX-06 | Update-Mitteilung: alle aktiven Konten mit E-Mail, einmal je Version, übersprungene Versionen zusammengefasst, kein Versand bei Rückgriff, wartet auf aktiven SMTP-Versand, abschaltbar, Zustellung über die Outbox | `tests/api/test_release_notes.py` (7 Tests); E2E: Mitteilung in Mailpit genau einmal je Person, Versandstand in den Einstellungen (axe) |
| ZT-EX-07 | Karriereportal (0.5.1): Überschrift, Einleitung (bereinigt), Leistenfarbe mit Kontrastprüfung, eigenes Portal-Logo getrennt vom Anwendungslogo, Stellen als aufklappbare Leisten, Datenschutz-Leiste | `tests/api/test_portal_design.py` (5 Tests); E2E `release-0.5.1.spec.ts` (Einstellungen, Portal hell und dunkel, Tastatur, axe) |
| ZT-EX-08 | E-Mail-Eingang (0.5.2): Abruf über IMAPS und STARTTLS mit Zertifikatsprüfung, Verschieben bzw. Löschen im Postfach (mit und ohne `MOVE`), kein doppelter Abruf, unzulässige und übergroße Anhänge, Fehler ohne Zugangsdaten, Audit ohne Personendaten, Übernahme mit Anhängen, Rechte (Administration sieht keine Nachrichten), Zuordnung, Verwerfen/Zurückholen/Bereinigung, Virenfund in einem Anhang | `tests/api/test_mail_intake.py` (12 Tests, IMAP-Testserver im Testprozess); E2E `release-0.5.2.spec.ts` gegen den Dienst `test-imap` (Einrichtung, Verbindungstest, Abruf, Übernahme mit vorbelegten Angaben, Verwerfen, axe). Simulation – kein Nachweis gegen Kopano |

## 6. Bekannte Lücken (Stand 0.5.0)

| Lücke | Geplant |
|---|---|
| AT-53: Nichterreichbarkeit über falschen Port statt gestopptem Container simuliert | zusätzlich mit gestopptem Test-AD in CI (Phase 6) |
| AT-41: kein Test mit Screenreader (NVDA/VoiceOver); axe findet nur einen Teil der WCAG-Verstöße | manueller Test vor der Abnahme, mit dem Auftraggeber abzustimmen |
| AT-07: Wiederholung nach Ausfall nur mit lokalem SMTP-Testserver geprüft | reale Prüfung mit dem Mailserver des Auftraggebers (OE-03) |
| ClamAV in Tests ohne aktuelle Signaturen; Signaturaktualisierung (freshclam) nicht getestet | Prüfung in der Zielumgebung (OE-13) |
| Portal-Lasttest (NF-01) | Phase 6 |
| Reale Tests (R) gegen AD und Mailserver des Auftraggebers | abhängig von OE-24 und OE-03 |
| AT-14/AT-15: Auslösung des stündlichen Zeitplans im laufenden Worker nicht automatisiert geprüft (die Jobfunktionen sind getestet) | Betriebstest in der Abnahmeumgebung |
| Inhalt der internen Weiterleitungs-E-Mail (Link, keine Anhänge) ohne eigenen Browser-Test; serverseitig über `test_new_responsible_person_is_informed` abgedeckt | – |
| Ziehen auf der Tafel (Maus) nicht im Browser-Test; geprüft ist die gleichwertige Bedienung über „Status ändern“ | – |
| Editor: Einfügen aus Word/Outlook nur über die serverseitige Bereinigung geprüft, nicht im Browser; Screenreader-Bedienung der Werkzeugleiste offen | manueller Test vor der Abnahme |
| T17, T19, T21, T22 (Gespräch dokumentieren, Entscheidung, Zusage, Einstellung) nur per API getestet, nicht im Browser | Browser-Test in Phase 6 |
| Kalenderdateien nur in Mailpit geprüft, nicht im Import von Outlook/Exchange | manueller Test mit dem Mailsystem des Auftraggebers (OE-03) |
| Tägliche Löschroutine (02:17 Uhr): Auslösung durch den Zeitplaner im laufenden Betrieb nicht automatisiert geprüft; die Routine selbst ist getestet | Betriebstest in der Abnahmeumgebung |
| AT-31 vollständig (Backup → Löschung → Restore → erneute Anwendung) | Phase 6 mit den Backup-Skripten (P6-04) |
| Löschsperre, Einschränkung und Datenauskunft nur per API getestet; im Browser geprüft sind Pool, Auswertungen, Beteiligungsregel, vorzeitige Löschung und Audit-Export | Browser-Test in Phase 6 |
| Excel-Export nur auf gültige Struktur geprüft, nicht mit Microsoft Excel geöffnet | manueller Test beim Auftraggeber |
