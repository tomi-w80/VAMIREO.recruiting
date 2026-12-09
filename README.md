# VAMIREO.recruiting

Digitales Bewerbermanagement für die Lebenshilfe Harzkreis-Quedlinburg gGmbH: eine eigenständige, selbst gehostete Docker-Webanwendung. Sie bildet den Bewerbungsprozess von der Stellenausschreibung bis zur Einstellung, Ablehnung oder sonstigen Beendigung digital ab.

> **Projektstatus: Phase 0 – Planung.**
> Es ist noch keine Funktion implementiert. Die Anwendung ist **nicht produktionsbereit** und darf erst nach erfolgreicher Abnahme und Freigabe durch den Auftraggeber produktiv eingesetzt werden.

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

Installations-, Administrations-, Benutzer-, Datenschutz-, Sicherheits-, Backup- und Update-Dokumentation entstehen mit der Implementierung (siehe Entwicklungsplan).

## Geplanter Technologie-Stack

React + TypeScript · FastAPI (Python) · PostgreSQL · Celery + Redis · ClamAV · Nginx · Docker Compose · LDAP/Active Directory · SMTP · Playwright

## Branding

Das bereitgestellte Original-Logo liegt unverändert unter `assets/branding/`. Es darf nicht verändert oder neu generiert werden.
