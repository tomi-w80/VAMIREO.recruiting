# Testplan – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.1.0 (Phase 1) |
| Stand | 09.12.2026 |
| Bezug | Pflichtenheft §30, `ANFORDERUNGSMATRIX.md` |
| Ergebnisse | `TESTREPORT.md` |

## 1. Grundsätze

- **Nur fiktive Daten.** Fixtures, Demodaten und Test-AD enthalten ausschließlich erfundene Personen. E-Mail-Adressen liegen unter `example.invalid`. Es gibt keinen Import realer Daten.
- **Echte Dienste statt Mocks.** Integrations- und API-Tests laufen gegen PostgreSQL 17 und ein Samba-AD mit TLS. Datenbank, Rechteprüfung und LDAP-Protokoll werden nicht durch Attrappen ersetzt.
- **Simulation kennzeichnen.** Tests gegen den Samba-Testcontainer und (ab Phase 2) Mailpit gelten als **Simulation** (§30.1). Für die Abnahme sind die mit „R“ markierten Fälle zusätzlich in der Testumgebung des Auftraggebers auszuführen (OE-24).
- **Kein Test gilt als bestanden, der nicht ausgeführt wurde.** Übersprungene Tests (z. B. Test-AD nicht erreichbar) erscheinen im Report als *nicht ausgeführt*.
- **Abnahmetests sind markiert.** Backend-Tests tragen `@pytest.mark.at("AT-xx")`, Playwright-Tests nennen die AT-Nummer im Titel.

## 2. Testebenen und Werkzeuge

| Ebene | Werkzeug | Ort | Umgebung |
|---|---|---|---|
| Unit (U) | pytest | `backend/tests/unit` | ohne Dienste bzw. mit Test-DB |
| API (A) | pytest + FastAPI-TestClient | `backend/tests/api` | PostgreSQL (eigene Datenbank je Testlauf) |
| Integration LDAP (I) | pytest + ldap3 | `backend/tests/ldap` | Samba-AD-Testcontainer mit Test-CA (Simulation) |
| Frontend-Unit | Vitest | `frontend/src/**/*.test.ts` | Node |
| End-to-End (E) | Playwright (Chromium) | `e2e/tests` | vollständiger Compose-Stack über den Proxy |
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
cd backend && pip install -e ".[dev]" && pytest -q -rs
```

- `RECRUITING_TEST_DB_ADMIN_URL` zeigt auf einen PostgreSQL-Superuser (Standard `postgresql+psycopg://postgres:postgres@127.0.0.1:15432/postgres`). Jeder Lauf legt eine eigene Datenbank an, führt alle Migrationen aus und verwendet die eingeschränkte Anwendungsrolle `recruiting_app` wie in Produktion.
- Das Test-AD (`deploy/test-ad`) erzeugt beim Start eine Test-CA, ein Serverzertifikat für `test-ad`/`localhost` und eine fremde CA für Negativtests. Fiktive Konten: `erika.musterfrau`, `lena.beispiel` (Gruppe), `ohne.gruppe`, `gesperrt.konto` (deaktiviert), `verschachtelt.konto` (über Untergruppe).

### 3.2 End-to-End

```bash
docker compose up -d && docker compose exec backend recruiting-cli create-admin --username admin --first-name Test --last-name Administrator
```

```bash
cd e2e && npm ci && E2E_ADMIN_PASSWORD='<Passwort>' npx playwright test --trace off
```

Die Suite erwartet einen Administrator **ohne** eingerichtete Zwei-Faktor-Anmeldung. Sie richtet diese selbst ein. `E2E_BASE_URL` (Standard `http://127.0.0.1:8480`) zeigt auf den Proxy.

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
| AT-56 | Ungültige Zertifikate abgewiesen | `test_untrusted_certificate_is_rejected`, `test_hostname_mismatch_is_rejected`, `test_ldap_has_no_option_to_disable_certificate_check` | S, R |
| AT-57 | Mehrere Rollen, Einheiten, Stellvertretungen | `test_multiple_roles_combine_per_scope`, `test_deputy_sees_assignments_of_represented_person`, `test_assigned_scope_via_org_unit_membership` | S |
| AT-58 | Attributsync überschreibt keine internen Daten | `test_attribute_sync_keeps_internal_roles` | S |
| AT-59 | Entzug wirkt bei der nächsten Anfrage | `test_role_grant_and_revoke_effective_on_next_request`, E2E „Benutzer anlegen …“ | S |
| AT-60 | Kein Zugriff ohne Recht, auch nicht per API | `test_user_without_role_has_no_access_even_via_api`, `test_every_internal_endpoint_is_authorized`, `test_foreign_application_by_url_is_not_disclosed` | S |
| AT-61 | Interne Deaktivierung hat Vorrang | `test_internal_deactivation_ends_session`, `test_internal_deactivation_beats_ad_group` | S |
| AT-10 (Basis) | Fremde Bewerbung per URL nicht abrufbar | `test_foreign_application_by_url_is_not_disclosed`, `test_assigned_scope_only_sees_active_assignments` | S |
| AT-33 (vorab) | Installation in leerer Umgebung | Manuell: Stack aus leerem Zustand gebaut und gestartet, alle Dienste `healthy` | S |
| AT-35 (vorab) | Parallelbetrieb ohne Konflikte | noch nicht ausgeführt (Skript folgt in Phase 6) | S, R |
| AT-36 (Teil) | Original-Logo unverändert | `test_branding_returns_original_logo`, E2E „Anmeldeseite zeigt das Original-Logo …“ (Bytevergleich) | – |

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

## 6. Bekannte Lücken in Phase 1

| Lücke | Geplant |
|---|---|
| AT-56: abgelaufenes Serverzertifikat nicht automatisiert geprüft (fremde CA und falscher Hostname sind abgedeckt) | Test-AD um ein abgelaufenes Zertifikat erweitern (Phase 2) |
| AT-53: Nichterreichbarkeit über falschen Port statt gestopptem Container simuliert | zusätzlich mit gestopptem Test-AD in CI (Phase 6) |
| AT-18: LDAP-Anmeldung nur auf API-Ebene, nicht im Browser | E2E mit Test-AD (Phase 2) |
| E2E läuft noch nicht in der CI | Compose-Stack-Job in CI (Phase 2) |
| Barrierefreiheit (axe) noch nicht automatisiert | mit dem Portal (Phase 2, AT-41) |
| Reale Tests (R) gegen das AD des Auftraggebers | abhängig von OE-24 |
