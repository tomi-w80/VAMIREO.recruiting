# Datenmodell und Datenflüsse – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Dokumentstatus | fortgeschrieben mit jeder Phase |
| Stand | 09.12.2026 |
| Umgesetzt (0.1.0) | Migration `20261209_0001`: `users`, `permissions`, `roles`, `role_permissions`, `user_role_assignments`, `deputies`, `sessions`, `login_attempts`, `org_units`, `org_unit_members`, `ldap_config`, `settings`, `branding_assets`, `audit_log` sowie die Grundform von `applications` und `assignments` (Prüfobjekt für die Rechteprüfung, Ausbau in Phase 2/3). Neu gegenüber der Planung: `branding_assets` (hochgeladenes eigenes Logo; das Original-Logo bleibt als Datei im Image). |
| Umgesetzt (0.2.0) | Migration `20261209_0002`: `number_ranges`, `email_templates`, `privacy_notices`, `smtp_config`, `job_postings`, `form_fields`, `application_documents`, `email_messages`, `notifications`, `status_history`, `tasks`; `applications` um Kontakt-, Herkunfts-, Datenschutz- und Fristfelder erweitert. Abweichungen siehe §5. Migration `20261209_0003`: `user_avatars` (freiwilliges Profilbild, siehe §5). |
| Umgesetzt (0.3.0) | Migration `20261210_0004`: `decisions`, `follow_ups`, `notes`, `ratings`, `escalation_events`, `holidays` (vorbelegt Sachsen-Anhalt 2025–2035), `task_rules`, `saved_filters`; `applications.pending_transition`, `assignments` um Frist, Hinweis und Version, `status_history.initiated_by_user_id`, `email_messages.linked_transition` und Status `abgebrochen`, Aufgabenart `unterlagen_ausstehend`. Abweichungen siehe §5. |

## 1. Grundsätze

- **Primärschlüssel:** UUID v7 (zeitlich sortierbar, nicht erratbar). Ausnahmen: Audit-Log (`bigserial`), Kataloge mit fachlichem Schlüssel.
- **Zeitstempel:** `timestamptz` in UTC. Fachliche Kalenderdaten (Wiedervorlagedatum, Bewerbungsfrist, Eintrittstermin) als `date` in der Zeitzone `Europe/Berlin`.
- **Optimistische Sperre:** Änderbare Fachobjekte (Bewerbung, Stelle, Termin, Zuweisung, Konfiguration) haben eine Spalte `version integer`. Jede Änderung muss die erwartete Version mitsenden; bei Abweichung antwortet die API mit `409 Conflict` (AT-26).
- **Personenbezug gebündelt:** Bewerberdaten liegen an der Bewerbung selbst. Es gibt keine bewerbungsübergreifende Personentabelle; mögliche Dubletten werden zur Laufzeit erkannt, aber nie automatisch zusammengeführt (AK-01).
- **Harte Löschung:** Fällige Bewerbungen werden physisch gelöscht, einschließlich Dokumenten, Notizen und personenbezogener Kommunikationsdaten. Zurück bleiben anonymisierte Statistikfakten und ein personenfreier Löschnachweis.
- **Geheimnisse** werden nur verschlüsselt gespeichert (Spalten mit Suffix `_enc`, AES-256-GCM).
- **Aufzählungen** sind als PostgreSQL-`text` mit `CHECK`-Constraint umgesetzt, damit Migrationen einfach bleiben.

## 2. Übersicht (Kernentitäten)

```mermaid
erDiagram
  USERS ||--o{ USER_ROLE_ASSIGNMENTS : hat
  ROLES ||--o{ USER_ROLE_ASSIGNMENTS : vergeben
  ROLES ||--o{ ROLE_PERMISSIONS : enthält
  ORG_UNITS ||--o{ USER_ROLE_ASSIGNMENTS : "Geltungsbereich"
  ORG_UNITS ||--o{ ORG_UNIT_MEMBERS : hat
  USERS ||--o{ ORG_UNIT_MEMBERS : ist
  USERS ||--o{ DEPUTIES : vertritt
  USERS ||--o{ SESSIONS : besitzt
  ORG_UNITS ||--o{ JOB_POSTINGS : "zuständig für"
  JOB_POSTINGS ||--o{ APPLICATIONS : erhält
  APPLICATIONS ||--o{ APPLICATION_DOCUMENTS : enthält
  APPLICATIONS ||--o{ ASSIGNMENTS : "zugewiesen über"
  ASSIGNMENTS ||--o{ DECISIONS : erzeugt
  APPLICATIONS ||--o{ FOLLOW_UPS : hat
  APPLICATIONS ||--o{ TASKS : erzeugt
  TASKS ||--o{ ESCALATION_EVENTS : löst_aus
  APPLICATIONS ||--o{ STATUS_HISTORY : protokolliert
  APPLICATIONS ||--o{ INTERVIEWS : hat
  APPLICATIONS ||--o{ EMAIL_MESSAGES : kommuniziert
  APPLICATIONS ||--o{ NOTES : hat
  APPLICATIONS ||--o{ RATINGS : hat
  APPLICATIONS ||--o{ CONSENTS : hat
  CONSENTS ||--o| POOL_ENTRIES : begründet
  APPLICATIONS ||--o{ LEGAL_HOLDS : hat
  APPLICATIONS ||--o{ APPROVAL_REQUESTS : benötigt
```

## 3. Tabellen

### 3.1 Identität, Zugriff, Sitzungen

**`users`**

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| account_type | text | `local` \| `ldap` (unveränderlich) |
| username | citext UNIQUE | systemweit eindeutig über beide Kontotypen |
| directory_id | text UNIQUE NULL | stabile Verzeichnis-ID (z. B. `objectGUID`), nur LDAP |
| first_name, last_name, email | text | bei LDAP aus dem Verzeichnis synchronisiert |
| is_active | boolean | interne Deaktivierung, Vorrang vor AD (AT-61) |
| password_hash | text NULL | nur lokale Konten, Argon2id |
| password_changed_at | timestamptz NULL | |
| failed_login_count, locked_until | int, timestamptz | nur lokale Konten |
| mfa_enabled | boolean | |
| mfa_secret_enc | bytea NULL | |
| mfa_recovery_hashes | text[] NULL | |
| mfa_last_step | bigint NULL | zuletzt akzeptierter TOTP-Zeitschritt; verhindert die Wiederverwendung eines Codes |
| ldap_last_sync_at | timestamptz NULL | |
| last_login_at | timestamptz NULL | |
| created_at, updated_at, version | | |

**`roles`**: `id`, `key` (UNIQUE), `name`, `description`, `is_system` (Standardrolle, nicht löschbar, aber Rechte anpassbar), `version`.

**`permissions`**: `key` PK, `category`, `description`, `scope_kind` (`system` \| `object`). Der Katalog wird aus dem Code gesät; neue Rechte entstehen nur durch Migration.

**`role_permissions`**: `role_id`, `permission_key` (PK zusammengesetzt).

**`user_role_assignments`**

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | |
| role_id | uuid FK | |
| scope_type | text | `global` \| `org_unit` \| `assigned` \| `participation` |
| scope_org_unit_id | uuid NULL | bei `org_unit`: gilt für den Teilbaum |
| granted_by, granted_at | | |
| valid_until | date NULL | optional befristet |
| revoked_by, revoked_at | NULL | Entzug wird nicht gelöscht, sondern markiert (Nachvollziehbarkeit) |

**`deputies`**: `id`, `user_id` (vertretene Person), `deputy_user_id`, `valid_from`, `valid_to`, `created_by`. Stellvertretende erhalten für den Zeitraum Zugriff auf die Zuweisungen der vertretenen Person, aber nicht deren Rollen mit globalem Geltungsbereich.

**`sessions`**

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| token_hash | bytea UNIQUE | SHA-256 des Cookie-Tokens |
| user_id | uuid FK | |
| auth_method | text | `local` \| `ldap` |
| state | text | `active` \| `suspended` \| `revoked` \| `expired` |
| mfa_passed | boolean | |
| csrf_token_hash | bytea | |
| created_at, last_seen_at, idle_expires_at, absolute_expires_at | timestamptz | |
| ldap_verified_at | timestamptz NULL | letzte erfolgreiche AD-Prüfung |
| revoke_reason | text NULL | |

**`login_attempts`** (Rate-Limit und Audit-Ergänzung): `id`, `username_hash`, `ip_hash`, `account_type`, `success`, `reason_code`, `created_at`. Wird nach 30 Tagen bereinigt.

### 3.2 Konfiguration

**`ldap_config`** (genau eine aktive Zeile, versioniert): `server_urls text[]`, `security` (`ldaps` \| `starttls`), `port`, `base_dn`, `bind_dn`, `bind_password_enc`, `user_filter`, `access_group_dn`, `nested_groups` (bool), `mode` (`active_directory` \| `generic`), `active_filter` (nur `generic`), `attr_username`, `attr_directory_id`, `attr_first_name`, `attr_last_name`, `attr_email`, `ca_certificates_pem`, `revalidate_interval_seconds` (Standard 300), `timeout_seconds`, `enabled`, `version`, `updated_by`, `updated_at`. Es gibt bewusst **keine** Spalte zum Abschalten der Zertifikatsprüfung.

**`smtp_config`**: `host`, `port`, `security` (`starttls` \| `tls` \| `none_internal_relay`), `username`, `password_enc`, `from_address`, `from_name`, `reply_to`, `timeout_seconds`, `max_attempts`, `enabled`, `version`, `updated_by`, `updated_at`.

**`settings`**: `key` PK, `value jsonb`, `version`, `updated_by`, `updated_at`. Enthält unter anderem Upload-Grenzwerte, Sitzungszeiten, MFA-Richtlinie, Corporate Design (Primärfarbe, Logo-Referenz), Standard-Organisationseinheit für Initiativbewerbungen, Spam-Schutz und k-Schwelle für Statistiken. Seit 0.3.1 außerdem `release_notification` (zuletzt per E-Mail gemeldete Version, Zeitpunkt, Anzahl der Empfänger) und in `system` die Einstellung `release_mail_enabled`.

**`number_ranges`**: `scope` (z. B. `application`), `year`, `last_value`, `format` (Standard `BW-{YYYY}-{NNNNNN}`). Vergabe mit `SELECT … FOR UPDATE` innerhalb der Eingangstransaktion. Lücken durch Rollback sind möglich und zulässig; Dubletten nicht.

**`holidays`**: `id`, `date`, `name`, `region`. Vorbelegt mit den gesetzlichen Feiertagen in Sachsen-Anhalt (inkl. Heilige Drei Könige und Reformationstag), editierbar.

**`escalation_rules`**: `id`, `task_type`, `level` (1–3), `after_business_days`, `notify_assignee`, `notify_hr`, `notify_escalation_target`, `template_key`, `active`.

**`retention_rules`**: `id`, `closure_type` (`abgelehnt`, `zurueckgezogen`, `eingestellt`, `abgeschlossen`, `initiativ_ohne_verfahren`, `pool`), `months`, `description`, `active`, `approved_by_dpo_at`.

**`email_templates`**: `id`, `key` (UNIQUE: `eingangsbestaetigung`, `eingangsbestaetigung_initiativ`, `unterlagenanforderung`, `einladung`, `terminverschiebung`, `terminabsage`, `zwischenbescheid`, `absage`, `zusage`, `pool_einwilligung`, `interne_weiterleitung`, `erinnerung`, `eskalation`), `audience` (`extern` \| `intern`), `subject`, `body_text`, `body_html` NULL, `required_placeholders text[]`, `version`, `updated_by`, `updated_at`.

**`form_fields`**: `id`, `job_posting_id` NULL (NULL = global), `key`, `label`, `help_text`, `type` (`text`, `textarea`, `date`, `number`, `select`, `checkbox`), `options jsonb`, `required`, `sort_order`, `active`.

**`privacy_notices`**: `id`, `scope` (`portal` \| `manual` \| `pool_consent`), `version`, `text`, `valid_from`, `published_by`. Unveränderlich nach Veröffentlichung.

**`approval_rules`** (BET-01): `id`, `name`, `trigger_transition` (Schlüssel aus der Übergangsmatrix), `approver_role_id`, `approver_org_unit_id` NULL, `condition jsonb` (z. B. nur bestimmte Einrichtungen), `required` (bool), `active`.

### 3.3 Organisation

**`org_units`**: `id`, `type` (`gesellschaft`, `standort`, `einrichtung`, `fachbereich`, `abteilung`), `name`, `code`, `parent_id` NULL, `escalation_target_user_id` NULL, `active`, `version`. Baum mit materialisiertem Pfad (`path ltree`), damit Teilbaum-Abfragen für Geltungsbereiche schnell sind.

**`org_unit_members`**: `org_unit_id`, `user_id`, `function` (`verantwortlich`, `stellvertretung`, `zustaendig`, `mitarbeiter`). Ein Benutzer kann mehreren Einheiten angehören. Validierung: Jeder aktive Fachbereich sollte mindestens eine Person mit der Funktion `zustaendig` oder `verantwortlich` haben; die Administration weist auf fehlende Zuständige hin (ORG-01).

### 3.4 Stellen

**`job_postings`**

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| posting_number | text UNIQUE | Stellennummer |
| title | text | |
| company_id, facility_id, department_id | uuid FK org_units | Gesellschaft, Einrichtung, Fachbereich |
| responsible_department_id | uuid FK | zuständiger Fachbereich |
| work_location | text | |
| description, requirements | text | reiner Text mit Zeilenumbrüchen (0.2.0; Planung war Markdown) |
| employment_scope | text | z. B. „Teilzeit 30 Std./Woche“ |
| contract_type | text | `unbefristet`, `befristet`, `minijob`, `ausbildung`, `sonstige` |
| start_date | date NULL | Eintrittstermin |
| application_deadline | date NULL | Bewerbungsfrist |
| contact_user_id | uuid NULL | Ansprechpartner (intern) |
| contact_display | text NULL | öffentlich angezeigter Ansprechpartner |
| status | text | `entwurf`, `geplant`, `veroeffentlicht`, `deaktiviert`, `abgelaufen`, `archiviert` |
| publish_at, unpublish_at | timestamptz NULL | zeitgesteuert |
| public_slug | text UNIQUE | eindeutige öffentliche URL |
| cv_required | boolean | Lebenslauf-Pflicht je Stelle |
| created_by, created_at, updated_at, version | | |

Serverseitige Annahmeregel (AT-20): Eine Bewerbung auf eine Stelle wird nur angenommen, wenn `status = veroeffentlicht`, `publish_at ≤ jetzt` und die Bewerbungsfrist (Tagesende Europe/Berlin) nicht überschritten ist.

### 3.5 Bewerbungen

**`applications`**

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| number | text UNIQUE | `BW-2027-000123` |
| job_posting_id | uuid NULL | NULL = Initiativbewerbung |
| is_initiative | boolean | |
| owning_org_unit_id | uuid FK | maßgeblich für den Geltungsbereich der Personalabteilung |
| source | text | `online`, `email`, `post`, `persoenlich`, `personalvermittlung`, `jobportal`, `sonstige` |
| source_detail | text NULL | z. B. Name des Jobportals |
| received_at | timestamptz | Eingangszeitpunkt |
| submission_key | uuid UNIQUE NULL | Idempotenzschlüssel des Formulars (AT-05) |
| status | text | siehe Workflow-Matrix |
| pending_transition | jsonb NULL | versandgekoppelter Übergang, der auf SMTP-Übergabe wartet |
| first_name, last_name, email | text | Pflicht |
| phone, street, postal_code, city, country | text NULL | |
| earliest_start_date | date NULL | |
| desired_weekly_hours | numeric(4,1) NULL | |
| motivation_text | text NULL | |
| custom_fields | jsonb | Werte konfigurierter Zusatzfelder |
| privacy_notice_id | uuid FK | gezeigte Version der Datenschutzhinweise |
| privacy_acknowledged_at | timestamptz NULL | |
| responsible_hr_user_id | uuid NULL | |
| due_at | timestamptz NULL | Bearbeitungsfrist |
| processing_restricted | boolean | Einschränkung der Verarbeitung (Art. 18 DSGVO) |
| retention_until | date NULL | berechnetes Löschdatum |
| closed_at | timestamptz NULL | |
| duplicate_hint_count | int | zwischengespeicherter Hinweis, neu berechnet bei Änderung |
| created_at, updated_at, version | | |

Indizes: `status`, `owning_org_unit_id`, `job_posting_id`, `received_at`, `retention_until`, Trigramm-Index auf `lower(last_name || ' ' || first_name)` und `lower(email)` für Suche und Dublettenhinweis.

**`application_documents`**: `id`, `application_id` NULL (NULL nur im Staging), `upload_token_hash`, `submission_key`, `category` (`lebenslauf`, `anschreiben`, `zeugnis`, `nachweis`, `sonstiges`), `original_filename`, `storage_key`, `size_bytes`, `sha256`, `detected_type`, `declared_mime`, `scan_status` (`staging`, `pending`, `clean`, `infected`, `error`), `scan_signature` NULL, `scan_attempts`, `scanned_at`, `staging_expires_at`, `uploaded_by_user_id` NULL, `created_at`.

**`notes`**: `id`, `application_id`, `author_id`, `text`, `visibility` (`personal_hr` \| `alle_beteiligten`), `created_at`, `edited_at`. Notizen sind ausschließlich intern; Vorlagen haben keinen Zugriff auf Notizen (WF-04).

**`ratings`**: `id`, `application_id`, `user_id`, `criteria jsonb` (konfigurierbare Kriterien, z. B. Qualifikation 1–5), `comment`, `created_at`. Nur menschliche Bewertungen; es gibt keine automatische Bewertung (DS-02 §24.3).

**`assignments`** (Weiterleitung, WF-03)

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| application_id | uuid FK | |
| org_unit_id | uuid NULL | zugewiesener Fachbereich |
| user_id | uuid NULL | konkret zugewiesene Person (mind. eines von beiden) |
| state | text | `offen`, `entschieden`, `vertagt`, `entzogen`, `beendet` |
| due_at | timestamptz NULL | Bearbeitungsfrist |
| may_send_direct | boolean | Kopie des Rechts zum Zeitpunkt der Zuweisung nur zur Anzeige; maßgeblich ist die Prüfung zur Laufzeit |
| assigned_by, assigned_at | | |
| revoked_by, revoked_at | NULL | |
| version | | |

**`decisions`** (WF-04): `id`, `application_id`, `assignment_id` NULL (NULL = Entscheidung der Personalabteilung), `decided_by`, `type` (`einladung`, `ablehnung`, `vertagung`), `reason_internal` NULL, `remark` NULL, `proposed_slots jsonb` NULL, `location` NULL, `participants jsonb` NULL, `follow_up_id` NULL, `sent_directly` (bool), `superseded_at` NULL, `created_at`.

**`follow_ups`** (Wiedervorlagen, WF-05): `id`, `application_id`, `assignment_id` NULL, `due_date` (date, > Erstellungstag), `reason` (Pflicht), `responsible_user_id` (Pflicht), `status` (`offen`, `faellig`, `erledigt`, `aufgehoben`), `due_processed_at` NULL, `interim_message_id` NULL, `created_by`, `created_at`. CHECK-Constraint: `reason <> ''`.

**`tasks`**: `id`, `type` (`eingang_pruefen`, `fachbereich_sichten`, `wiedervorlage`, `freigabe_einladung`, `freigabe_absage`, `widerspruch_klaeren`, `versand_fehlgeschlagen`, `beteiligung`, `loeschsperre_pruefen`), `application_id` NULL, `assignee_user_id` NULL, `assignee_org_unit_id` NULL, `due_at`, `status` (`offen`, `erledigt`, `aufgehoben`), `source_type`, `source_id`, `created_at`, `completed_at`, `completed_by`.

**`escalation_events`**: `id`, `task_id`, `level`, `triggered_at`, `message_ids uuid[]`. UNIQUE `(task_id, level)` verhindert Doppelversand bei wiederholter Jobausführung (AT-14, AT-15).

**`status_history`**: `id`, `application_id`, `from_status`, `to_status`, `transition_key`, `actor_type` (`user` \| `system`), `actor_user_id` NULL, `initiated_by_user_id` NULL (bei versandgekoppelten Übergängen die auslösende Person), `reason` NULL, `created_at`.

**`interviews`** (VG-01): `id`, `application_id`, `starts_at`, `duration_minutes`, `location`, `video_link` NULL, `contact_user_id`, `status` (`geplant`, `verschoben`, `abgesagt`, `durchgefuehrt`), `result` (`positiv`, `negativ`, `offen`) NULL, `internal_notes` NULL, `ics_uid`, `ics_sequence`, `created_by`, `version`.

**`interview_participants`**: `interview_id`, `user_id` NULL, `external_name` NULL, `role_label`.

**`email_messages`** (Outbox und Kommunikationshistorie, EM-01)

| Spalte | Typ | Hinweis |
|---|---|---|
| id | uuid PK | |
| idempotency_key | text UNIQUE | z. B. `eingang:{application_id}`, verhindert doppelte Aufträge |
| application_id | uuid NULL | NULL bei rein internen/technischen Nachrichten |
| audience | text | `extern` \| `intern` |
| template_key, template_version | | |
| to_address, cc | text, text[] | |
| subject, body_text, body_html | text | gerenderter Inhalt zum Versandzeitpunkt |
| attachments | jsonb | nur generierte Anhänge (ICS); niemals Bewerbungsunterlagen |
| status | text | `ausstehend`, `wird_gesendet`, `an_smtp_uebergeben`, `fehlgeschlagen` |
| attempts, max_attempts | int | |
| next_attempt_at, lease_until | timestamptz NULL | |
| last_error | text NULL | gekürzt, ohne Zugangsdaten |
| handed_over_at | timestamptz NULL | |
| message_id_header | text | stabiler Message-ID-Header für alle Versuche |
| linked_transition | jsonb NULL | Übergang, der nach Übergabe vollzogen wird |
| created_by_user_id | uuid NULL | verantwortliche Person |
| created_at | | |

**`notifications`** (In-App-Hinweise): `id`, `user_id`, `type`, `application_id` NULL, `text`, `read_at`, `created_at`.

### 3.6 Bewerberpool, Datenschutz, Beteiligung

**`consents`**: `id`, `application_id`, `type` (`pool`), `privacy_notice_id` (Textversion), `requested_at`, `request_token_hash`, `request_expires_at`, `granted_at` NULL, `valid_until` NULL, `withdrawn_at` NULL, `withdrawal_channel` NULL, `recorded_by` NULL, `evidence jsonb` (z. B. Zeitpunkt, Art der Erklärung).

**`pool_entries`**: `id`, `application_id`, `consent_id` (NOT NULL – ohne Einwilligung keine Aufnahme, AT-21), `status` (`aktiv`, `beendet`), `added_by`, `added_at`, `ended_at`, `end_reason` (`widerruf`, `ablauf`, `manuell`), `tags text[]`.

**`pool_matches`**: `pool_entry_id`, `job_posting_id`, `matched_by`, `matched_at` – Zuordnung zu neuer Stelle.

**`legal_holds`**: `id`, `application_id`, `reason` (Pflicht), `created_by`, `created_at`, `review_at` (Pflicht, befristet überprüfbar), `released_at` NULL, `released_by` NULL. Aktive Sperren verhindern die automatische Löschung (AT-24) und erzeugen bei Erreichen von `review_at` eine Prüfaufgabe.

*Stand 0.5.0: `consents` ist mit Zustand (`state`: `angefordert`, `erteilt`, `abgelehnt`, `widerrufen`, `abgelaufen`), `token_hash` und `channel` umgesetzt; `pool_entries.end_reason` zusätzlich `einschraenkung`. Die beiden folgenden Tabellen `data_subject_requests` und `exports` sind **nicht** umgesetzt (siehe §5.3).*

**`data_subject_requests`**: `id`, `type` (`auskunft`, `export`, `berichtigung`, `loeschung`, `einschraenkung`, `widerruf`), `application_ids uuid[]`, `received_at`, `due_at`, `status`, `handled_by`, `notes`, `export_id` NULL.

**`exports`**: `id`, `type` (`dsr`, `statistik_csv`, `statistik_xlsx`), `requested_by`, `created_at`, `expires_at` (Standard 24 h), `storage_key`, `encrypted` (bool), `downloaded_at` NULL. Exportdateien werden nach Ablauf gelöscht.

**`approval_requests`** (BET-01): `id`, `application_id`, `rule_id`, `transition_key`, `status` (`offen`, `erteilt`, `verweigert`, `zurueckgezogen`), `requested_by`, `requested_at`, `decided_by` NULL, `decided_at` NULL, `comment` NULL. Eine offene Anfrage gewährt den Personen mit passender Beteiligungsrolle für die Dauer der Beteiligung Lesezugriff auf die Bewerbung im konfigurierten Umfang.

### 3.7 Protokollierung und Statistik

**`audit_log`** (SI-02)

| Spalte | Typ | Hinweis |
|---|---|---|
| id | bigserial PK | |
| occurred_at | timestamptz | |
| actor_type | text | `user`, `system`, `anonymous` |
| actor_user_id | uuid NULL | |
| action | text | z. B. `auth.login.success`, `document.download`, `application.status.change` |
| object_type, object_id | text, uuid NULL | Referenz, kein Inhalt |
| details | jsonb | nur nicht-sensible Metadaten (z. B. `{"from":"in_pruefung","to":"im_fachbereich"}`) |
| ip_hash | text NULL | gesalzener Hash |
| prev_hash, hash | bytea | Hash-Kette zum Nachweis von Manipulationen |

Die Anwendungsrolle in PostgreSQL hat auf `audit_log` nur `INSERT`- und `SELECT`-Rechte. Die Bereinigung nach Aufbewahrungsfrist läuft über eine getrennte Wartungsrolle und wird selbst protokolliert.

**`application_facts`** (anonymisierte Statistik, ST-02): `id` (zufällig, ohne Bezug zur Bewerbungs-ID), `received_month` (date, auf Monatsersten gekürzt), `job_posting_category`, `facility_id`, `department_id`, `source`, `final_status`, `had_interview`, `hired`, `days_to_first_decision`, `days_total`. Wird beim Abschluss der Bewerbung erzeugt bzw. aktualisiert und überdauert die Löschung. Auswertungen unterdrücken Gruppen mit weniger als *k* Fällen (Standard *k* = 5, OE-26).

**`deletion_log`**: `id`, `application_id` (UUID, ohne Personenbezug), `application_number` (siehe OE-25), `deleted_at`, `rule`, `executed_by` (`system` \| Benutzer), `items jsonb` (Anzahl gelöschter Dokumente/Nachrichten). Wird zusätzlich in das Löschjournal außerhalb der Datenbank geschrieben.

## 4. Datenflüsse

### 4.1 Onlinebewerbung (BW-01 bis BW-03, WF-01)

```mermaid
sequenceDiagram
  autonumber
  participant B as Bewerber*in
  participant API as Public API
  participant DB as PostgreSQL
  participant W as Worker
  participant S as SMTP
  B->>API: GET /jobs/{slug} – Stelle + Formularkonfiguration + Datenschutzhinweis
  Note over B: Formular erzeugt submission_key (UUID)
  B->>API: POST /uploads (je Datei)
  B->>API: POST /applications {Daten, upload_tokens, submission_key, privacy_notice_id}
  API->>API: Validierung, Stelle annahmefähig?, Spam-Prüfung
  API->>DB: BEGIN
  API->>DB: submission_key bereits vorhanden? → vorhandenes Ergebnis zurückgeben
  API->>DB: Nummer vergeben, Bewerbung (Status neu_eingegangen), Dokumente zuordnen
  API->>DB: status_history, task(eingang_pruefen), email_messages(Eingangsbestätigung, HR-Benachrichtigung), audit_log
  API->>DB: COMMIT
  API-->>B: 201 {number}
  W->>DB: ausstehende Nachrichten reservieren
  W->>S: Versand
  W->>DB: an_smtp_uebergeben | fehlgeschlagen + next_attempt_at
```

Ist SMTP nicht verfügbar, bleibt die Bewerbung vollständig gespeichert. Die Nachricht bleibt `ausstehend` oder `fehlgeschlagen` und wird erneut eingeplant (AT-07).

### 4.2 Interner Zugriff auf Bewerbung und Dokument

1. Die Anfrage enthält das Sitzungs-Cookie. Die Middleware lädt die Sitzung, prüft Ablauf, Status und die LDAP-Revalidierung sowie `users.is_active`.
2. Der Router ruft `authorize(user, "application.documents.download", document.application)` auf.
3. Die Policy ermittelt die effektiven Rollenzuweisungen und prüft, ob eine davon das Recht enthält und deren Geltungsbereich das Objekt abdeckt (siehe `ROLLEN_RECHTE.md`).
4. Zusätzlich muss `scan_status = clean` gelten.
5. Ist alles erfüllt, folgen ein Audit-Eintrag `document.download` und das Streaming der Datei. Andernfalls antwortet die API mit `404 Not Found`, damit sich die Existenz fremder Objekte nicht ableiten lässt (AT-10, AT-44).

### 4.3 LDAP-Anmeldung und Revalidierung

Siehe `ARCHITEKTUR.md` §7. Gelesen werden nur: DN, `objectGUID`, Benutzername, Vorname, Nachname, E-Mail, `userAccountControl`, `accountExpires`, `lockoutTime` und die Gruppenmitgliedschaft der Zugangsgruppe. Geschrieben wird ausschließlich in die eigene Datenbank.

### 4.4 Löschroutine (DS-01)

Die Löschroutine läuft täglich. Für jede Bewerbung mit `retention_until < heute`, ohne aktive Löschsperre und ohne aktive Pool-Einwilligung:

1. `application_facts` finalisieren.
2. Dateien (Dokumente, Quarantäne, generierte Exporte) löschen.
3. Datensätze löschen: Bewerbung, Dokumente, Notizen, Bewertungen, Zuweisungen, Entscheidungen, Wiedervorlagen, Aufgaben, Termine, Einwilligungen und personenbezogene E-Mail-Inhalte (`email_messages` vollständig).
4. Im Audit-Log bleiben nur Referenzen (UUID) ohne Inhalt.
5. `deletion_log` und Löschjournal schreiben.

Schritte 2 und 3 laufen je Bewerbung in einer Transaktion. Dateilöschungen werden nach dem Commit ausgeführt; schlägt eine fehl, holt der Bereinigungsjob sie nach. Suchindizes sind Datenbankindizes und werden daher automatisch mitgelöscht. Temporäre Kopien (Staging, Exporte) haben eigene kurze Fristen.

### 4.5 Datensicherung und Wiederherstellung

Siehe `ARCHITEKTUR.md` §13. Entscheidend ist das Löschjournal außerhalb des Backups, damit nach einer Wiederherstellung zwischenzeitliche Löschungen erneut angewendet werden (AT-31).

### 4.6 Statistik

Live-Auswertungen für laufende Verfahren werden direkt aus `applications` berechnet, immer gefiltert nach den Berechtigungen der anfragenden Person (AT-29). Historische Auswertungen über gelöschte Bewerbungen laufen ausschließlich über `application_facts`.

## 5. Abweichungen der Umsetzung (0.2.0 und 0.3.0) von der Planung

| Tabelle | Abweichung | Grund |
|---|---|---|
| `applications` | `email` ist NULL-fähig | Manuell erfasste Bewerbungen (Post) haben nicht immer eine E-Mail-Adresse (AT-08). Für Onlinebewerbungen ist sie Pflicht (Prüfung im Formular-Schema). Ohne Adresse wird keine Eingangsbestätigung erzeugt. |
| `applications` | neue Spalte `submission_key` (UNIQUE) | Idempotenz bei Doppelabsendung (AT-05). |
| `job_postings` | `description`, `requirements` statt `*_md`; zusätzlich `start_date_text` (z. B. „nach Vereinbarung“) und `published_at` | kein Markdown, siehe ARCHITEKTUR §16.6 |
| `email_templates` | zusätzlicher Schlüssel `eingang_benachrichtigung` (intern) | interne Benachrichtigung der Personalabteilung bei Eingang (T01) |
| `email_messages` | Outbox-Spalten `idempotency_key` (UNIQUE), `attempts`, `max_attempts`, `next_attempt_at`, `lease_until`, `last_error`, `handed_over_at`, `message_id_header`; Status `ausstehend`, `wird_gesendet`, `an_smtp_uebergeben`, `fehlgeschlagen` | transaktionale Outbox, AT-06/AT-07 |
| `retention_rules`, `approval_rules`, `application_facts`, `applications.retention_until` | noch nicht angelegt | Phasen 5–6 |
| `escalation_rules` → `task_rules` (0.3.0) | eine Zeile je Aufgabenart (PK `task_type`) mit `deadline_business_days`, `level1/2/3_business_days` (CHECK aufsteigend), `escalation_active`; fehlende Zeilen = Standard 3/3/5/10 | einfache Pflege je Aufgabenart; die Empfänger der Stufen sind fest geregelt (Stufe 1 zuständig, Stufe 2 + Personalabteilung, Stufe 3 Eskalationsziel der Einheit) |
| `escalation_events` (0.3.0) | `recipients` (Anzahl) statt `message_ids` | Doppelversandschutz über UNIQUE `(task_id, level)` bleibt; die E-Mails stehen mit eigenem Idempotenzschlüssel in der Outbox |
| `decisions` (0.3.0) | `proposed_slots`, `participants` als Text statt `jsonb` | Freitexteingabe in der Oberfläche; strukturierte Termine folgen mit `interviews` (Phase 4) |
| `follow_ups` (0.3.0) | ohne `interim_message_id` | Zwischenbescheid an Bewerbende ist Teil der Kommunikation (Phase 4); die Vorlage `zwischenbescheid` ist bereits angelegt |
| `ratings` (0.3.0) | UNIQUE `(application_id, user_id)`, zusätzlich `updated_at` | eine Bewertung je Person, änderbar |
| `assignments` (0.3.0) | zusätzlich `due_at`, `note`, `version` (optimistische Sperre) | Rückmeldefrist und Hinweis bei der Weiterleitung; Entzug ohne unbemerktes Überschreiben |
| `applications.pending_transition`, `email_messages.linked_transition` (0.3.0, neu) | jsonb | versandgekoppelte Übergänge: Zielstatus erst nach SMTP-Übergabe (`WORKFLOW_STATUSMATRIX.md` §3) |
| `saved_filters` (0.3.0, neu) | `id`, `user_id`, `name` (UNIQUE je Person), `query` jsonb (nur erlaubte Filterschlüssel) | individuelle Filter (DB-01) |
| `user_avatars` (neu) | `user_id` (PK, FK `users`, `ON DELETE CASCADE`), `content_type`, `data`, `sha256`, `updated_at` | freiwilliges Profilbild für die Kopfzeile; nur von der Person selbst hochgeladen; ab 0.3.0 für alle angemeldeten internen Benutzer abrufbar und bei Zuständigkeiten, Entscheidungen, Notizen und Wiedervorlagen angezeigt (OE-32). Wird mit dem Benutzer gelöscht. |

### 5.1 Änderungen in 0.3.1 (Migration `20261210_0005`)

| Tabelle / Spalte | Änderung | Begründung |
|---|---|---|
| `org_units.street`, `postal_code`, `city`, `phone`, `email`, `website` | neu, optional | Anschrift und Kontakt der Gesellschaft im Kopf des Karriereportals |
| `privacy_notices.scope` | zusätzlicher Wert `imprint` | Impressum versioniert wie die Datenschutzhinweise |
| `privacy_notices.text_format` | neu, `text` oder `html` (CHECK); bestehende Fassungen `text` | veröffentlichte Fassungen bleiben unverändert (Nachweis je Bewerbung); neue Fassungen sind bereinigtes HTML |
| `job_postings.description`, `requirements` | Inhalt jetzt bereinigtes HTML; Migration wandelt vorhandenen Text maskiert um | Editor für formatierten Text |
| `applications.motivation_text` | Inhalt jetzt bereinigtes HTML; Migration wandelt vorhandenen Text maskiert um, Portal-Eingaben werden maskiert gespeichert | einheitliche Darstellung in der Akte |
| `settings` (Schlüssel `system`) | `portal_company_id` | Auswahl der Gesellschaft im Portalkopf |

### 5.2 Änderungen in 0.4.0 (Migration `20261211_0006`)

| Tabelle / Spalte | Änderung | Begründung |
|---|---|---|
| `interviews` | neu: `id`, `application_id`, `status` (`geplant`, `durchgefuehrt`, `abgesagt`), `starts_at`, `duration_minutes` (5–480), `location`, `video_url`, `contact_name`, `participant_user_ids` (`uuid[]`), `ics_uid` (eindeutig), `ics_sequence`, `invitation_pending`, `result` (`positiv`, `negativ`, `offen`), `notes`, `recorded_by`, `recorded_at`, `cancelled_at`, `cancel_reason`, `created_by`, `created_at`, `updated_at`, `version` | VG-01. Abweichend von §3.5: kein Status `verschoben` (Verschieben ändert den Termin und erhöht `ics_sequence`), Teilnehmende als Liste von Benutzer-IDs statt eigener Tabelle `interview_participants` (externe Teilnehmende sind nicht vorgesehen), Ansprechperson als Text (`contact_name`) wie in der Einladung |
| `interviews.invitation_pending` | neu | Termin aus T12/T20 gilt erst nach Übergabe der Einladung an den Mailserver als versendet; Abbruch des Versands sagt den Termin ab |
| `applications.start_date` | neu, optional | Eintrittsdatum aus Zusage (T21) bzw. Einstellung (T22) |
| `email_messages.ics_content` | neu, optional | Kalenderdatei als Anhang (`text/calendar`); bleibt für „Erneut senden“ erhalten |
| `tasks.type` | zusätzlicher Wert `abschliessende_entscheidung` | Aufgabe nach dokumentiertem Gespräch |
| `email_templates` | neue Vorlagen `terminverschiebung`, `terminabsage`, `zusage`, `interne_zuweisung`, `interner_termin` | EM-01, P4-06 |

### 5.3 Änderungen in 0.5.0 (Migration `20261212_0007`)

| Tabelle / Spalte | Änderung | Begründung |
|---|---|---|
| `retention_rules` | neu: `closure_type` (`abgelehnt`, `zurueckgezogen`, `abgeschlossen`, `eingestellt`, `pool`), `months` (1–120), `description`, `updated_by`, `version` | DS-01; vorbelegt mit den Werten aus OE-08 |
| `legal_holds` | neu: Grund, Prüfdatum, Freigabe, `review_notified_on` | DS-01.3, AT-24 |
| `consents`, `pool_entries`, `pool_matches` | neu (siehe §3.6) | BP-01 |
| `approval_rules` | neu: `name`, `approver_role_id`, `org_unit_id` NULL, `transition_key` (`T21`), `required`, `active`, `description`, `version` | BET-01, OE-10 |
| `approval_requests` | neu (siehe §3.6), zusätzlich `approver_role_id`, `rule_name` und `required` (Kopie, falls die Regel später geändert wird) | BET-01 |
| `application_facts` | neu: `received_month`, `closed_month`, `job_posting_id`, `is_initiative`, `org_unit_id`, `source`, `final_status`, `interviews`, `days_to_first_decision`, `days_total` – ohne Bezug zur Bewerbung | ST-02.6; überdauert die Löschung |
| `deletion_log` | neu: `application_id`, `application_number`, `deleted_at`, `kind` (`frist`, `vorzeitig`), `rule`, `executed_by`, `items` (Anzahl gelöschter Elemente) | Löschnachweis ohne Personendaten (OE-25) |
| `applications.retention_until`, `retention_rule`, `restricted_at`, `restriction_reason` | neu | Löschdatum, Einschränkung der Verarbeitung (DS-02) |
| `applications` (bestehende Daten) | Die Migration setzt für bereits beendete Verfahren `retention_until` (Einstellung: Eintritt bzw. Abschluss + 3 Monate, sonst Abschluss + 6 Monate) | Liegt das Datum in der Vergangenheit, löscht die nächste tägliche Routine diese Bewerbungen |
| `settings` (Schlüssel `system`) | `stats_min_group_size`, `audit_retention_months` | OE-26, OE-49 |
| `email_templates`, `privacy_notices` | Vorlage `pool_einwilligung`; Einwilligungstext (Geltungsbereich `pool_consent`) als Entwurf | BP-01, OE-46 |
| Rechte | Geltungsbereich `participation` für Zuweisungen freigegeben | BET-01.3 |

### 5.4 Änderungen in 0.5.2 (Migration `20261213_0008`)

| Tabelle / Spalte | Änderung | Begründung |
|---|---|---|
| `imap_config` | neu (eine Zeile, `id = 1`): `enabled`, `host`, `port`, `security` (`tls`, `starttls`), `username`, `password_enc` (verschlüsselt wie das SMTP-Passwort), `folder`, `processed_action` (`move`, `delete`), `processed_folder`, `ca_certificates_pem`, `timeout_seconds`, `last_fetch_at`/`_ok`/`_message`/`_count`, `updated_by`, `version` | E-Mail-Eingang aus dem Bewerbungspostfach (OE-52) |
| `inbound_mails` | neu: `message_key` (eindeutig; HMAC über die Message-ID, ersatzweise über den Inhalt – verhindert doppelten Abruf), `status` (`neu`, `uebernommen`, `zugeordnet`, `verworfen`), `received_at`, `from_address`, `from_name`, `subject`, `body_text`, `body_truncated`, `rejected_attachments` (Dateiname, Grund), `discard_reason`, `processed_at`, `processed_by_user_id`, `application_id` (SET NULL), `purge_after` | Nach Übernahme/Zuordnung werden Absender, Betreff und Text geleert; der Vermerk bleibt bis `purge_after` (30 Tage). Verworfene Nachrichten behalten den Inhalt bis `purge_after` |
| `application_documents.inbound_mail_id` | neu (FK `inbound_mails`, CASCADE), `application_id` darf für Anhänge einer noch nicht übernommenen Nachricht leer sein | Anhänge nutzen Speicher, Virenprüfung und Quarantäne der Unterlagen; bei Übernahme wird `application_id` gesetzt und `inbound_mail_id` geleert |
| `permissions`, `role_permissions` | `application.mail_intake` (Personalabteilung), `system.mail_intake.manage` (Administrator) – auch den bestehenden Rollen zugewiesen | Standardrollen werden beim Start sonst nicht verändert |

### 5.5 Änderungen in 0.5.6 (Migration `20261217_0010`)

| Tabelle / Spalte | Änderung | Begründung |
|---|---|---|
| `applications.rubric` | neu, `varchar(30) NULL` mit Index; Werte: `bfd` (Bundesfreiwilligendienst), leer = keine Rubrik | Rubrik wird von der Personalabteilung gesetzt, nie automatisch; Filter in der Bewerbungsliste |
| `users.contact_signature` | neu, `text NULL` | Signatur als Ansprechpartner; vorbelegt `job_postings.contact_display` bei der Auswahl. Pflege nur mit `job.contact_signatures` |
| `job_postings.contact_display` | `varchar(300)` → `varchar(1000)` | Platz für mehrzeilige Signaturen |
| `email_templates` | neue Vorlage `bfd_externe_stelle` (wird beim Start ergänzt) | Hinweis auf die externe Stelle für den Bundesfreiwilligendienst |
| `permissions`, `role_permissions` | `job.contact_signatures` – auch der bestehenden Rolle Personalabteilung zugewiesen | Standardrollen werden beim Start sonst nicht verändert |

Nicht umgesetzt: `data_subject_requests` (Betroffenenanfragen werden über die Aktionen in der Akte und das Audit-Protokoll nachvollzogen) und `exports` (Datenauskunft und Statistikexport werden beim Abruf erzeugt und nicht gespeichert, Antwort mit `Cache-Control: no-store`). Das **Löschjournal** liegt außerhalb der Datenbank im Volume `deletion_journal` (eine JSON-Zeile je Löschung: Kennung, Art, Zeitpunkt).
