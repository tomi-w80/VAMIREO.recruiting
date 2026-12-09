# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.
Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [Semantic Versioning](https://semver.org/lang/de/). Vor 1.0.0 entspricht die Minor-Version der abgeschlossenen Entwicklungsphase (`0.<Phase>.<Korrektur>`).

## [Unveröffentlicht]

## [0.1.0] – 2026-12-09

Phase 1: technische Basis, Authentifizierung, Rollen. **Nicht produktionsbereit.** LDAP-Nachweise wurden als Simulation gegen einen Samba-Testcontainer erbracht; die realen Tests und die Abnahme durch den Auftraggeber stehen aus (siehe `docs/TESTREPORT.md`).

### Hinzugefügt

- **Planung:** Pflichtenheft v1.3, Original-Logo, Architekturplan, Datenmodell, Rollen- und Rechtekonzept, Workflow- und Statusmatrix, Anforderungsmatrix, Entwicklungsplan, offene Entscheidungen; `README.md`, `CLAUDE.md`.
- **Bereitstellung:**
  - Docker-Compose-Stack (`proxy`, `migrate`, `backend`, `worker`, `scheduler`, `db`, `redis`) mit projektspezifischen Netzwerken und Volumes, internem Netz ohne Internetzugang, Healthchecks, Ressourcenlimits, schreibgeschützten Containern und Docker-Secrets.
  - `scripts/generate-secrets.sh`, `.env.example`, Entwicklungs- und Test-Compose-Dateien.
- **Backend:**
  - FastAPI mit getrennten öffentlichen und internen Routern, einheitlichen deutschen Fehlermeldungen, strukturiertem Logging ohne personenbezogene Inhalte, Health-Endpunkten und geschützter OpenAPI-Beschreibung.
  - PostgreSQL 17 mit Alembic-Migrationen und eingeschränkter Anwendungsrolle.
  - Audit-Protokoll mit Hash-Kette; die Anwendung kann Einträge nur anlegen.
- **Lokale Konten:**
  - Argon2id und Passwortrichtlinie; zeitweise Sperre nach Fehlversuchen.
  - Pflicht zum Passwortwechsel bei Erstanmeldung; Schutz des letzten Administrators.
  - CLI `recruiting-cli create-admin`.
- **Sitzungen:**
  - Serverseitig gespeichert, mit `__Host-`-Cookie, Inaktivitäts- und absolutem Ablauf und CSRF-Schutz.
  - Rechte werden bei jeder Anfrage neu geprüft.
- **Zwei-Faktor-Anmeldung:** TOTP mit Schutz gegen Wiederverwendung eines Codes und einmalig verwendbaren Wiederherstellungscodes. Pflicht für Personen mit Systemrechten.
- **LDAP/Active Directory:**
  - Konfiguration in der Oberfläche, wirksam ohne Neustart. Nur LDAPS oder STARTTLS, mit nicht abschaltbarer Zertifikatsprüfung und eigener CA-Liste. Das Bind-Passwort wird verschlüsselt gespeichert.
  - Prüffunktionen für Verbindung, Benutzer und Gruppe.
  - Genau eine Zugangsgruppe; verschachtelte Gruppen optional.
  - Neue Profile entstehen ohne Rechte. Die Attributsynchronisation überschreibt keine internen Rollen.
  - Regelmäßige und synchrone Revalidierung laufender Sitzungen; Sperrung bei nicht erreichbarem AD.
- **Rollen und Rechte:**
  - Berechtigungskatalog mit sieben Standardrollen und individuellen Rollen.
  - Geltungsbereiche global, Organisationseinheit (mit Teilbaum) und zugewiesen; Stellvertretungen.
  - Objektbezogene Policy-Prüfung. Administratoren haben keine fachlichen Rechte, Selbstvergabe ist ausgeschlossen.
  - Begründungspflicht bei Rollen mit Zugriff auf Bewerberdaten.
- **Organisation:** Organisationsbaum mit Mitgliedern, Funktionen und Eskalationsziel; Hinweis auf Einheiten ohne Zuständige.
- **Bewerbungen:** Minimales Bewerbungsmodell als Prüfobjekt der Rechteprüfung. Jeder Abruf wird protokolliert.
- **Oberfläche:**
  - React 19, helles und dunkles Design.
  - Anmeldeseite mit getrennten Kontotypen, Zwei-Faktor-Einrichtung, eigenes Konto.
  - Administration: Benutzer, Rollen, Organisation, LDAP/AD, Einstellungen (inkl. eigenes Logo und Primärfarbe), Protokoll, System.
  - Original-Logo unverändert eingebunden; keine externen Ressourcen.
- **Hintergrundjobs (Celery):** LDAP-Revalidierung, Bereinigung abgelaufener Sitzungen und alter Anmeldeversuche.
- **Tests:**
  - 84 Backend-Tests (Unit, API, LDAP-Integration gegen Samba-Test-AD als Simulation), Policy-Abdeckungstest für alle Endpunkte.
  - 3 Frontend-Unit-Tests, 5 Playwright-E2E-Tests.
  - Generator für fiktive Demodaten (`recruiting-cli seed-demo`).
- **CI-Workflow:** Lint, Typprüfung, Tests, Build, `pip-audit`, `npm audit` und Trivy. Ein Lauf auf GitHub steht noch aus.
- **Dokumentation:** `INSTALLATION.md`, `ADMINISTRATION.md`, `TESTPLAN.md`, `TESTREPORT.md`.

### Sicherheit

- Gefunden und behoben: Ein TOTP-Code war innerhalb seines Zeitfensters mehrfach verwendbar.
- Gefunden und behoben: Der Revalidierungsjob für LDAP-Sitzungen brach wegen einer ungültigen Zeilensperre ab.
- Container-Images aktualisieren beim Build die Systempakete des Basis-Images (Trivy fand 9 hohe Schwachstellen in Debian-Paketen).
- Proxy auf nginx 1.30 (stabile Linie) umgestellt; nginx 1.28 enthielt bekannte kritische Schwachstellen.
