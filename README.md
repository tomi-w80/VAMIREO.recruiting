# VAMIREO.recruiting

Digitales Bewerbermanagement für die Lebenshilfe Harzkreis-Quedlinburg gGmbH: eine eigenständige, selbst gehostete Docker-Webanwendung. Sie bildet den Bewerbungsprozess von der Stellenausschreibung bis zur Einstellung, Ablehnung oder sonstigen Beendigung digital ab.

> **Version 0.5.4 – Phase 5 (Weitere Funktionen), Korrektur 4.**
> Umgesetzt sind lokale und LDAP/AD-Anmeldung, Zwei-Faktor-Anmeldung, interne Rollen und Rechte, Organisationsstruktur, Administration und Audit-Protokoll (Phase 1) sowie Stellenverwaltung, öffentliches Bewerberportal, Uploads mit Virenprüfung, Eingangsbestätigung per E-Mail, manuelle Erfassung, Aufgaben und Benachrichtigungen (Phase 2) sowie die interne Bearbeitung: Bewerberakte, Prüfung, Weiterleitung an Fachbereiche, Entscheidungen, Freigabe mit versandgekoppeltem Status, Wiedervorlagen, Fristen und Eskalationen, Kennzahlen, Tafel und Kalender (Phase 3) – im Design der VAMIREO-Anwendungen. Version 0.3.1 ergänzt Software-Info und Handbuch in „sys“, einen Editor für formatierte Texte sowie Impressum, Datenschutzseite und Firmenkopf im Karriereportal. Phase 4 (0.4.0) brachte Vorstellungsgespräche mit Kalenderdatei, Zusage, Einstellung und den Kommunikationsverlauf; Phase 5 (0.5.0) Bewerberpool mit Einwilligung, Auswertungen, Beteiligung und Freigaben, das Löschkonzept mit täglicher Löschroutine und die Betroffenenrechte. Version 0.5.1 gestaltet das Karriereportal im Stil der Website der Gesellschaft (aufklappbare Stellenleisten, pflegbare Einleitung, eigenes Portal-Logo); Version 0.5.2 holt E-Mails aus dem Bewerbungspostfach per IMAP ab, damit die Personalabteilung sie per Klick als Bewerbung übernehmen kann. Als Nächstes folgt Phase 6 (Qualitätssicherung und Abnahme).
> Die Anwendung ist **nicht produktionsbereit** und darf erst nach erfolgreicher Abnahme und Freigabe durch den Auftraggeber produktiv eingesetzt werden.

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Pflichtenheft](docs/PFLICHTENHEFT_VAMIREO_recruiting.md) | Verbindlicher Entwicklungsauftrag (v1.3) |
| [Architektur](docs/ARCHITEKTUR.md) | Technischer Architekturplan, Container, Sicherheit, Projektstruktur |
| [Datenmodell](docs/DATENMODELL.md) | Tabellen und Datenflüsse |
| [Rollen und Rechte](docs/ROLLEN_RECHTE.md) | Berechtigungskonzept mit genau einer AD-Zugangsgruppe |
| [Workflow-/Statusmatrix](docs/WORKFLOW_STATUSMATRIX.md) | Zulässige Statusübergänge, Akteure, Vorbedingungen, Folgeaktionen |
| [Anforderungsmatrix](docs/ANFORDERUNGSMATRIX.md) | Anforderungen → Aufgaben → Abnahmetests |
| [Entwicklungsplan](docs/ENTWICKLUNGSPLAN.md) | Phasen und Aufgaben |
| [Offene Entscheidungen](docs/OFFENE_ENTSCHEIDUNGEN.md) | Vor der Produktivfreigabe zu klärende Punkte |
| [Installation](docs/INSTALLATION.md) | Voraussetzungen, Secrets, Start, erster Administrator, Reverse-Proxy |
| [Administration](docs/ADMINISTRATION.md) | Benutzer, Rollen, Organisation, LDAP/AD, E-Mail, Vorlagen, Formular, Datenschutzhinweise, Einstellungen, Audit |
| [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md) | Bewerberportal, Stellen, Bewerbungseingang, Bearbeitung, Gespräche, Pool, Auswertungen, Löschung |
| [Datenschutz](docs/DATENSCHUTZ.md) | Datenkategorien, Zugriff, Aufbewahrung und Löschung, Betroffenenrechte (Entwurf) |
| [Testplan](docs/TESTPLAN.md) / [Testreport](docs/TESTREPORT.md) | Teststrategie, Zuordnung der Abnahmetests, Ergebnisse |
| [Changelog](CHANGELOG.md) | Änderungen je Version |

Sicherheits-, Backup- und Update-Dokumentation entstehen mit Phase 6 (siehe Entwicklungsplan).

## Technologie-Stack

React + TypeScript · FastAPI (Python) · PostgreSQL · Celery + Redis · Nginx · Docker Compose · LDAP/Active Directory · ClamAV · SMTP · Playwright.

## Schnellstart (Test-/Entwicklungsumgebung)

```bash
cp .env.example .env && scripts/generate-secrets.sh && docker compose up -d --build
```

```bash
docker compose exec backend recruiting-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Danach unter `http://127.0.0.1:8480/app/` anmelden; das Bewerberportal liegt unter `http://127.0.0.1:8480/karriere/`. ClamAV braucht beim ersten Start einige Minuten für die Signaturen. Für den Betrieb hinter einem Reverse-Proxy mit HTTPS siehe [Installation](docs/INSTALLATION.md).

## Versionierung

Die Versionsnummer steht in `VERSION`. Vor 1.0.0 gilt: `0.<Phase>.<Korrektur>`.

## Branding

Das bereitgestellte Original-Logo liegt unverändert unter `assets/branding/`. Es darf nicht verändert oder neu generiert werden.
