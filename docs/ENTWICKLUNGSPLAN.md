# Entwicklungsplan – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Dokumentstatus | fortgeschrieben mit jeder Phase |
| Stand | 10.12.2026 |
| Aktueller Projektstatus | **Phase 5 – Weitere Funktionen: umgesetzt als Version 0.5.0** (Bewerberpool mit Einwilligung per Link, Auswertungen mit Kleingruppenschutz, Beteiligung und Freigaben, Löschkonzept mit täglicher Löschroutine, Löschsperren und Löschjournal, Betroffenenrechte, Audit-Filter und -Export). Phase 1 als 0.1.0, Phase 2 als 0.2.0, Phase 3 als 0.3.0 mit Korrekturversion 0.3.1, Phase 4 als 0.4.0, Korrekturversionen 0.5.1 (Karriereportal im Stil der Website der Gesellschaft, OE-51) 0.5.2 (E-Mail-Eingang aus dem Bewerbungspostfach per IMAP, OE-52) 0.5.3 und 0.5.4 (Korrekturen am E-Mail-Eingang aus der Einrichtung beim Auftraggeber), 0.5.5 (Grundausstattung nach „Technische Anforderungen VAMIREO“: Administration nur lokal mit Zwei-Faktor, Windows-Anmeldung per Kerberos, App-Installation, Handbuchsuche und Druckansicht, Logos unter Organisation), 0.5.6 (Rubrik „Bundesfreiwilligendienst“ mit Hinweis auf die externe Stelle, Signaturen der Ansprechpartner), 0.5.7 (Karriereportal wie die Website: pflegbare Verweise, Seitennavigation, Suche im Band, lokale Schriften). Automatisierte Tests lokal bestanden (Backend, Oberfläche, Browser-Tests mit axe); E-Mail- und IMAP-Nachweise als Simulation; die LDAP-Anbindung hat der Auftraggeber in seiner Umgebung bestätigt (10.12.2026); weitere reale Tests und Abnahme durch den Auftraggeber ausstehend (siehe `TESTREPORT.md`). Nächste Phase: 6 – Qualitätssicherung und Abnahme. Die Anwendung ist **nicht produktionsbereit**. |

## 1. Vorgehen

- Die Entwicklung folgt den sechs Phasen aus Pflichtenheft §31. Jede Phase endet mit:
  1. Ausführung der zugeordneten automatisierten Tests und Abnahmetests,
  2. Aktualisierung von `TESTREPORT.md` (Ist-Ergebnis, Datum, Version, Status) und `ANFORDERUNGSMATRIX.md`,
  3. Behebung gefundener Fehler oder ausdrücklicher Vermerk als offene Abweichung,
  4. Eintrag in `CHANGELOG.md` und Versions-Tag (`0.<phase>.0`).
- Sicherheit, Datenschutz, Protokollierung und sichere Dateiverarbeitung werden in jeder Phase mitentwickelt (§31 letzter Absatz). Querschnittsaufgaben stehen deshalb in den Phasen, in denen sie zuerst gebraucht werden.
- Jede Aufgabe gilt erst als erledigt, wenn Backend, Frontend (sofern Oberfläche betroffen) und Tests vorhanden sind. Funktionslose Schaltflächen oder Platzhalter werden nicht als fertig ausgewiesen. Noch nicht verfügbare Funktionen sind in der Oberfläche nicht sichtbar.
- Für Entwicklung und Tests werden ausschließlich fiktive Daten verwendet (Generator `recruiting-cli seed-demo`).
- Tests mit simuliertem AD (Samba-Testcontainer) und simuliertem SMTP (Mailpit) werden im Testreport als **Simulation** gekennzeichnet. Reale Tests erfolgen in der Testumgebung des Auftraggebers (OE-24).

## 2. Phasenübersicht

```mermaid
flowchart LR
  P0[Phase 0<br/>Planung] --> P1[Phase 1<br/>Technische Basis<br/>Auth & Rechte]
  P1 --> P2[Phase 2<br/>Bewerbungseingang]
  P2 --> P3[Phase 3<br/>Bewerbungsworkflow]
  P3 --> P4[Phase 4<br/>Kommunikation]
  P4 --> P5[Phase 5<br/>Pool, Statistik,<br/>Beteiligung, Löschung]
  P5 --> P6[Phase 6<br/>Qualitätssicherung<br/>& Abnahme]
```

## 3. Phase 0 – Planung (abgeschlossen, Durchsicht durch den Auftraggeber ausstehend)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P0-01 | Architekturplan und Projektstruktur | `docs/ARCHITEKTUR.md` | Entwurf |
| P0-02 | Datenbankmodell und Datenflüsse | `docs/DATENMODELL.md` | Entwurf |
| P0-03 | Rollen- und Berechtigungskonzept | `docs/ROLLEN_RECHTE.md` | Entwurf |
| P0-04 | Workflow- und Statusübergangsmatrix | `docs/WORKFLOW_STATUSMATRIX.md` | Entwurf |
| P0-05 | Anforderungs- und Testzuordnung | `docs/ANFORDERUNGSMATRIX.md` | Entwurf |
| P0-06 | Entwicklungsplan und offene Entscheidungen | dieses Dokument, `docs/OFFENE_ENTSCHEIDUNGEN.md` | Entwurf |
| P0-07 | Repository-Basisdokumente | `README.md`, `CLAUDE.md`, `CHANGELOG.md` | Entwurf |

**Abschluss:** Durchsicht durch den Auftraggeber. Die offenen Entscheidungen blockieren den Start von Phase 1 nicht, weil zunächst mit Vorschlagswerten und Testkonfiguration gearbeitet wird (Pflichtenheft §34).

## 4. Phase 1 – Technische Basis, Authentifizierung, Rollen (Version 0.1.0)

| ID | Aufgabe | Anforderungen | Status |
|---|---|---|---|
| P1-01 | Repository-Grundgerüst: Backend-/Frontend-Projekte, Linting (ruff, mypy, eslint, prettier), Pre-Commit, CI (Lint, Tests, Build, `pip-audit`, `npm audit`, Trivy) | ARCH-01, SI-01 | umgesetzt; CI auf GitHub grün; Pre-Commit nicht eingerichtet |
| P1-02 | Docker Compose (prod/dev/test), projektspezifische Netzwerke und Volumes, Healthchecks, Neustartregeln, Ressourcenlimits, konfigurierbare Ports, `.env.example`, Docker-Secrets | DEP-01, ARCH-01 | umgesetzt (ClamAV seit 0.2.0) |
| P1-03 | FastAPI-Grundgerüst: Konfiguration, einheitliche Fehler, strukturiertes Logging ohne PII, Health-Endpunkte, geschützte OpenAPI, Trennung Public/Internal-Router | SI-01, §4 | umgesetzt |
| P1-04 | PostgreSQL + Alembic, Basismodelle, Zeitzonen-Utilities, optimistische Sperre | WF-06, NF | umgesetzt |
| P1-05 | Verschlüsselung von Geheimnissen (Master-Key, AES-GCM), Einstellungsspeicher mit Versionierung und Hot-Reload | AUTH-01, AD-01 | umgesetzt |
| P1-06 | Audit-Log mit Hash-Kette, Insert-only-Datenbankrechte, Audit-Service | SI-02 | umgesetzt |
| P1-07 | Lokale Konten: Argon2id, Passwortrichtlinie, zeitweise Sperre, Bootstrap-Admin per CLI, Schutz des letzten Admins | AUTH-01 §5.5, SI-01 | umgesetzt |
| P1-08 | Sitzungen: serverseitig, Cookie-Flags, Inaktivitäts- und absoluter Ablauf, CSRF, Abmeldung, Rechte pro Anfrage | SI-01, AUTH-01 | umgesetzt |
| P1-09 | MFA (TOTP + Wiederherstellungscodes), Richtlinie je Rolle | SI-01 | umgesetzt |
| P1-10 | LDAP-Konfiguration: Admin-API und -Oberfläche, TLS-Pflicht, CA-Verwaltung, Tests (Verbindung, Benutzer, Gruppe), Wirksamkeit ohne Neustart | AUTH-01 §5.1 | umgesetzt |
| P1-11 | LDAP-Anmeldung: Suche, Kontostatus, Bind, Gruppenprüfung, Provisionierung ohne Rechte, Attributsync ohne Überschreiben interner Daten | AUTH-01 §5.2–5.3 | umgesetzt |
| P1-12 | LDAP-Revalidierung: Job + synchrone Prüfung, Widerruf/Suspendierung | AUTH-01 §5.3 | umgesetzt |
| P1-13 | Berechtigungskatalog, Standardrollen, individuelle Rollen, Rollenzuweisung mit Scope, Stellvertretungen, Policy-Engine | AUTH-02 | umgesetzt (Geltungsbereich „Beteiligung“ seit 0.5.0) |
| P1-14 | Benutzerverwaltung: Freischaltung, interne Deaktivierung, Rollen- und Org-Zuordnung, Schutzregeln (keine Selbstvergabe) | AUTH-02 | umgesetzt |
| P1-15 | Organisationsstruktur: Baum, Mitglieder, Funktionen, Eskalationsziel, Hinweis auf fehlende Zuständige | ORG-01 | umgesetzt |
| P1-16 | Minimales Bewerbungsmodell (Tabelle, geschützter Lese-Endpunkt, fiktive Seed-Daten) als Prüfobjekt für AT-42/AT-60. Wird in Phase 2 ausgebaut | AUTH-02 | umgesetzt |
| P1-17 | Frontend-Grundgerüst: Design-Tokens, helles/dunkles Thema, Layout, Navigation, Anmeldeseite mit getrennten Kontotypen, Logo-Einbindung, Administration (Benutzer, Rollen, LDAP, Organisation, Einstellungen) | UI-01, AD-01 | umgesetzt |
| P1-18 | Testinfrastruktur: pytest mit echten Diensten, Samba-AD-Testcontainer (fiktive Benutzer, Test-CA, ungültiges Zertifikat), Playwright-Basis, Testdatengenerator | §30 | umgesetzt (E2E noch nicht in CI) |
| P1-19 | Dokumentation: `INSTALLATION.md` (Basis), `ADMINISTRATION.md` (Benutzer, Rollen, LDAP), `TESTPLAN.md`, `TESTREPORT.md` (Phase 1) | §32 | umgesetzt |

**Abnahme Phase 1 (verbindlich, §5.6):** AT-18, AT-19, AT-38, AT-42, AT-46 bis AT-61. Zusätzlich vorab: AT-33, AT-35 (Eigenständigkeit der Installation).

**Stand 0.1.0:** Alle Abnahmetests der Phase 1 sind automatisiert und bestanden. Die LDAP-Fälle wurden als Simulation gegen den Samba-Testcontainer geprüft. Teilweise nachgewiesen sind AT-56 (abgelaufenes Zertifikat fehlt), AT-55 und AT-33. AT-35 ist offen. Die realen Tests (OE-24) und die Abnahme durch den Auftraggeber stehen aus. Einzelheiten: `TESTREPORT.md`.

## 5. Phase 2 – Bewerbungseingang (Version 0.2.0)

| ID | Aufgabe | Anforderungen | Status |
|---|---|---|---|
| P2-01 | Stellenmanagement: CRUD, Duplizieren, Vorschau, Status, zeitgesteuerte Veröffentlichung, Deaktivierung bei Fristablauf, Archiv | ST-01 | umgesetzt; Vorschau im Portal-Layout fehlt (Detailansicht im Arbeitsbereich zeigt alle Inhalte) |
| P2-02 | Öffentliches Portal: Stellenliste, Stellendetail mit eindeutiger URL, QR-Code, Einbettungs-/Linkhilfe, Initiativbewerbung, responsiv, WCAG 2.2 AA | ST-01, UI-01, NF-10 | umgesetzt; Einbettung per iframe gesperrt (OE-14), Linkhilfe über öffentlichen Link und QR-Code; Screenreader-Test offen |
| P2-03 | Formularkonfiguration: Zusatzfelder, Pflichtfelder, Lebenslauf-Pflicht je Stelle | BW-01 | umgesetzt |
| P2-04 | Versionierte Datenschutzhinweise (Portal, manuelle Erfassung) | DS-02, BW-03 | umgesetzt; Text des Auftraggebers fehlt (OE-09) |
| P2-05 | Upload-Pipeline: Staging, Größen-/Typ-/Inhaltsprüfung, ClamAV-Scan, Quarantäne, Bereinigung verwaister Dateien | BW-02 | umgesetzt |
| P2-06 | Bewerbung absenden: client- und serverseitige Validierung, Idempotenz, Spam-Schutz, Rate-Limits, Nummernkreis, Bestätigungsseite | BW-01, BW-03, WF-01 | umgesetzt |
| P2-07 | Transaktionale Outbox, Mail-Dispatcher mit begrenzten Wiederholungen, SMTP-Konfiguration mit Testversand, Vorlagen-Engine (Eingangsbestätigung inkl. Initiativvariante, interne Benachrichtigung) | WF-01, EM-01 | umgesetzt |
| P2-08 | Eingangsworkflow: Status, Aufgabe, HR-Benachrichtigung, Audit | WF-01 | umgesetzt (Übergang T01 in `app/workflow`) |
| P2-09 | Manuelle Erfassung mit Herkunft, Eingangsdatum, Uploads, wählbarer Eingangsbestätigung | BW-04 | umgesetzt |
| P2-10 | Geschützter Dokumentenabruf mit Audit | BW-02, SI-01 | umgesetzt |
| P2-11 | Dokumentation: Benutzerhandbuch (Portal, Eingang), Administration (SMTP, Formular, Uploads) | §32 | umgesetzt (`BENUTZERHANDBUCH.md`, `ADMINISTRATION.md`) |
| P2-12 | Restpunkte aus Phase 1: abgelaufenes Zertifikat im Test-AD (AT-56), LDAP-Anmeldung im Browser (AT-18), E2E-Job mit Compose-Stack in der CI, Parallelbetriebs-Skript (AT-35) | AUTH-01, ARCH-01 | umgesetzt; abgelaufenes Zertifikat mit lokalem TLS-Server statt Test-AD geprüft |

**Abnahme Phase 2:** AT-01 bis AT-08, AT-20, AT-28, AT-41, AT-43, AT-44.

## 6. Phase 3 – Bewerbungsworkflow (Version 0.3.0)

| ID | Aufgabe | Anforderungen | Status |
|---|---|---|---|
| P3-01 | Statusmaschine nach Matrix, Übergangsendpunkt, Statushistorie, optimistische Sperre | WF-06 | umgesetzt (T01–T16, T23–T27 in 0.3.0; T17–T22 in 0.4.0) |
| P3-02 | Bewerberakte: Stammdaten, Dokumente, Zeitleiste, Notizen, Bewertungen, Korrekturen, Dublettenhinweis | AK-01, WF-02 | umgesetzt; Sichtbarkeit von Notizen und Bewertungskriterien als Vorschlag (OE-34, OE-35) |
| P3-03 | HR-Prüfung: Unterlagen anfordern, Stelle/Fachbereich zuordnen, Verantwortliche und Fristen, Zurückstellen | WF-02 | umgesetzt; Übergang T04 nach Nachreichen wird bewusst manuell ausgelöst |
| P3-04 | Zuweisungen an Fachbereiche/Personen, interne Benachrichtigung mit Link, Änderung und Entzug; Profilbilder der zuständigen Personen anzeigen (OE-32) | WF-03 | umgesetzt |
| P3-05 | Fachbereichsentscheidungen (Einladung, Ablehnung, Vertagung), Aggregationsregel, Direktversand-Recht | WF-04 | umgesetzt; Widerspruch erzeugt Klärungsaufgabe, nie automatische Ablehnung (OE-16) |
| P3-06 | Freigabe durch HR mit versandgekoppelten Übergängen | WF-04, WF-06 | umgesetzt (Status erst nach SMTP-Übergabe, Abbruch möglich) |
| P3-07 | Wiedervorlagen mit stündlichem, idempotentem Job | WF-05 | umgesetzt |
| P3-08 | Aufgaben, Bearbeitungsfristen, Eskalationen nach Arbeitstagen, Feiertagsverwaltung | DB-02 | umgesetzt (dreistufig, Feiertage Sachsen-Anhalt 2025–2035 vorbelegt) |
| P3-09 | Dashboard: rollenbezogene Kennzahlen, Tabelle, Kanban (tastaturbedienbar), Aufgaben, Kalender, Suche, gespeicherte Filter | DB-01 | umgesetzt; Kalender als Monatsliste |
| P3-10 | Dokumentation: Benutzerhandbuch (Akte, Workflow, Dashboard) | §32 | umgesetzt |

**Abnahme Phase 3:** AT-09 bis AT-15, AT-26, AT-27, AT-40, AT-45; AT-16/AT-17 im Kern (Versand über Outbox). Das Löschdatum aus AT-17 folgt mit den Aufbewahrungsfristen in Phase 5.

### 6.1 Korrekturversion 0.3.1 – Ergänzungen des Auftraggebers (10.12.2026)

| ID | Aufgabe | Bezug | Status |
|---|---|---|---|
| P3-11 | Software-Info in sys: Version, Projektstatus, Changelog je Version; für alle angemeldeten Personen | EX-01, AD-01 (System- und Versionsinformationen) | umgesetzt |
| P3-12 | Editor für formatierten Text mit serverseitiger Positivliste: Stellentexte, persönliche Nachricht (manuelle Erfassung), Datenschutzhinweise, Impressum | EX-02, ST-01.2 | umgesetzt |
| P3-13 | Fortlaufendes Handbuch in sys (Benutzer- und Administrationshandbuch aus `docs/`), Pflege bei jeder Änderung | EX-03, LF-03 | umgesetzt |
| P3-14 | Impressum und Datenschutzhinweise im Karriereportal, frei pflegbar und versioniert | EX-04, DS-02 | umgesetzt (Texte des Auftraggebers fehlen, OE-09) |
| P3-15 | Firmenkopf im Karriereportal aus der Organisation (Anschrift, Kontakt) | EX-05, ORG-01 | umgesetzt |
| P3-16 | Update-Mitteilungen per E-Mail an alle Mitarbeitenden (einmal je Version, aus dem Changelog) | EX-06, EM-01 | umgesetzt |

## 7. Phase 4 – Kommunikation

| ID | Aufgabe | Anforderungen | Status |
|---|---|---|---|
| P4-01 | Vollständige Vorlagenverwaltung (alle Vorlagen aus §17.2), Platzhalter-Allowlist, Erkennung nicht auflösbarer Pflichtplatzhalter, Vorschau und Bearbeitung vor Versand | EM-01 | umgesetzt (Vorlagen Terminverschiebung, Terminabsage, Zusage, interne Zuweisung, interner Termin; Vorschau mit fiktiven Beispieldaten) |
| P4-02 | Vorstellungsgespräche: Termine, Teilnehmer, Videolink, Notizen, Ergebnis, Verschiebung/Absage, ICS | VG-01 | umgesetzt (ICS mit stabiler UID und SEQUENCE; interne Teilnehmende mit eigener ICS ohne Bewerbernamen) |
| P4-03 | Kommunikationshistorie mit Versandstatus, manueller Neuversand | EM-01 | umgesetzt (Text, Auslöser, erneutes Senden als Kopie, Einzelnachricht Zwischenbescheid) |
| P4-04 | Zusage, Einstellung, Abschlussentscheidung | WF-06 | umgesetzt (T17–T22; Freigaberegeln BET-01 für T21 seit 0.5.0) |
| P4-05 | Dokumentation | §32 | umgesetzt (Benutzer- und Administrationshandbuch, Statusmatrix) |
| P4-06 | **Wunsch des Auftraggebers (10.12.2026):** E-Mail an Mitarbeitende, sobald ihnen eine Bewerbung zugewiesen wird. Stand 0.3.1: Bei der Weiterleitung an Fachbereiche geht bereits eine E-Mail an die zugewiesenen Personen (Vorlage „Interne Weiterleitung“, nur bei gesetzter Basisadresse); es fehlen die Übernahme der Zuständigkeit in der Personalabteilung durch eine andere Person und ein Hinweis in sys, wenn die Basisadresse fehlt und deshalb keine Mail versendet wird | WF-03, EM-01 | umgesetzt (Hinweis und E-Mail „Interne Zuweisung“ bei neuer Zuständigkeit; Warnung unter sys → Einstellungen) |

**Abnahme Phase 4:** AT-16, AT-17 (vollständig), AT-39, AT-43 (Regression). Stand 0.4.0: AT-16 und AT-39 automatisiert bestanden (Simulation); AT-17 bis auf das Löschdatum (Phase 5); AT-43 Regression bestanden (Simulation).

## 8. Phase 5 – Weitere Funktionen

| ID | Aufgabe | Anforderungen | Status |
|---|---|---|---|
| P5-01 | Bewerberpool: Einwilligung per Token-Link, Textversion, Gültigkeit, Suche, Stellenzuordnung, Widerruf, Ablauf | BP-01 | umgesetzt (Link 30 Tage, Einwilligung 12 Monate, Einwilligungstext als Entwurf: OE-46) |
| P5-02 | Statistiken: Kennzahlen, Filter, Diagramme, CSV/Excel-Export, anonymisierte Fakten, Kleingruppenschutz | ST-02 | umgesetzt (k = 5, OE-26) |
| P5-03 | Beteiligungs- und Freigabeprozesse (Regeln, Anfragen, eingeschränkter Zugriff) | BET-01 | umgesetzt (generische Regeln; welche Gremien wann: OE-10, OE-47) |
| P5-04 | Löschkonzept: Regeln, tägliche Löschroutine, Löschsperren, Löschjournal, Statistikanonymisierung | DS-01 | umgesetzt (Absage 6 Monate vom Auftraggeber bestätigt; übrige Fristen Vorschlag OE-08; Backup-Integration Phase 6) |
| P5-05 | Betroffenenrechte: Auskunft/Export, Berichtigung, Löschung, Einschränkung, Widerruf | DS-02 | umgesetzt (Umfang der Auskunft: OE-48) |
| P5-06 | Audit-Ansicht, Protokollaufbewahrung | SI-02 | umgesetzt (Zeitraumfilter, CSV-Export, `purge-audit-log`: OE-49) |
| P5-07 | Dokumentation: `DATENSCHUTZ.md` | §32 | umgesetzt (Entwurf zur Prüfung durch die Datenschutzbeauftragte) |
| P5-08 | E-Mail-Eingang aus dem Bewerbungspostfach (IMAP, Kopano) mit Übernahme per Klick (Wunsch vom 10.12.2026, Version 0.5.2) | BW-04, EX-08 | umgesetzt (Simulation mit IMAP-Testserver; Test gegen Kopano bei der Abnahme; OE-52) |
| P5-09 | Grundausstattung nach „Technische Anforderungen VAMIREO“ (VAMIREO.sys) und Windows-Anmeldung für die Terminalserver (Wünsche vom 11.12.2026, Version 0.5.5): Administration nur lokal mit Zwei-Faktor, Kerberos/SPNEGO, App-Installation, Handbuchsuche und Druck, Logos unter Organisation | EX-09 bis EX-13 | umgesetzt (Windows-Anmeldung als Simulation mit dem Samba-Test-AD; Test auf dem Terminalserver beim Auftraggeber ausstehend) |
| P5-10 | Bundesfreiwilligendienst und Signaturen (Wünsche vom 17.12.2026, Version 0.5.6): Rubrik „Bundesfreiwilligendienst“ in der Akte, Hinweis-Mail auf die externe Stelle, Signaturen der Ansprechpartner mit Vorbelegung des öffentlichen Kontakts; Antwort zur Zuweisungsmail (bereits seit 0.3.0/0.4.0 vorhanden, EX-07) | EX-14, EX-15 | umgesetzt |
| P5-11 | Karriereportal wie die bisherige Stellenseite der Website (Wunsch vom 21.12.2026, Version 0.5.7): Verweise im Band, Seitennavigation mit Bild und Kästen, Fußzeile mit Symbolen, Suche im Band, Einleitung über die volle Breite, Schriften lokal (OE-51) | EX-16 | umgesetzt |

**Abnahme Phase 5:** AT-21 bis AT-24, AT-29; dazu AT-17 vollständig (Löschdatum). Stand 0.5.0: AT-17, AT-21, AT-22, AT-23, AT-24 und AT-29 automatisiert bestanden (API-Tests, AT-21/AT-22 zusätzlich im Browser; E-Mails als Simulation). AT-31 ist für das Löschjournal automatisiert nachgewiesen; der vollständige Nachweis mit Backup und Restore folgt in Phase 6 (P6-04).

## 9. Phase 6 – Qualitätssicherung und Abnahme

| ID | Aufgabe | Anforderungen |
|---|---|---|
| P6-01 | Vervollständigung der E2E-Suite für alle automatisierbaren AT | §30 |
| P6-02 | Sicherheitsprüfung: OWASP ZAP Baseline, Abhängigkeits- und Image-Scan, Review der Policy-Abdeckung (jeder Endpunkt hat eine Prüfung – automatisierter Test) | SI-01 |
| P6-03 | Lasttest mit 50 parallelen Benutzern und 10.000 fiktiven Bewerbungen, Referenzumgebung dokumentiert | NF-01–03, AT-32 |
| P6-04 | Backup/Restore inklusive Wiederanwendung von Löschungen, RTO-Messung | NF-05–07, AT-25, AT-31 |
| P6-05 | Update-Test über mehrere Migrationsstände | AT-30 |
| P6-06 | Eigenständigkeitstests | AT-33–35, AT-55 |
| P6-07 | Corporate-Design-Abnahme mit Referenzen | AT-36, AT-37 |
| P6-08 | Vollständige Dokumentation gemäß §32 | §32 |
| P6-09 | Unterstützung der fachlichen und datenschutzrechtlichen Abnahme | §33 DoD |

**Abnahme Phase 6:** Alle 61 AT sowie die ergänzenden Tests aus der Anforderungsmatrix. Die Produktivfreigabe erfolgt ausschließlich durch den Auftraggeber.

## 10. Risiken

| Risiko | Auswirkung | Gegenmaßnahme |
|---|---|---|
| Kein Zugang zu einem Test-AD des Auftraggebers | AD-Tests nur simuliert | Samba-AD-Testcontainer; reale Tests als eigener Abnahmeschritt (OE-24) |
| Fehlende Designreferenzen (VAMIREO.erp/doku) | AT-37 nicht abnehmbar | Vorläufige Tokens, zentrale Theme-Datei, späte Anpassung ohne Codeumbau |
| Logo nur als Rastergrafik mit weißem Hintergrund | Darstellung im Dunkelmodus eingeschränkt | Original als Vektor/PNG mit Transparenz anfordern (OE-04); keine eigene Nachbearbeitung |
| ClamAV-Signaturen ohne Internetzugang veralten | Schadsoftwareprüfung schwächer | Internen Spiegel konfigurieren (OE-13); Alter der Signaturen im Systemstatus anzeigen |
| Unklare Aufbewahrungsfristen | Löschroutine nicht produktiv einstellbar | Konfigurierbare Regeln mit Vorschlagswerten; Freigabevermerk des DSB je Regel |
