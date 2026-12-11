# Technischer Architekturplan – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Dokumentstatus | fortgeschrieben; Umsetzungsstand 0.1.0 (Phase 1) |
| Bezug | Pflichtenheft v1.3 (`docs/PFLICHTENHEFT_VAMIREO_recruiting.md`) |
| Stand | 09.12.2026 |

> Dieses Dokument beschreibt die Zielarchitektur. Umgesetzt ist bisher Phase 1 (Version 0.1.0). Was davon abweicht oder noch fehlt, steht in **§16 Umsetzungsstand**. Abweichungen werden zusätzlich im `CHANGELOG.md` vermerkt.

## 1. Architekturprinzipien

1. **Vollständige Eigenständigkeit (ARCH-01, NF-11):** Eigenes Repository, eigene Compose-Umgebung, eigene Datenbank, eigene Netzwerke und Volumes. Keine Laufzeit- oder Build-Abhängigkeit zu VAMIREO.erp oder VAMIREO.doku. Einzige externe Dienste: LDAP/AD und SMTP des Auftraggebers sowie (optional) die ClamAV-Signaturquelle.
2. **Sicherheit serverseitig:** Jede fachliche Aktion wird im Backend über eine zentrale Policy-Funktion objektbezogen geprüft. Das Frontend blendet nur aus – es schützt nichts.
3. **Standardmäßig keine Rechte:** Neue Benutzer, neue Rollen und technische Administratoren haben keinen Zugriff auf Bewerberdaten.
4. **Eine Quelle der Wahrheit für den Workflow:** Statusübergänge sind als Daten im Backend definiert (`app/workflow/transitions.py`) und werden für API, Kanban, Dokumentation und Tests aus dieser Definition abgeleitet.
5. **Zuverlässigkeit vor Geschwindigkeit:** Bewerbungseingang und Versandaufträge werden in derselben Datenbanktransaktion gespeichert (transaktionale Outbox). Hintergrundjobs sind idempotent.
6. **Datensparsamkeit und Löschbarkeit:** Personenbezogene Daten liegen gebündelt an der Bewerbung (keine zentrale „Person“), damit Löschung vollständig und nachweisbar möglich ist. Statistiken werden vor der Löschung in anonymisierte Fakten überführt.
7. **Keine externen Cloud-Dienste zur Laufzeit:** Keine CDNs, keine externen Schriftarten, kein externes CAPTCHA, keine KI-Dienste.

## 2. Technologie-Stack

Der im Pflichtenheft vorgeschlagene Stack wird ohne Abweichung übernommen. Ergänzt werden nur Bibliotheken und reine Entwicklungs-/Testdienste.

| Komponente | Technologie | Begründung / Hinweis |
|---|---|---|
| Frontend | React 19, TypeScript, Vite | Wie vorgegeben. Vite für schnellen Build ohne Server-Komponente. |
| UI-Bausteine | Eigene Komponenten auf Basis von Radix UI Primitives | Barrierefreie, tastaturbedienbare Grundbausteine (Dialog, Menü, Tabs) ohne fremdes Corporate Design. |
| Datenabruf | TanStack Query, typisierter Client aus OpenAPI generiert | Kein manuelles Duplizieren von API-Typen. |
| Formulare | react-hook-form + zod | Clientseitige Validierung; die serverseitige Validierung bleibt maßgeblich. |
| Kanban | dnd-kit | Drag & Drop mit Tastatursteuerung (Barrierefreiheit). |
| Diagramme | Recharts | Statistiken (ST-02). |
| Backend | Python 3.12, FastAPI, Pydantic v2 | Wie vorgegeben; OpenAPI wird automatisch erzeugt. |
| ORM / Migrationen | SQLAlchemy 2.0, Alembic | Versionierte Migrationen, Optimistic Locking über `version_id_col`. |
| Datenbank | PostgreSQL 17 | Wie vorgegeben. |
| Hintergrundaufgaben | Celery 5 + Redis 7, Celery Beat als Aufgabenplanung | Wie vorgegeben. Redis ist nur Broker; der fachliche Zustand liegt immer in PostgreSQL. |
| LDAP | `ldap3` | Reines Python, unterstützt LDAPS/STARTTLS mit eigener CA-Liste. |
| Passwort-Hashing | `argon2-cffi` (Argon2id) | SI-01. |
| MFA | TOTP (RFC 6238) via `pyotp`, Wiederherstellungscodes | SI-01; funktioniert ohne externe Dienste. |
| Geheimnisverschlüsselung | `cryptography` (AES-256-GCM) mit Master-Key aus Docker-Secret | LDAP-Bind-Passwort, SMTP-Passwort, MFA-Secrets. |
| Dateiprüfung | `python-magic` (libmagic), strukturelle Prüfungen (PDF-Header, DOCX-ZIP-Struktur ohne Makros, Pillow-Verifikation für Bilder) | BW-02, AT-03. |
| Schadsoftwareprüfung | ClamAV (`clamav/clamav`), Anbindung über clamd INSTREAM (TCP) | Wie vorgegeben. |
| E-Mail-Vorlagen | Jinja2 in Sandbox-Umgebung mit `StrictUndefined` | Nicht auflösbare Platzhalter werden vor dem Versand erkannt (EM-01). |
| Exporte | `openpyxl` (Excel), CSV-Modul | ST-02, DS-02. |
| Kalender | `icalendar` | ICS-Dateien (VG-01). |
| QR-Codes | `segno` | ST-01. |
| Reverse-Proxy | Nginx (projekteigener Container) | Liefert das Frontend aus, leitet `/api` weiter, Rate-Limits, Sicherheits-Header. Läuft hinter dem vorhandenen externen Reverse-Proxy. |
| E2E-Tests | Playwright inkl. axe-core | Wie vorgegeben; axe-core für WCAG-Prüfungen des Portals. |
| Lasttests | Locust | AT-32; Python wie das Backend. |
| Nur Entwicklung/Test | Mailpit (SMTP-Testserver), Samba-AD-DC-Testcontainer mit fiktivem Verzeichnis und Test-CA | Ermöglicht automatisierte AD-Tests. Ergebnisse gelten gemäß §30.1 als **Simulation**; reale AD-/SMTP-Tests erfolgen in der Testumgebung des Auftraggebers. |

## 3. Systemkontext

```mermaid
flowchart LR
  subgraph Extern
    B[Bewerber*in<br/>Browser]
    M[Mitarbeitende<br/>Browser]
    RP[Externer Reverse-Proxy<br/>TLS-Terminierung]
    AD[(Active Directory<br/>LDAPS/STARTTLS)]
    SMTP[(SMTP-Server)]
    CVD[(ClamAV-Signaturquelle<br/>Internet oder interner Spiegel)]
  end
  subgraph VR[VAMIREO.recruiting – Docker Compose]
    NX[proxy<br/>Nginx + Frontend]
    BE[backend<br/>FastAPI]
    WK[worker<br/>Celery]
    SC[scheduler<br/>Celery Beat]
    DB[(db<br/>PostgreSQL)]
    RD[(redis)]
    AV[clamav]
    FS[(documents<br/>Volume)]
  end
  B --> RP
  M --> RP
  RP --> NX
  NX --> BE
  BE --> DB
  BE --> RD
  BE --> FS
  BE --> AD
  WK --> DB
  WK --> RD
  WK --> FS
  WK --> AV
  WK --> SMTP
  WK --> AD
  SC --> RD
  AV --> CVD
```

## 4. Container und Netzwerke (DEP-01)

Compose-Projektname: `vamireo-recruiting` (über `COMPOSE_PROJECT_NAME` änderbar). Alle Netzwerk- und Volume-Namen sind ausdrücklich als `<Projektname>_<Name>` gesetzt (z. B. `vamireo-recruiting_internal`, `vamireo-recruiting_db_data`), um Namenskonflikte mit anderen Projekten auszuschließen.

| Dienst | Image | Netzwerke | Veröffentlichter Port | Healthcheck | Persistenz |
|---|---|---|---|---|---|
| `proxy` | `nginx:1.30-alpine` (stabile Linie) + Frontend-Build | `edge` | `${RECRUITING_HTTP_BIND:-127.0.0.1}:${RECRUITING_HTTP_PORT:-8480}` | `GET /healthz` | – |
| `backend` | eigenes Image (Python 3.12-slim) | `edge`, `internal`, `egress` | keiner | `GET /api/health/ready` (DB, Redis) | `documents` |
| `worker` | gleiches Image wie `backend` | `internal`, `egress` | keiner | `celery inspect ping` | `documents` |
| `scheduler` | gleiches Image wie `backend` | `internal` | keiner | Prozessprüfung | – |
| `db` | `postgres:17-alpine` | `internal` | keiner | `pg_isready` | `db_data` |
| `redis` | `redis:7-alpine`, Passwort aus Docker-Secret | `internal` | keiner | `redis-cli ping` | `redis_data` (unkritisch) |
| `clamav` | `clamav/clamav:1.4` | `internal`, `clamav_update` | keiner | `clamdcheck.sh` | `clamav_db` |

- `internal` ist als `internal: true` deklariert: kein Zugang ins Internet, keine Port-Veröffentlichung. Datenbank, Redis und ClamAV sind damit standardmäßig nicht erreichbar.
- `egress` erlaubt `backend` und `worker` ausgehende Verbindungen zu LDAP und SMTP.
- `clamav_update` erlaubt nur `freshclam` den Abruf von Signaturen (Quelle konfigurierbar, siehe OE-13).
- Alle Dienste: `restart: unless-stopped`, Ressourcenlimits (`deploy.resources.limits`) über `.env` konfigurierbar, Logs als JSON ohne personenbezogene Inhalte.
- Konfigurationsdateien: `compose.yaml` (Produktivbasis), `compose.dev.yaml` (Hot-Reload, Mailpit, Test-AD, offene Debug-Ports nur auf `127.0.0.1`), `compose.test.yaml` (CI und E2E).
- Secrets (`master_key`, `db_owner_password`, `db_app_password`, `redis_password`) werden als Docker-Secrets aus einem Verzeichnis außerhalb des Repositorys eingebunden (`scripts/generate-secrets.sh`). Das erste Administratorkonto wird per CLI angelegt; dafür gibt es kein Secret. `.env.example` enthält keine Geheimnisse.

## 5. Schnittstellentrennung

| Bereich | Präfix | Authentifizierung | Schutzmaßnahmen |
|---|---|---|---|
| Öffentliches Portal (UI) | `/karriere/…` | keine | CSP, keine internen Bundles im Initial-Load |
| Öffentliche API | `/api/public/v1/…` | keine | Eigener Router ohne Zugriff auf interne Services außer Eingang; strikte Rate-Limits (Nginx + Redis); Honeypot + Zeitprüfung; Größenlimits |
| Interne Anwendung (UI) | `/app/…` (Anmeldung unter `/app/`, keine eigene Route) | Sitzung | – |
| Interne API | `/api/internal/v1/…` | Sitzungs-Cookie + CSRF-Token | Policy-Prüfung pro Endpunkt und Objekt |
| API-Dokumentation | `/api/internal/v1/openapi.json` | Sitzung + Berechtigung `system.api_docs.read` | Standardmäßig deaktiviert (`RECRUITING_API_DOCS_ENABLED=false`); keine Swagger-Oberfläche (keine externen Skripte) |
| Health | `/api/health/live`, `/api/health/ready` | keine | Gibt nur `ok`/`fail` zurück, keine Details |

Optional kann der externe Reverse-Proxy das öffentliche Portal unter einem eigenen Hostnamen veröffentlichen und `/app` sowie `/api/internal` nur aus dem internen Netz zulassen (OE-14). Die Anwendung funktioniert auch ohne diese Trennung, weil die Zugriffskontrolle serverseitig erfolgt.

## 6. Backend-Architektur

Schichten (von außen nach innen):

1. **API-Router** (`app/api/public`, `app/api/internal`): Eingabevalidierung (Pydantic), Authentifizierung, Aufruf genau eines Service-Use-Cases. Keine Geschäftslogik.
2. **Autorisierung** (`app/authz`): Berechtigungskatalog, effektive Rechte, objektbezogene Policy `authorize(user, permission, obj)`. Wird pro Anfrage neu aus der Datenbank geladen (mit Request-Cache), damit entzogene Rechte sofort greifen (AT-59).
3. **Services** (`app/services`): Use-Cases in Transaktionen; schreiben Audit-Einträge und Outbox-Nachrichten in derselben Transaktion.
4. **Workflow** (`app/workflow`): Statusdefinitionen, Übergangsmatrix, Vorbedingungen, Folgeaktionen.
5. **Modelle** (`app/models`) und Datenbankzugriff.
6. **Hintergrundjobs** (`app/workers`): Mailversand, Virenscan, Wiedervorlagen, Eskalationen, Fristen, Löschroutine, LDAP-Revalidierung, Bereinigung.

Querschnittsthemen:

- **Fehlerbehandlung:** Einheitliches Fehlerformat (`code`, `message` auf Deutsch, `field_errors`). Interne Fehler geben nur eine Fehlerreferenz zurück; die Protokolle enthalten Stacktraces, aber keine Request-Bodies und keine Bewerberdaten (SI-01).
- **Zeit:** Speicherung als `timestamptz` (UTC); Anzeige und fachliche Datumsberechnung (Fristen, Arbeitstage, Bewerbungsjahr) in `Europe/Berlin`.
- **Konfiguration:** Infrastruktur über Umgebungsvariablen. Fachliche und LDAP/SMTP-Konfiguration in der Datenbank, versioniert und ohne Neustart wirksam (AT-54). Jede Änderung erhöht eine Konfigurationsversion; Prozesse laden bei geänderter Version neu.
- **Geheimnisse:** AES-256-GCM-verschlüsselt in der Datenbank; API gibt nur `"gesetzt": true/false` zurück; Schlüsselrotation über CLI.

## 7. Authentifizierung und Sitzungen

### 7.1 Anmeldung

Die Anmeldeseite trennt die Kontotypen sichtbar („Domänenkonto“ / „Lokales Konto“). Es gibt keinen automatischen Wechsel auf das jeweils andere Verfahren (AUTH-01, §5.5). Benutzernamen sind systemweit eindeutig; bei einem Konflikt zwischen einem LDAP-Benutzer und einem bestehenden lokalen Konto wird der LDAP-Benutzer nicht angelegt, und es entsteht ein Audit-Eintrag.

**LDAP-Ablauf:**

1. Rate-Limit je IP und Benutzername prüfen.
2. TLS-Verbindung (LDAPS oder STARTTLS) mit Zertifikatsprüfung gegen die konfigurierten CA-Zertifikate. Unverschlüsselte Verbindungen und das Abschalten der Prüfung sind nicht vorgesehen (AT-56).
3. Service-Bind mit Bind-DN und Suche nach dem Benutzer (Eingabe LDAP-escaped); genau ein Treffer erforderlich.
4. Kontostatus prüfen: AD-Modus wertet `userAccountControl` (Bit `ACCOUNTDISABLE`), `accountExpires` und `lockoutTime` aus; der Modus „generisches LDAP“ verwendet einen konfigurierbaren Aktiv-Filter.
5. Bind mit Benutzer-DN und eingegebenem Passwort. Das Passwort wird weder gespeichert noch protokolliert.
6. Mitgliedschaft in der **einen** konfigurierten Gruppe prüfen (verschachtelte Gruppen optional über `LDAP_MATCHING_RULE_IN_CHAIN` 1.2.840.113556.1.4.1941).
7. Benutzerprofil über die stabile Verzeichnis-ID (`objectGUID`) finden oder anlegen. Neue Profile erhalten **keine** Rollen. Aktualisiert werden nur Vorname, Nachname, Benutzername und E-Mail; Rollen und Zuordnungen bleiben unberührt (AT-58).
8. Interne Deaktivierung prüfen; sie hat Vorrang (AT-61).
9. MFA, falls für den Benutzer aktiv oder per Richtlinie verpflichtend.
10. Sitzung anlegen, `ldap_verified_at = now`.

Fehlermeldungen an den Benutzer sind einheitlich („Anmeldung fehlgeschlagen“). Den genauen Grund (Gruppe fehlt, Konto deaktiviert, Zertifikat ungültig …) hält das Audit-Log fest.

### 7.2 Sitzungen

- Serverseitige Sitzungen in PostgreSQL; im Browser liegt nur ein zufälliges Token (Cookie `__Host-vr_session`, `HttpOnly`, `Secure`, `SameSite=Strict`). In der Datenbank wird nur ein Hash des Tokens gespeichert.
- CSRF-Schutz durch ein Synchronizer-Token im Header `X-CSRF-Token` für alle zustandsändernden Anfragen.
- Inaktivitätsablauf (Vorschlag 30 min) und absoluter Ablauf (Vorschlag 10 h) sind konfigurierbar (OE-19).
- Die Rechte werden bei jeder Anfrage aus der Datenbank ermittelt; es werden keine Rollen im Cookie oder Token zwischengespeichert.

### 7.3 LDAP-Revalidierung (AT-51, AT-52)

- Ein Job (`ldap_revalidate_sessions`) prüft alle aktiven LDAP-Sitzungen im konfigurierten Intervall (Standard 300 s) per Service-Bind: Konto aktiv, Gruppe vorhanden.
- Zusätzlich prüft die Anfrage-Middleware: Ist `ldap_verified_at` älter als das Intervall, wird synchron geprüft (kurzer Timeout). Damit hängt die Garantie „spätestens nach dem Prüfintervall“ nicht allein von der pünktlichen Ausführung des Jobs ab.
- Ergebnis „entzogen“ → Sitzung `revoked`. Ergebnis „nicht prüfbar“ (LDAP nicht erreichbar) → Sitzung `suspended`. Der Benutzer sieht dann einen Hinweis; sobald eine erneute Prüfung gelingt, wird die Sitzung wieder freigegeben. Neue LDAP-Anmeldungen sind in diesem Zustand nicht möglich. Lokale Konten bleiben nutzbar (AT-53).

## 8. Dokumentenverarbeitung (BW-02)

```mermaid
sequenceDiagram
  participant P as Portal
  participant API as Public API
  participant FS as Staging-Speicher
  participant DB as PostgreSQL
  participant W as Worker
  participant AV as ClamAV
  P->>API: POST /uploads (Datei, submission_key)
  API->>API: Größe, Endung, Magic Bytes, Strukturprüfung
  API->>FS: Speichern unter Zufalls-ID (staging)
  API->>DB: document(status=staging, expires_at)
  API-->>P: upload_token
  P->>API: POST /applications (Daten, upload_tokens, submission_key)
  API->>DB: Transaktion: Bewerbung, Dokumente zuordnen (scan=pending), Outbox
  API-->>P: Bewerbungsnummer
  W->>FS: Datei lesen
  W->>AV: INSTREAM
  AV-->>W: OK / FOUND
  W->>DB: scan=clean | infected (Quarantäne) | error (Retry)
```

- Zulässig: PDF, DOCX, JPG, PNG. Geprüft wird der tatsächliche Inhalt (Magic Bytes und Struktur), nicht der vom Browser gemeldete MIME-Typ (AT-03). DOCX mit Makros (`vbaProject.bin`) wird abgewiesen.
- Grenzwerte (Standard 20 MB je Datei, 50 MB je Bewerbung) sind in der Datenbank konfigurierbar und gelten zusätzlich als `client_max_body_size` in Nginx.
- Speicherung im Volume `documents` außerhalb jedes Web-Roots, Dateiname ist eine UUID, Unterverzeichnisse nach Präfix. Der Originaldateiname wird nur als Metadatum gespeichert.
- Nur Dokumente mit `scan_status = clean` können angezeigt oder heruntergeladen werden. `infected` wird in ein Quarantäneverzeichnis verschoben und ist für Fachanwender nicht abrufbar (AT-04). Bei `error` (ClamAV nicht erreichbar) gibt es begrenzte Wiederholungen; danach erscheint ein sichtbarer Hinweis und die Datei bleibt gesperrt.
- Download nur über die interne API nach Policy-Prüfung, mit Audit-Eintrag, `Content-Disposition: attachment` und `X-Content-Type-Options: nosniff` (AT-44).
- Ein Bereinigungsjob löscht alle 15 Minuten Staging-Dateien ohne Bewerbung, die älter als 2 Stunden sind, sowie verwaiste Dateien ohne Datenbankeintrag.

## 9. E-Mail-Versand (WF-01, EM-01)

- Jeder Versandwunsch ist ein Datensatz in `email_messages` (Outbox und Kommunikationshistorie zugleich). Er wird in derselben Transaktion wie der fachliche Vorgang geschrieben.
- Nach dem Commit wird der Versand-Task sofort angestoßen; zusätzlich fragt ein Dispatcher alle 15 s ausstehende Nachrichten ab (NF-04: erster Versuch innerhalb von 60 s).
- Der Dispatcher reserviert Nachrichten mit `SELECT … FOR UPDATE SKIP LOCKED` und einer zeitlich begrenzten Lease. So versendet kein zweiter Worker dieselbe Nachricht.
- Zustände: `ausstehend` → `an SMTP übergeben` | `fehlgeschlagen`. Wiederholungen mit begrenztem Backoff (1 min, 5 min, 15 min, 1 h, 4 h, 12 h; Standard max. 6 Versuche). Danach bleibt die Nachricht endgültig `fehlgeschlagen`, ist im Dashboard sichtbar und kann manuell erneut eingeplant werden. Es gibt keine Endlosschleifen.
- Fehlertexte werden gekürzt und von Zugangsdaten bereinigt gespeichert.
- Statusübergänge, deren Bedeutung „an SMTP übergeben“ ist (Eingeladen, Zusage erteilt, Abgelehnt), werden erst bei erfolgreicher Übergabe vollzogen (siehe `WORKFLOW_STATUSMATRIX.md`).
- Die Übergabe an SMTP ist kein Zustellnachweis; die Oberfläche benennt den Zustand entsprechend.

## 10. Hintergrundjobs und Zeitplan

| Job | Intervall | Idempotenz |
|---|---|---|
| `mail_dispatch` | ereignisgesteuert + alle 15 s | Lease + Statusmaschine pro Nachricht |
| `document_scan` | ereignisgesteuert + alle 1 min für offene Scans | Status `pending` → Ergebnis; erneuter Scan unschädlich |
| `ldap_revalidate_sessions` | konfigurierbar, Standard 5 min | rein lesend |
| `followups_due` | stündlich (NF-09) | Statuswechsel `offen → fällig` + Aufgabe + Nachricht in einer Transaktion |
| `escalations` | stündlich | Eindeutiger Schlüssel `(task_id, level)` |
| `job_postings_schedule` | alle 5 min | Veröffentlichen/Deaktivieren nach Zeitstempel |
| `retention_run` | täglich 02:30 (NF-08) | Löscht nur, was fällig und nicht gesperrt ist |
| `pool_expiry` | täglich | wie oben |
| `staging_cleanup` | alle 15 min | – |
| `session_cleanup` | stündlich | – |

## 11. Frontend-Architektur

- Eine SPA mit zwei Bereichen: **Portal** (`/karriere`) und **interne Anwendung** (`/app`). Interne Funktionen werden per Code-Splitting nachgeladen und sind nicht Teil des Portal-Bundles.
- Design-Tokens als CSS Custom Properties (`src/styles/tokens.css`), helles und dunkles Thema, Primärfarbe und Logo aus der Konfiguration (`GET /api/public/v1/branding`).
- Vorläufige Tokens, aus dem bereitgestellten Logo und dem Pflichtenheft abgeleitet. Sie sind bis zum Eingang der Designreferenzen **nicht final** (OE-04):

| Token | Wert | Herkunft |
|---|---|---|
| `--color-primary` | `#0069b4` | Pflichtenheft (Lebenshilfe-Blau) |
| `--color-brand-navy` | `#0b2d5b` (vorläufig) | Schriftzug „VAMIREO“ im Logo, Wert geschätzt |
| `--color-brand-teal` | `#14b8b3` (vorläufig) | Schriftzug „recruiting“ im Logo, Wert geschätzt |
| Schrift | Systemschrift-Stack | Keine externen Fonts; Hausschrift nach Referenz (OE-04) |

- Das Original-Logo (`assets/branding/vamireo-recruiting-logo-original.webp`) wird unverändert eingebunden; es werden keine Ersatz- oder Neuzeichnungen erstellt (UI-01, AT-36). Die Datei hat einen großzügigen weißen Rand; die Oberfläche wählt den sichtbaren Ausschnitt per CSS (`object-fit`), ohne die Datei zu verändern. Ausgeliefert wird sie byte-identisch über `/api/public/v1/branding/logo`.
- Barrierefreiheit: semantisches HTML, sichtbarer Fokus, Tastaturbedienung aller Funktionen inklusive Kanban, Kontrast ≥ 4,5:1, Fehlermeldungen mit `aria-describedby`, automatisierte axe-Prüfungen in Playwright (NF-10, AT-41).

## 12. Sicherheit (SI-01) – Übersicht

| Thema | Maßnahme |
|---|---|
| Transport | HTTPS am externen Proxy; HSTS; LDAP nur mit TLS und Zertifikatsprüfung; SMTP mit STARTTLS/TLS (Klartext nur mit ausdrücklicher Admin-Bestätigung für interne Relays, OE-03) |
| Injection | Ausschließlich parametrisierte Abfragen (SQLAlchemy); LDAP-Filter-Escaping; Jinja2-Sandbox |
| XSS | React-Escaping; Stellenbeschreibungen ab 0.2.0 als reiner Text mit Zeilenumbrüchen (kein HTML, kein Markdown, siehe §16.5); strikte CSP ohne `unsafe-inline` |
| CSRF | SameSite=Strict + Synchronizer-Token |
| Clickjacking | `frame-ancestors 'none'` für `/app`; für `/karriere` konfigurierbare Allowlist zur Einbettung in die Unternehmenswebsite (OE-14) |
| Brute Force / Spam | Rate-Limits (Nginx `limit_req` + Redis), Kontosperre auf Zeit für lokale Konten, Honeypot und Mindestausfüllzeit im Portal; optional selbst gehostetes Proof-of-Work (OE-12) |
| Passwörter | Argon2id; Mindestlänge 12; Prüfung gegen eine lokal mitgelieferte Liste häufiger Passwörter |
| Protokolle | Keine Bewerberdaten in technischen Logs; Audit-Log nur mit Referenzen |
| Lieferkette | `pip-audit`, `npm audit`, Trivy-Image-Scan in CI; gepinnte Abhängigkeiten |
| Admin-Missbrauch | Niemand kann sich selbst Rollen zuweisen; Vergabe fachlicher Rollen wird protokolliert und optional gemeldet (siehe `ROLLEN_RECHTE.md`) |

## 13. Datensicherung, Wiederherstellung, Update

- `scripts/backup.sh`: `pg_dump -Fc` und Archiv des `documents`-Volumes sowie des Löschjournals, verschlüsselt mit `age` (öffentlicher Schlüssel auf dem Server, privater Schlüssel offline). Ablage in einem konfigurierbaren Zielverzeichnis; Rotation nach konfigurierter Aufbewahrung (NF-05, OE-21).
- **Löschjournal:** Jede Löschung schreibt zusätzlich einen Eintrag (Bewerbungs-UUID, Zeitpunkt, Regel – keine personenbezogenen Daten) in ein Append-only-Journal im eigenen Volume `deletion_journal`. Dieses Journal ist nicht Teil des wiederherzustellenden Datenbankstands.
- `scripts/restore.sh`: Die Anwendung startet im Wartungsmodus (kein Login außer lokalem Admin, kein Mailversand, Portal geschlossen). Dann werden Datenbank und Dokumente wiederhergestellt, über `recruiting-cli reapply-deletions` alle seit dem Backup erfolgten Löschungen aus dem aktuellen Journal erneut angewendet und die Löschroutine ausgeführt. Ausstehende Mails aus dem Backup-Zeitraum werden zur manuellen Prüfung markiert. Erst danach wird der Betrieb freigegeben (AT-25, AT-31).
- `scripts/update.sh`: Backup → Images ziehen/bauen → `alembic upgrade head` in einem einmaligen Container → Neustart → Healthcheck. Migrationen sind vorwärtsgerichtet; ein Rollback erfolgt über das Backup (AT-30).

## 14. Projektstruktur (Zielbild)

```text
VAMIREO.recruiting/
├── README.md, CHANGELOG.md, CLAUDE.md, LICENSE
├── .env.example
├── compose.yaml                 # Produktivbasis
├── compose.dev.yaml             # Entwicklung (Hot-Reload, Mailpit, Test-AD)
├── compose.test.yaml            # CI / E2E
├── .github/workflows/           # Lint, Tests, Build, Abhängigkeits- und Image-Scan
├── assets/branding/             # Original-Logo (unverändert)
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── cli.py               # create-admin, rotate-key, reapply-deletions, seed-demo
│   │   ├── core/                # config, crypto, logging, time, errors, ratelimit
│   │   ├── db/                  # engine, session, base
│   │   ├── models/              # SQLAlchemy-Modelle je Fachbereich
│   │   ├── schemas/             # Pydantic-Ein-/Ausgabemodelle
│   │   ├── authn/               # ldap, local, mfa, sessions, csrf
│   │   ├── authz/               # permissions (Katalog), policy, scopes
│   │   ├── workflow/            # states, transitions, guards, effects
│   │   ├── services/            # applications, jobs, documents, scanning, mail,
│   │   │                        # templates, followups, escalation, interviews,
│   │   │                        # pool, retention, stats, export, audit, numbering
│   │   ├── api/
│   │   │   ├── public/          # jobs, uploads, applications, privacy, consent, branding
│   │   │   └── internal/        # auth, me, users, roles, org, jobs, applications,
│   │   │                        # documents, assignments, decisions, followups,
│   │   │                        # interviews, communications, dashboard, stats,
│   │   │                        # pool, dsr, audit, admin/*
│   │   └── workers/             # celery_app, beat_schedule, tasks/*
│   └── tests/
│       ├── unit/
│       ├── integration/         # gegen echte PostgreSQL/Redis/ClamAV/Test-AD
│       ├── api/                 # AT-Fälle auf API-Ebene
│       └── fixtures/            # ausschließlich fiktive Testdaten
├── frontend/
│   ├── Dockerfile
│   ├── package.json, vite.config.ts, tsconfig.json
│   └── src/
│       ├── main.tsx, app/       # Router, Provider, Layouts
│       ├── design/              # tokens.css, Themes
│       ├── components/          # UI-Bausteine
│       ├── portal/              # öffentliches Portal
│       ├── features/            # auth, dashboard, applications, jobs, interviews,
│       │                        # communications, pool, stats, admin, dsr
│       ├── api/                 # generierter OpenAPI-Client
│       └── i18n/de.ts           # alle Oberflächentexte
├── e2e/                         # Playwright-Tests (AT-xx)
├── load/                        # Locust-Szenarien (AT-32)
├── deploy/
│   ├── nginx/                   # nginx.conf, Sicherheits-Header, Rate-Limits
│   ├── test-ad/                 # fiktives Test-Verzeichnis, Test-CA, ungültiges Zertifikat
│   └── clamav/
├── scripts/                     # backup.sh, restore.sh, update.sh, uninstall.sh
└── docs/
    ├── PFLICHTENHEFT_VAMIREO_recruiting.md
    ├── ARCHITEKTUR.md, DATENMODELL.md, ROLLEN_RECHTE.md
    ├── WORKFLOW_STATUSMATRIX.md, ANFORDERUNGSMATRIX.md
    ├── ENTWICKLUNGSPLAN.md, OFFENE_ENTSCHEIDUNGEN.md
    └── (ab Phase 1/6) INSTALLATION.md, ADMINISTRATION.md, BENUTZERHANDBUCH.md,
        DATENSCHUTZ.md, SICHERHEIT.md, BACKUP_RESTORE.md, UPDATE.md,
        TESTPLAN.md, TESTREPORT.md
```

## 15. Deinstallation

`scripts/uninstall.sh` stoppt das Compose-Projekt und entfernt Container und Netzwerke ausschließlich über den Projektnamen. Volumes werden nur nach ausdrücklicher Bestätigung gelöscht (`--purge-data`). Andere Compose-Projekte bleiben unberührt (ARCH-01, AT-35).

## 16. Umsetzungsstand

### 16.1 Umgesetzt in 0.1.0 (Phase 1)

- Compose-Stack mit `proxy`, `migrate`, `backend`, `worker`, `scheduler`, `db`, `redis`. Alle Container sind schreibgeschützt, ohne zusätzliche Capabilities und mit `no-new-privileges`.
- Lokale und LDAP-Anmeldung, Sitzungen, CSRF, MFA, Rollen mit Geltungsbereichen, Stellvertretungen, Organisationsbaum, Audit-Hash-Kette.
- Hintergrundjobs: LDAP-Revalidierung (jede Minute für fällige Sitzungen), Sitzungsbereinigung (15 min), Bereinigung der Anmeldeversuche (6 h).
- Minimales Bewerbungsmodell mit Lese-Endpunkten als Prüfobjekt für die Rechteprüfung.

### 16.2 Abweichungen vom Plan (0.1.0)

| Plan | Umsetzung | Begründung |
|---|---|---|
| Typisierter API-Client aus OpenAPI generiert | Handgeschriebener Client (`src/api/client.ts`, `types.ts`) | Kleiner API-Umfang in Phase 1. Ein Generator wird eingeführt, sobald die fachlichen Endpunkte (Phase 2/3) hinzukommen. |
| Radix UI, react-hook-form, zod | Eigene Komponenten auf Basis nativer Elemente (`<dialog>`, Formulare) | Weniger Abhängigkeiten; Barrierefreiheit über native Semantik. Neubewertung mit Kanban und Portal. |
| SQLAlchemy 2.0 | SQLAlchemy 2.1 | aktuelle Version, API-kompatibel |
| API-Dokumentation unter `/api/internal/docs` | nur `openapi.json` für Berechtigte, keine Swagger-Oberfläche | Swagger UI lädt Skripte von einem CDN (Verstoß gegen „keine externen Laufzeitabhängigkeiten“) |
| `i18n/de.ts` für alle Texte | Texte direkt in den Komponenten (nur Deutsch) | Eine Sprache gefordert; Auslagerung bei Bedarf |
| Rate-Limits über Nginx und Redis | Nginx `limit_req` (Anmeldung 10/min, API 20/s je IP) und datenbankgestützte Zählung fehlgeschlagener Anmeldungen | Zustand bleibt in PostgreSQL; Redis bleibt reiner Broker |
| Geltungsbereich „Beteiligung“ | im Datenmodell vorhanden, Vergabe gesperrt | seit 0.5.0 freigeschaltet (siehe 16.10) |
| Pre-Commit-Hooks | nicht eingerichtet; dieselben Prüfungen laufen in der CI | – |

### 16.3 Noch nicht umgesetzt (laut Entwicklungsplan später)

Stand 0.5.0: Backup-, Restore-, Update- und Deinstallationsskripte (Phase 6). Übergänge T17–T22 kamen mit 0.4.0, Löschfristen und Löschjournal mit 0.5.0. `app/workflow` enthält seit 0.2.0 den Übergang T01 (`workflow/intake.py`), seit 0.3.0 T02–T16 und T23–T27 (`workflow/transitions.py`, `workflow/engine.py`).

### 16.4 Build hinter TLS-prüfenden Proxys

Beide Dockerfiles akzeptieren ein optionales BuildKit-Secret `extra_ca` (PEM). Es wird nur während `pip`/`npm` verwendet und landet nicht im Image (siehe `INSTALLATION.md` §3.3).

### 16.5 Umgesetzt in 0.2.0 (Phase 2 – Bewerbungseingang)

- Neuer Container `clamav` (clamd, INSTREAM über das interne Netz). Signaturaktualisierung über ein eigenes Netz `clamav_update`; abschaltbar mit `RECRUITING_CLAMAV_NO_FRESHCLAMD` (OE-13).
- Volume `documents` für Bewerbungsunterlagen, nur in `backend` und `worker` eingebunden. Ablage `incoming/` → `clean/` oder `quarantine/`; nur Dateien mit Status `clean` sind abrufbar (`services/documents.py`).
- Transaktionale Outbox für E-Mails (`email_messages`): Versandauftrag in derselben Transaktion wie die Bewerbung, Versand durch den Worker mit gestaffelten Wiederholungen, nach dem letzten Versuch Status `fehlgeschlagen` und eine Aufgabe für die Personalabteilung.
- Öffentliches Portal unter `/karriere/` (eigener Vite-Einstiegspunkt `portal.html`, keine Anmeldung, eigene CSP). Öffentliche API unter `/api/public/v1/` mit Formular-Token (HMAC, Mindestausfüllzeit), verstecktem Feld und `submission_key` gegen Doppelabsendungen.
- Nginx: eigene Rate-Limit-Zonen für Uploads (30/min) und Absendungen (6/min) je IP; `client_max_body_size` 52 MB nur für die Upload-Endpunkte, sonst 2 MB.
- Nummernkreise `number_ranges` (Bewerbungen `BW-JJJJ-NNNNNN`, Stellen `ST-JJJJ-NNNN`, OE-17).
- Oberfläche im VAMIREO-Design: Kopfzeile (Logo, Unternehmensname, Benachrichtigungen, Benutzereinstellungen, Profilbild) und Seitennavigation mit Anwendungsumschalter („recruiting“, „sys“, optional Links zu VAMIREO.doku/erp/project) und aufklappbaren Gruppen (`frontend/src/components/shell/`). Die Angaben für Kopfzeile und Umschalter liefert `GET /auth/me` im Feld `workspace`; das eigene Profilbild liegt in `user_avatars` und ist nur für die Person selbst abrufbar (`/auth/me/avatar`).
- Scheduler-Aufgaben: Mail-Versand (15 s), Virenprüfung (30 s), Bereinigung nicht abgesendeter Uploads (1 h), zeitgesteuerte Veröffentlichung und Ablauf von Stellen (5 min).

### 16.6 Abweichungen vom Plan (0.2.0)

| Plan | Umsetzung | Begründung |
|---|---|---|
| Stellenbeschreibung als Markdown mit Allowlist-Bereinigung | reiner Text, Zeilenumbrüche bleiben erhalten | Kein HTML-Pfad, damit keine XSS-Fläche. Formatierung (Listen, Hervorhebungen) bei Bedarf in einer späteren Version. |
| Hintergrundaufgaben nur über den Scheduler | zusätzlich Sofortanstoß nach dem Commit in einem eigenen Thread (`workers/trigger.py`) | Eingangsbestätigung innerhalb von 60 s (AT-06), ohne dass die Anfrage auf den Broker wartet. Fällt Redis aus, übernimmt der Zeitplan. |
| Einbettung des Portals in die Website (iframe) | nicht möglich (`frame-ancestors 'none'`) | Schutz vor Clickjacking; Entscheidung offen (OE-14). Verlinkung und QR-Code funktionieren. |
| Vorschau einer Stelle vor Veröffentlichung im Portal-Layout | nicht umgesetzt | Die Detailansicht im Arbeitsbereich zeigt alle Inhalte; eine echte Portalvorschau folgt. |
| Einstellungen als einzelne Schlüssel speichern | `PUT /admin/settings` mit `{version, values}` | Optimistische Sperre über die Version; verhindert, dass zwei Administratoren sich gegenseitig überschreiben. |
| Navigation: Verwaltung als Abschnitt der Hauptnavigation | eigener Bereich „sys“ im Anwendungsumschalter | Angleichung an VAMIREO.erp (Wunsch des Auftraggebers vom 09.12.2026). Rechteprüfung unverändert serverseitig. |
| Kopfzeile und Seitennavigation folgen dem Farbschema (hell/dunkel) | immer im dunklen VAMIREO-Design; nur der Inhaltsbereich wechselt | wie VAMIREO.erp |
| Logo in der Kopfzeile | Produktlogo „VAMIREO.recruiting“ (Originaldatei) statt Dachmarke „VAMIREO“ | Entscheidung des Auftraggebers vom 09.12.2026 (OE-04): Das aktuelle Produktlogo bleibt. |

### 16.7 Umgesetzt in 0.3.0 (Phase 3 – Bewerbungsworkflow)

- **Übergänge als Daten:** `workflow/transitions.py` beschreibt je Übergang Quellstatus, Ziel(e), Recht und Art (`status`, `assign`, `decide`, `release`). Ein Test gleicht die Tabelle mit `WORKFLOW_STATUSMATRIX.md` ab; ein weiterer prüft alle unzulässigen Paare (AT-27). `workflow/engine.py` führt aus: Zeilensperre (`SELECT … FOR UPDATE`), Versionsprüfung (409 mit aktuellem Status, AT-26), Statushistorie, Audit, Folgeaufgaben.
- **Versandgekoppelte Übergänge** (Einladung, Absage, Direktversand): Der Endpunkt legt die Nachricht in die Outbox und vermerkt `applications.pending_transition`. Erst der Worker setzt nach der SMTP-Übergabe in derselben Transaktion den Zielstatus (Akteur „System“, auslösende Person in `status_history.initiated_by_user_id`). Endgültiger Fehlschlag: Status bleibt, Vermerk `failed`, Aufgabe. Abbruch setzt die Nachricht auf `abgebrochen`.
- **Zuweisungen und Entscheidungen:** Die Aggregationsregel (§5 der Statusmatrix) setzt den Status erst bei einheitlichen Entscheidungen; Widerspruch erzeugt die Aufgabe „Widerspruch klären“. Der Geltungsbereich „Nur zugewiesene Bewerbungen“ wertet aktive Zuweisungen an die Person, vertretene Personen und Mitglieds-Einheiten aus.
- **Werktage:** `services/calendar.py` rechnet mit der Tabelle `holidays`; Fristen, Wiedervorlagen und Eskalationsstufen nutzen dieselbe Funktion.
- **Stündlicher Job** `recruiting.workflow_hourly`: fällige Wiedervorlagen (`FOR UPDATE SKIP LOCKED`) und Eskalationen (`INSERT … ON CONFLICT DO NOTHING` auf `(task_id, level)`). Abweichend von der Jobtabelle (§10) laufen `followups_due` und `escalations` in einer gemeinsamen Aufgabe.
- **Profilbilder** (OE-32): `GET /users/{id}/avatar` für alle angemeldeten internen Benutzer; Akte, Zuweisungsdialog und Entscheidungen zeigen sie an.
- **Oberfläche:** Akte mit Aktionen aus `workflow.transitions` (vom Server berechnet), Dialoge für Übergänge, Weiterleitung und Entscheidung (`pages/work/workflow/`), Tafel (`KanbanBoard.tsx`, Ziehen oder „Status ändern“), Kennzahlen, Kalender, gespeicherte Filter; in „sys“ Feiertage und Fristen.
- **Neue Endpunkte** (alle mit Policy, Abdeckungstest): `POST /applications/{id}/transitions/{key}` (+ `/preview`), `/pending/cancel`, `/assignments`, `/decisions` (+ `/preview`), `PATCH /applications/{id}`, `/notes`, `PUT /rating`, `POST /documents`; `GET /dashboard`, `/calendar`, `/saved-filters`, `/lookups/assignment-targets`, `/lookups/responsible-people`; `/admin/workflow/holidays`, `/admin/workflow/task-rules`.

### 16.8 Umgesetzt in 0.3.1 (Korrekturversion, Ergänzungen des Auftraggebers)

- **Formatierter Text:** Im Browser TipTap 3 (ProseMirror, im Build gebündelt, eigenes nachgeladenes Paket; `injectCSS: false`, damit die CSP ohne `unsafe-inline` auskommt). Im Backend bereinigt `services/richtext.py` jede Eingabe mit `nh3` (Rust-Bibliothek ammonia) gegen eine Positivliste (`p`, `br`, `strong`, `em`, `u`, `s`, `h3`, `h4`, `ul`, `ol`, `li`, `blockquote`, `a` mit `href` in `https`, `http`, `mailto`). Ausgabe im Frontend über eine einzige Komponente `RichText`; HTML wird nur aus Serverantworten dargestellt. Portal-Eingaben bleiben reiner Text und werden maskiert (`plain_to_html`).
- **Rechtstexte:** Das Impressum ist ein weiterer Geltungsbereich (`imprint`) der versionierten `privacy_notices`. Öffentliche Endpunkte `GET /api/public/v1/portal/legal/impressum|datenschutz`, `GET /portal/info` liefert zusätzlich Gesellschaft und Verfügbarkeit der Rechtstexte.
- **Software-Info und Handbuch:** Vite übernimmt `CHANGELOG.md`, `VERSION` und die Handbücher beim Build als Text (`?raw`); Darstellung mit `react-markdown` und `remark-gfm` ohne Ausführung von eingebettetem HTML (`skipHtml`). Keine neue Laufzeitabhängigkeit und kein Endpunkt; der Dockerfile des Frontends kopiert die Dateien in den Build-Kontext.
- **Update-Mitteilungen:** Celery-Aufgabe `recruiting.release_notify` (beim Start des Workers über `worker_ready`, danach alle 5 Minuten, zusätzlich angestoßen beim Aktivieren von SMTP bzw. der Option). `services/release_notes.py` liest `CHANGELOG.md` (im Backend-Image unter `/app/CHANGELOG.md`), wählt die Abschnitte seit der zuletzt gemeldeten Version und stellt je aktivem Konto mit E-Mail-Adresse einen Auftrag in die bestehende Outbox (Idempotenzschlüssel `release:<Version>:<Benutzer-ID>`). Der Stand liegt in `settings` unter `release_notification`. Kein neuer Endpunkt; die Einstellung `release_mail_enabled` und der Stand laufen über `/admin/settings` (Recht `system.settings.manage`).
- **Abweichung:** „sys“ ist für alle angemeldeten Personen sichtbar (Gruppe „Info“ ohne Recht). Verwaltungsseiten bleiben unverändert an Systemrechte gebunden und werden serverseitig geprüft.

### 16.9 Umgesetzt in 0.4.0 (Phase 4 – Kommunikation)

- **Gespräche:** `app/workflow/interviews.py` (Prüfung, Anlage, Werte für Vorlagen, Kalenderdateien, Benachrichtigung der Teilnehmenden, Absage). Übergänge T17–T22 und Verschieben in `app/workflow/engine.py`; Statusänderungen weiterhin nur dort. Neue Endpunkte `POST /applications/{id}/interviews/{iv}/reschedule[/preview]` (Recht `interview.manage`) und `PUT …/record` (Recht `interview.record`), jeweils objektbezogen über `can_application`. Der Policy-Abdeckungstest akzeptiert für Pfade unter `/applications` jetzt neben `object:application.*` auch `object:interview.*`.
- **Kalenderdatei:** `app/services/ics.py` erzeugt RFC-5545-Text (CRLF, Faltung nach 75 Oktetten, Maskierung) ohne neue Abhängigkeit. UID `<uuid>@vamireo-recruiting` je Termin, `SEQUENCE` steigt mit jeder Änderung; `METHOD:REQUEST` mit der SMTP-Absenderadresse als Organisator, sonst `PUBLISH`; Absage `METHOD:CANCEL`/`STATUS:CANCELLED`. Interne Teilnehmende erhalten eine eigene Datei (`UID:intern-…`) ohne Bewerbernamen. Die Datei wird mit dem Versandauftrag in `email_messages.ics_content` gespeichert und von `services/smtp.py` als Anhang `termin.ics` gesendet.
- **Kommunikation:** `POST /applications/{id}/messages[/preview]` (Einzelnachricht ohne Statuswechsel, Positivliste `MANUAL_TEMPLATES`) und `POST /applications/{id}/messages/{m}/resend` (Kopie mit neuem Idempotenzschlüssel `erneut:<id>:<n>`), Recht `application.communication.send`. Vorlagenvorschau `POST /admin/email-templates/{id}/preview` mit fiktiven Beispieldaten (`templates.SAMPLE_VALUES`).
- **Zuständigkeit (P4-06):** Beim Wechsel von `responsible_hr_user_id` über `PATCH /applications/{id}` entstehen Hinweis und Versandauftrag „interne_zuweisung“ (nur mit öffentlicher Adresse, weil die Nachricht einen Link enthält).
- **Dashboard/Kalender:** geplante Gespräche sichtbar mit Recht `interview.read` im Geltungsbereich oder als eingetragene teilnehmende Person (`participant_user_ids @> [user]`).

### 16.10 Umgesetzt in 0.5.0 (Phase 5 – Weitere Funktionen)

- **Löschkonzept:** `app/services/retention.py` berechnet das Löschdatum beim Eintritt in einen beendeten Status (`workflow/engine.py::_close`), verwaltet Löschsperren und Einschränkungen und löscht eine Bewerbung vollständig (`delete_application`: Datensätze per Kaskade, Dateien nach dem Commit, anonymisierter Fakt vorher). Celery-Beat-Eintrag `retention-daily` (02:17 Uhr Europe/Berlin) → `recruiting.retention_daily`. Jede Löschung wird an das Journal im Volume `deletion_journal` (`/data/journal`) angehängt; `recruiting-cli reapply-deletions` wendet es nach einer Wiederherstellung erneut an, `run-retention` startet die Routine sofort.
- **Audit-Aufbewahrung:** `recruiting-cli purge-audit-log [--dry-run]` nutzt die Eigentümerrolle (`migration_database_url`) und setzt für die Transaktion `recruiting.audit_maintenance = 'on'`; nur dann lässt der Trigger `audit_log_immutable` ein `DELETE` zu. `verify_chain` beginnt beim ältesten verbliebenen Eintrag.
- **Bewerberpool:** `app/services/pool.py`; öffentlicher Router `api/public/consent.py` (`/api/public/v1/pool-consent/{token}`, Token nur als SHA-256-Hash gespeichert, Antwort ohne weitere Bewerberdaten; Begrenzung über die allgemeine API-Rate im Proxy). Portalseite `/karriere/einwilligung/:token`.
- **Beteiligung:** `app/services/approvals.py`. T19 erzeugt Anfragen, T21 prüft fehlende erforderliche Freigaben, `_close` zieht offene Anfragen zurück. `authz/policy.py::application_condition` wertet den Geltungsbereich `participation` als „offene Anfrage für eine der Rollen der Zuweisung“ aus.
- **Auswertungen:** `app/services/statistics.py` (laufende Bewerbungen gefiltert über `application_condition(principal, "stats.read")`, gelöschte über `application_facts` nur bei globaler bzw. Einheits-Berechtigung). CSV (Semikolon, BOM, Schutz vor Formel-Injektion) und XLSX ohne zusätzliche Abhängigkeit (minimales Office-Open-XML).
- **Betroffenenrechte:** `GET /applications/{id}/dsr-export` (ZIP mit `data.json` ohne technische Schlüssel und Hashes, dazu geprüfte Dokumente); Einschränkung sperrt Workflow, Notizen, Bewertungen, Uploads und Versand.
- **Policy-Abdeckung:** neuer Marker `require_any_object_permission` („object_any:…“) für den Datenschutzbereich der Akte, der mit einem von mehreren Objektrechten abrufbar ist. Der Abdeckungstest akzeptiert für Pfade unter `/applications` jetzt `object:application.*`, `object:interview.*`, `object:pool.*`, `object:approval.*`, `object:dsr.*` und `object_any:application.*`.
- **Diagramme:** eigene SVG-Säulen und Balkentabellen (keine Diagrammbibliothek); Farbe aus dem Token `--chart-1` (hell `#0069b4`, dunkel `#5aa2e6`), jedes Diagramm mit Tabellenansicht.

### 16.11 Umgesetzt in 0.5.1 (Karriereportal im Stil der Website)

- **Einstellungen:** `SystemSettings.portal_heading`, `portal_intro_html` (bereinigt mit `richtext.sanitize`) und `portal_accent_color` (Validator prüft `contrast_with_white ≥ 4,5`). Keine Migration nötig, die Einstellungen liegen als JSON in `settings`. Prüftexte von Validatoren erscheinen als Feldmeldung (`_field_message`).
- **Portal-Logo:** eigener Eintrag `branding_assets.key = 'portal_logo'`; `PUT/DELETE /api/internal/v1/admin/settings/portal-logo` (Recht `system.settings.manage`), öffentlich `GET /api/public/v1/portal/logo` (404 ohne Upload). `GET /portal/info` liefert zusätzlich `heading`, `intro_html`, `accent_color` und `logo_url`.
- **Oberfläche:** `src/portal/PortalApp.tsx` (Kopf, Navigationsband „Hauptnavigation“, Fußzeile), `JobListPage.tsx` (Leisten mit nativem `details`/`summary`, Stellenanzeige per `useQuery` erst beim Aufklappen, Datenschutz-Leiste), `JobFacts.tsx` (gemeinsame Eckdaten). Portal-Tokens in `src/styles/portal.css` (`--portal-accent`, `--portal-link`, `--portal-band`, `--portal-earth`, `--portal-green`, `--portal-page`); innerhalb von `.portal` wird `--brand` auf die Leistenfarbe gesetzt. Schriftstapel mit „Roboto Condensed“ nur als lokal installierte Schrift; keine Webfonts (OE-51).

### 16.12 Umgesetzt in 0.5.2 (E-Mail-Eingang)

- **Abruf:** `app/services/mail_intake.py` mit `imaplib` aus der Standardbibliothek (keine neue Abhängigkeit). IMAPS oder STARTTLS; TLS-Kontext mit TLS ≥ 1.2, `CERT_REQUIRED`, Hostnamenprüfung und optional eigener CA. Celery-Beat-Eintrag `mail-intake-fetch` (alle 120 s) → `recruiting.mail_intake_fetch`, angestoßen auch nach dem Speichern der Einstellungen und über „Jetzt abrufen“. Höchstens 50 Nachrichten je Durchgang; gegen parallele Durchgänge schützt eine sitzungsbezogene Advisory-Sperre auf einer eigenen Verbindung. Jede Nachricht wird gespeichert und committet, erst danach auf dem Server verschoben (`UID MOVE`, sonst `COPY` + `\Deleted` + `UID EXPUNGE`/`EXPUNGE`) bzw. gelöscht. Wurde etwas abgeholt, folgt die Virenprüfung (`scan_pending`).
- **Anhänge:** gespeichert über `documents.store_upload` mit denselben Typ- und Größenprüfungen wie im Portal, als `application_documents` mit `inbound_mail_id`. Die Quarantäne-Aufgabe für die Personalabteilung entsteht erst nach der Übernahme in eine Bewerbung.
- **Bereinigung:** Beat-Eintrag `mail-intake-purge` (02:47 Uhr Europe/Berlin) löscht Nachrichten nach `purge_after` samt Dateien.
- **Endpunkte:** `/api/internal/v1/admin/mail-intake` (GET/PUT, `POST /test`, `POST /fetch`; Recht `system.mail_intake.manage`) und `/api/internal/v1/mail-intake` (Liste, Zähler, Detail, Download, `discard`, `restore`, `attach`; Recht `application.mail_intake`, Zuordnen zusätzlich `application.documents.upload` objektbezogen). Übernahme über den bestehenden Endpunkt `POST /applications/manual` mit `inbound_mail_id` und `mail_documents` (zusätzlich `application.mail_intake`).
- **Teststack:** Dienst `test-imap` (`deploy/test-imap`, nur Python-Standardbibliothek, Zertifikat aus `deploy/test-ad/gen-certs.sh`, fiktive Testnachrichten in `seed/`). Simulation – kein Nachweis gegen Kopano.

