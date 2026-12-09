# VAMIREO.recruiting

Digitales Bewerbermanagement für die Lebenshilfe Harzkreis-Quedlinburg gGmbH: eine eigenständige, selbst gehostete Docker-Webanwendung. Sie bildet den Bewerbungsprozess von der Stellenausschreibung bis zur Einstellung, Ablehnung oder sonstigen Beendigung digital ab.

> **Version 0.1.0 – Phase 1 (technische Basis, Anmeldung, Rollen).**
> Umgesetzt sind lokale und LDAP/AD-Anmeldung, Zwei-Faktor-Anmeldung, interne Rollen und Rechte, Organisationsstruktur, Administration und Audit-Protokoll. Bewerberportal und Bewerbungsworkflow folgen ab Phase 2.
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
| [Administration](docs/ADMINISTRATION.md) | Benutzer, Rollen, Organisation, LDAP/AD, Einstellungen, Audit |
| [Testplan](docs/TESTPLAN.md) / [Testreport](docs/TESTREPORT.md) | Teststrategie, Zuordnung der Abnahmetests, Ergebnisse |
| [Changelog](CHANGELOG.md) | Änderungen je Version |

Benutzerhandbuch sowie Datenschutz-, Sicherheits-, Backup- und Update-Dokumentation entstehen mit den weiteren Phasen (siehe Entwicklungsplan).

## Technologie-Stack

React + TypeScript · FastAPI (Python) · PostgreSQL · Celery + Redis · Nginx · Docker Compose · LDAP/Active Directory · Playwright. ClamAV und SMTP folgen mit Phase 2.

## Schnellstart (Test-/Entwicklungsumgebung)

```bash
cp .env.example .env && scripts/generate-secrets.sh && docker compose up -d --build
```

```bash
docker compose exec backend recruiting-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Danach unter `http://127.0.0.1:8480/app/` anmelden. Für den Betrieb hinter einem Reverse-Proxy mit HTTPS siehe [Installation](docs/INSTALLATION.md).

## Versionierung

Die Versionsnummer steht in `VERSION`. Vor 1.0.0 gilt: `0.<Phase>.<Korrektur>`.

## Branding

Das bereitgestellte Original-Logo liegt unverändert unter `assets/branding/`. Es darf nicht verändert oder neu generiert werden.
