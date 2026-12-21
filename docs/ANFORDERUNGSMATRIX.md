# Anforderungsmatrix – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Dokumentstatus | fortgeschrieben mit jeder Phase |
| Stand | 10.12.2026 |
| Implementierungsstand | Version 0.5.7 (Phasen 1 bis 5, Korrekturen 0.5.1 bis 0.5.7). Ergebnisse und Simulationskennzeichnung: `TESTREPORT.md`. „getestet (bestanden, Simulation)“ = automatisiert gegen den Samba-Testcontainer; der reale Nachweis in der Umgebung des Auftraggebers steht aus. **Nicht produktionsbereit.** |

## Lesehilfe

- **ID:** Anforderungs-ID aus dem Pflichtenheft, für die Nachverfolgbarkeit in Teilanforderungen zerlegt (`AUTH-01.7` = 7. Teilanforderung von AUTH-01). IDs mit Präfix `TA` (Technische Architektur, §4) und `LF` (Lieferumfang, §32) sind ergänzt, weil das Pflichtenheft für diese Abschnitte keine IDs vergibt. `EX` = Ergänzung des Auftraggebers außerhalb des Pflichtenhefts (ab 0.3.1).
- **Aufgabe:** Entwicklungsaufgabe aus `ENTWICKLUNGSPLAN.md`.
- **Tests:** `AT-xx` = verbindlicher Abnahmetest (§30). `ZT-<ID>` = ergänzender Test zur jeweiligen Teilanforderung (z. B. `ZT-AUTH-01.15`). Er wird in `TESTPLAN.md` ausformuliert und ist bei Testebene A/I/U/E automatisiert.
- **Ebene:** U = Unit, I = Integration (echte Dienste), A = API, E = End-to-End (Playwright), L = Last, M = manuell / Review, R = reale Infrastruktur des Auftraggebers.
- **Status:** offen · in Arbeit · umgesetzt (ohne vollständigen automatisierten Nachweis) · getestet (bestanden) · getestet (bestanden, Simulation) · Abweichung.

## 1. Anforderungen → Aufgaben → Tests

### ARCH-01 – Eigenständigkeit (§2)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| ARCH-01.1 | Eigenständiges Git-Repository und eigene Compose-Umgebung | P1-01, P1-02 | AT-33 | I, M | umgesetzt (AT-33 teilweise) |
| ARCH-01.2 | Eigene Datenbank, Migrationen, persistente Volumes, projektspezifische Netzwerke | P1-02, P1-04 | AT-33, ZT-ARCH-01.2 | I | umgesetzt |
| ARCH-01.3 | Eigene Benutzerprofile, Rollenverwaltung, Administration, Konfiguration | P1-13, P1-14, P1-17 | AT-50, AT-38 | I | getestet (bestanden) |
| ARCH-01.4 | Eigene Backup-, Restore- und Updateprozesse | P6-04, P6-05 | AT-25, AT-30 | I, R | offen |
| ARCH-01.5 | Unabhängige Installation, Aktualisierung, Start, Stopp, Deinstallation | P1-02 | AT-33, AT-35, ZT-ARCH-01.5 | I, R | in Arbeit (Installation, Start, Stopp; Update/Deinstallation Phase 6) |
| ARCH-01.6 | Keine gemeinsame DB, kein gemeinsames Backend, keine zwingende Schnittstelle zu anderen VAMIREO-Anwendungen | P1-02 | AT-34, AT-55 | M, R | umgesetzt (Nachweis R ausstehend) |

### UI-01 – Corporate Design (§3)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| UI-01.1 | Produktname „VAMIREO.recruiting“ | P1-17 | ZT-UI-01.1 | E | umgesetzt |
| UI-01.2 | Orientierung an VAMIREO.erp/doku (Navigation, Typografie, Symbolik, Bedienelemente) | P1-17, P6-07 | AT-37 | M | umgesetzt (0.2.0 nach Screenshots von VAMIREO.erp: dunkle Kopfzeile mit Unternehmensname, Benachrichtigungen, Einstellungen und Profilbild; petrolfarbene Seitennavigation mit App-Umschalter und aufklappbaren Gruppen; Verwaltung im Bereich „sys“. Review AT-37 offen) |
| UI-01.3 | Primärfarbe `#0069b4`; weitere Farben gemäß Referenzen | P1-17 | AT-37, ZT-UI-01.3 | U, M | umgesetzt (Farben von Kopfzeile und Navigation aus den VAMIREO.erp-Screenshots übernommen; übrige Tokens vorläufig, OE-04) |
| UI-01.4 | Bereitgestelltes Original-Logo unverändert verwenden | P1-17 | AT-36 (inkl. Prüfsummenvergleich) | M, U | getestet (bestanden) (Prüfsumme); optische Prüfung offen |
| UI-01.5 | Konfigurierbares Logo und Farbschema; heller und dunkler Modus | P1-17 | ZT-UI-01.5 | E | getestet (bestanden) |
| UI-01.6 | Einheitliche Gestaltung von Anmeldeseite, Dashboard, Unterseiten, Portal | P1-17, P2-02 | AT-37 | M | umgesetzt (Portal und interne Oberfläche mit gemeinsamen Gestaltungsregeln; seit 0.5.1 Karriereportal im Stil der Website der Gesellschaft mit pflegbarer Überschrift, Einleitung, Leistenfarbe und eigenem Portal-Logo, OE-51; Review AT-37 offen) |
| UI-01.7 | Responsiv für Desktop, Tablet, Smartphone | P1-17, P2-02 | AT-28, ZT-UI-01.7 | E | in Arbeit (Portal auf Smartphone-Viewport per E2E getestet, AT-28; interne Oberfläche mit einklappbarer Navigation, bisher nur per Screenshot geprüft) |
| UI-01.8 | Deutsche Oberfläche, verständliche Fehlermeldungen | alle | AT-02, ZT-UI-01.8 | E | in Arbeit (Portal und Eingang: Fehlerübersicht mit Sprungmarken, E2E) |
| UI-01.9 | Tastaturbedienbarkeit, ausreichende Kontraste | P1-17, P2-02, P3-09 | AT-41, ZT-UI-01.9 (axe) | E | in Arbeit (Portal: Tastaturbedienung und sichtbarer Fokus per E2E, axe ohne Befund; interne Seiten teilweise axe-geprüft, ab 0.3.0 auch Akte, Dialoge für Weiterleitung, Entscheidung und Versand, Tafel, Kalender, Feiertage und Fristen; Screenreader-Test offen) |
| UI-01.10 | Fehlende Designreferenzen dokumentieren; kein Ersatzlogo erfinden | P0-06 | OE-04 (Review) | M | umgesetzt (OE-04) |

### TA – Technische Architektur (§4)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| TA-01 | Technologie-Stack wie vorgeschlagen, Abweichungen begründet | P1-01 | Review `ARCHITEKTUR.md` §2 | M | umgesetzt (Abweichungen: ARCHITEKTUR.md §16) |
| TA-02 | Betrieb hinter externem Reverse-Proxy | P1-02 | ZT-TA-02 | I | umgesetzt |
| TA-03 | Keine zwingenden Abhängigkeiten von externen Cloud-Diensten | alle | ZT-TA-03 (Betrieb ohne Internet, Netzwerkisolationstest) | I | umgesetzt |
| TA-04 | Öffentliche und interne Schnittstellen logisch und durch serverseitige Kontrollen getrennt | P1-03 | AT-10, ZT-TA-04 | A | getestet (bestanden) |
| TA-05 | REST/OpenAPI-Dokumentation | P1-03 | ZT-TA-05 | A | umgesetzt (geschützt, standardmäßig aus) |

### AUTH-01 – LDAP/AD und lokale Konten (§5.1–5.3, 5.5, 5.6)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| AUTH-01.1 | Server/DC, Port, LDAPS oder STARTTLS konfigurierbar | P1-10 | AT-46 | I, R | getestet (bestanden, Simulation) · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.2 | Base-DN, Bind-DN, Bind-Passwort, Benutzer-Suchfilter konfigurierbar | P1-10 | AT-46, AT-47 | I, R | getestet (bestanden, Simulation) · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.3 | Genau eine zugelassene AD-Gruppe (Name/DN konfigurierbar) | P1-10 | AT-47, AT-48 | I, R | getestet (bestanden, Simulation) · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.4 | Attributzuordnung: Benutzername, Verzeichnis-ID, Vorname, Nachname, E-Mail | P1-10, P1-11 | AT-49, AT-58 | I | getestet (bestanden, Simulation) |
| AUTH-01.5 | Verbindungstest, Test Benutzerauthentifizierung, Test Gruppenzugehörigkeit | P1-10 | AT-46, ZT-AUTH-01.5 | I, E | getestet (bestanden, Simulation) |
| AUTH-01.6 | Vertrauenswürdige CA-Zertifikate; Zertifikatsprüfung nicht deaktivierbar | P1-10 | AT-56 | I, R | getestet (bestanden, Simulation) – fremde CA, falscher Hostname, abgelaufenes Zertifikat · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.7 | LDAP-Konfigurationsänderung ohne Neubau/Neustart wirksam | P1-05, P1-10 | AT-54 | I | getestet (bestanden, Simulation) |
| AUTH-01.8 | Geheimnisse geschützt; nie im Klartext in UI, Logs, Quellcode | P1-05 | ZT-AUTH-01.8 | A, I | getestet (bestanden) |
| AUTH-01.9 | Gruppenmitgliedschaft ist Voraussetzung, verleiht aber keine fachlichen Rechte | P1-11 | AT-48, AT-49 | I | getestet (bestanden, Simulation) |
| AUTH-01.10 | Keine weiteren AD-Gruppen bzw. AD-basierte Rollenzuordnung | P1-11 | AT-50 | I | getestet (bestanden, Simulation) |
| AUTH-01.11 | Anmeldung mit Windows-Domänen-Zugangsdaten | P1-11 | AT-18, AT-47 | I, E, R | getestet (bestanden, Simulation) – API und Browser · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.12 | Automatische Profilanlage bei erster Anmeldung über stabile Verzeichnis-ID | P1-11 | AT-49 | I | getestet (bestanden, Simulation) |
| AUTH-01.13 | Übernahme und Aktualisierung von Vorname, Nachname, Benutzername, E-Mail | P1-11 | AT-58, ZT-AUTH-01.13 | I | getestet (bestanden, Simulation) |
| AUTH-01.14 | Neue LDAP-Benutzer ohne fachliche Rechte; Freischaltung durch Administrator | P1-11, P1-14 | AT-49 | I | getestet (bestanden, Simulation) |
| AUTH-01.15 | Keine Speicherung von AD-Passwörtern | P1-11 | ZT-AUTH-01.15 (DB- und Log-Durchsuchung nach Testpasswort) | I | umgesetzt (ZT-AUTH-01.15 ausstehend) |
| AUTH-01.16 | Abweisung: deaktiviertes AD-Konto, fehlende Gruppe, intern deaktiviert | P1-11 | AT-19, AT-48, AT-52, AT-61 | I, R | getestet (bestanden, Simulation) · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.17 | Revalidierung bestehender LDAP-Sitzungen (Standard 5 min, konfigurierbar); Ende spätestens nach Prüfintervall | P1-12 | AT-51, AT-52 | I, R | getestet (bestanden, Simulation) · AD-Anbindung beim Auftraggeber bestätigt (10.12.2026) |
| AUTH-01.18 | AD nicht verifizierbar → keine neue LDAP-Anmeldung; bestehende Sitzungen nach Intervall sperren bis Bestätigung | P1-12 | AT-53, ZT-AUTH-01.18 | I | getestet (bestanden, Simulation) |
| AUTH-01.19 | Intern entzogene Rechte wirken bei nächster serverseitiger Anfrage | P1-13 | AT-59 | A | getestet (bestanden) |
| AUTH-01.20 | LDAP-Sync überschreibt keine internen Rollen, Org-Einheiten, Rechte | P1-11 | AT-58 | I | getestet (bestanden, Simulation) |
| AUTH-01.21 | Lokale Konten ausdrücklich anlegbar | P1-07, P1-14 | AT-38 | I, E | getestet (bestanden) |
| AUTH-01.22 | Mindestens ein lokales Administratorkonto unabhängig vom Verzeichnisdienst | P1-07 | AT-53, ZT-AUTH-01.22 (letzter Admin nicht deaktivierbar) | I | getestet (bestanden) |
| AUTH-01.23 | Gleiche Rollen-/Rechteprüfung für lokale Benutzer | P1-13 | AT-38 | A | getestet (bestanden) |
| AUTH-01.24 | Kein automatischer Rückfall auf lokale Authentifizierung; eindeutige Trennung der Kontotypen | P1-08, P1-11 | ZT-AUTH-01.24 | A | getestet (bestanden) |
| AUTH-01.25 | Unabhängig von VAMIREO.erp/doku | P1-02 | AT-55 | R | teilweise getestet (Simulation); R ausstehend |
| AUTH-01.26 | Abnahme Phase 1 mit AT-18, 19, 38, 42, 46–61 | P1-18, P1-19 | siehe Spalte | – | in Arbeit (reale Tests ausstehend, OE-24) |

### AUTH-02 – Interne Rollen und Berechtigungen (§5.4)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| AUTH-02.1 | Sieben Standardrollen | P1-13 | AT-50, ZT-AUTH-02.1 | A | getestet (bestanden) |
| AUTH-02.2 | Individuelle Rollen mit konfigurierbaren Einzelrechten | P1-13 | ZT-AUTH-02.2 | A, E | getestet (bestanden) |
| AUTH-02.3 | Mehrere Rollen je Benutzer, mehrere Einrichtungen/Fachbereiche, Stellvertretungen | P1-13 | AT-57, ZT-AUTH-02.3 | A | getestet (bestanden) |
| AUTH-02.4 | Rollenvergabe, Änderung, Entzug protokolliert | P1-06, P1-14 | ZT-AUTH-02.4 | I | getestet (bestanden) |
| AUTH-02.5 | Interne Deaktivierung mit Vorrang vor AD-Gruppe | P1-14 | AT-61 | I | getestet (bestanden) |
| AUTH-02.6 | Serverseitige, objektbezogene Prüfung; kein Zugriff durch URL-/API-Manipulation | P1-13 | AT-10, AT-27, AT-44, AT-60, ZT-AUTH-02.6 (jeder Endpunkt hat Policy) | A | getestet (bestanden) (Basis; fachliche Endpunkte folgen) |
| AUTH-02.7 | Technischer Administrator ohne fachliche Rolle sieht keine Bewerberdaten | P1-13 | AT-42 | A | getestet (bestanden) |

### ORG-01 – Organisationsstruktur (§6)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| ORG-01.1 | Gesellschaften, Standorte, Einrichtungen, Fachbereiche, Abteilungen, Verantwortliche, Stellvertreter verwaltbar | P1-15 | ZT-ORG-01.1 | A, E | umgesetzt |
| ORG-01.2 | Mitarbeitende mehreren Einheiten zuordenbar | P1-15 | ZT-ORG-01.2 | A | umgesetzt |
| ORG-01.3 | Je Fachbereich mindestens ein zuständiger Mitarbeiter festlegbar | P1-15 | ZT-ORG-01.3 | A | getestet (bestanden) |
| ORG-01.4 | Zuständigkeiten bestimmen den fachlichen Zugriff zusätzlich zu den Rollen | P1-13 | AT-09, AT-57 | A | getestet (bestanden) (Basis) |

### ST-01 – Stellenmanagement (§7)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| ST-01.1 | Erstellen, bearbeiten, veröffentlichen, deaktivieren, archivieren | P2-01 | ZT-ST-01.1 | A, E | getestet (bestanden) |
| ST-01.2 | Alle Stammdatenfelder | P2-01 | ZT-ST-01.2 | A | getestet (bestanden) |
| ST-01.3 | Öffentliches Portal, eindeutige URL je Stelle | P2-02 | ZT-ST-01.3 | E | getestet (bestanden) |
| ST-01.4 | Vorschau, Duplizieren, zeitgesteuerte Veröffentlichung, Auto-Deaktivierung bei Fristablauf | P2-01 | ZT-ST-01.4, AT-20 | A, I | in Arbeit (Duplizieren, zeitgesteuerte Veröffentlichung, Deaktivierung bei Fristablauf getestet; Vorschau nur als interne Detailansicht, keine Portalvorschau vor Veröffentlichung) |
| ST-01.5 | QR-Code je Stelle, Einbindung/Verlinkung auf Website | P2-02 | ZT-ST-01.5 | A, E | in Arbeit (QR-Code und öffentlicher Link getestet; Einbettung in die Website offen, OE-14) |
| ST-01.6 | Initiativbewerbungen ohne Stellenzuordnung | P2-06 | ZT-ST-01.6 | E | getestet (bestanden) |
| ST-01.7 | Abgelaufene/deaktivierte Stellen nehmen serverseitig keine Bewerbungen an | P2-06 | AT-20 | A | getestet (bestanden) |

### BW-01 bis BW-04 – Bewerbungsformular und Eingang (§8, §10)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| BW-01.1 | Nutzung ohne Konto und Registrierung | P2-06 | AT-01 | E | getestet (bestanden) |
| BW-01.2 | Formularfelder und Pflichtfelder laut Tabelle §8.1 | P2-06 | AT-01, AT-02 | A, E | getestet (bestanden) |
| BW-01.3 | Lebenslauf-Pflicht je Stelle konfigurierbar | P2-03 | ZT-BW-01.3 | A | getestet (bestanden) |
| BW-01.4 | Zusätzliche Formular- und Pflichtfelder konfigurierbar | P2-03 | ZT-BW-01.4 | A, E | getestet (bestanden) |
| BW-01.5 | Geburtsdatum, Geschlecht, Familienstand, Foto standardmäßig keine Pflichtfelder | P2-03 | ZT-BW-01.5 | A | umgesetzt (keine dieser Angaben im Standardformular) |
| BW-01.6 | Client- und serverseitige Validierung | P2-06 | AT-02 | A, E | getestet (bestanden) |
| BW-02.1 | Mehrere Dokumente; PDF, DOCX, JPG, PNG | P2-05 | AT-01, AT-03 | A | getestet (bestanden) |
| BW-02.2 | Grenzwerte 20 MB/Datei, 50 MB/Bewerbung, konfigurierbar | P2-05 | AT-03, ZT-BW-02.2 | A | getestet (bestanden) |
| BW-02.3 | Serverseitige Prüfung von Größe, Typ und tatsächlichem Inhalt | P2-05 | AT-03 | A, U | getestet (bestanden) |
| BW-02.4 | Schadsoftwareprüfung, Quarantäne; ungeprüfte Dateien nicht abrufbar | P2-05 | AT-04 | I | getestet (bestanden) – ClamAV 1.4 real, EICAR |
| BW-02.5 | Geschützte Speicherung außerhalb öffentlicher Verzeichnisse; Zugriff nur nach Prüfung | P2-05, P2-10 | AT-44 | A | getestet (bestanden) |
| BW-02.6 | Unvollständige Uploads und verwaiste Dateien zeitnah bereinigen | P2-05 | ZT-BW-02.6 | I | getestet (bestanden) |
| BW-03.1 | Datenschutzhinweise vor dem Absenden | P2-04 | ZT-BW-03.1 | E | getestet (bestanden) – Text der Hinweise ist ein Entwurf (OE-09) |
| BW-03.2 | Bestätigungsseite mit eindeutiger Bewerbungsnummer | P2-06 | AT-01 | E | getestet (bestanden) |
| BW-03.3 | Idempotenz bei Mehrfachklick/Wiederholung | P2-06 | AT-05 | A, E | getestet (bestanden) |
| BW-03.4 | Unterschiedliche legitime Bewerbungen derselben Person möglich | P2-06 | ZT-BW-03.4 | A | umgesetzt |
| BW-04.1 | Manuelle Erfassung aus E-Mail, Post, persönlich, Vermittlung, Jobportal | P2-09 | AT-08 | E | getestet (bestanden) |
| BW-04.2 | Upload, Herkunft und Eingangsdatum speichern | P2-09 | AT-08 | A | getestet (bestanden) |
| BW-04.3 | Datenschutzhinweise auch bei manueller Erfassung bereitstellbar | P2-04, P2-09 | ZT-BW-04.3 | A | getestet (bestanden) |
| BW-04.4 | Eingangsbestätigung bei manueller Erfassung wählbar | P2-09 | ZT-BW-04.4 | A | getestet (bestanden) |

### WF-01 – Automatisierter Eingang (§9)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| WF-01.1 | Daten und Dokumente dauerhaft speichern | P2-06 | AT-01 | A | getestet (bestanden) |
| WF-01.2 | Bewerbungsnummer `BW-JJJJ-NNNNNN` (Eingangsjahr) | P2-06 | AT-01, ZT-WF-01.2 (Jahreswechsel, Parallelität) | U, I | getestet (bestanden) – Format und Vergabe; Jahreswechsel und Parallelität ohne eigenen Test |
| WF-01.3 | Eingangszeitpunkt, Status „Neu eingegangen“ | P2-08 | AT-06 | A | getestet (bestanden) |
| WF-01.4 | Versandauftrag Eingangsbestätigung | P2-07 | AT-06 | I | getestet (bestanden, Simulation: lokaler SMTP-Testserver bzw. Mailpit) |
| WF-01.5 | Benachrichtigung zuständige Personalabteilung | P2-08 | AT-06 | I | getestet (bestanden, Simulation: Mailpit) |
| WF-01.6 | Bearbeitungsaufgabe im Dashboard | P2-08 | AT-06 | A | getestet (bestanden) |
| WF-01.7 | Vorgang protokollieren | P2-08 | ZT-WF-01.7 | A | getestet (bestanden) |
| WF-01.8 | Konsistente Speicherung (Outbox); SMTP-Ausfall verliert keine Bewerbung | P2-07 | AT-07 | I | getestet (bestanden, Simulation) |
| WF-01.9 | Automatische Wiederholung, Sichtbarkeit, keine Dauerschleifen | P2-07 | AT-07, ZT-WF-01.9 | I | getestet (bestanden, Simulation) |
| WF-01.10 | Editierbare Eingangsbestätigung inkl. Initiativvariante | P2-07, P4-01 | ZT-WF-01.10 | A | getestet (bestanden) – Vorlagen für Stellen- und Initiativbewerbung bearbeitbar |

### WF-02 bis WF-06 – Bearbeitung und Workflow (§11–15)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| WF-02.1 | Zentrale Übersicht aller zuständigen neuen Bewerbungen | P3-09 | ZT-WF-02.1 | A, E | getestet (bestanden) – Liste, Tafel und Kennzahlen (API und Browser-Test) |
| WF-02.2 | Daten und Dokumente einsehen, ergänzen, korrigieren | P3-02 | ZT-WF-02.2 | A, E | getestet (bestanden) – Korrektur mit Pflichtbegründung und Protokoll; Nachreichen von Unterlagen umgesetzt (Prüfung wie Online-Upload), ohne eigenen Test |
| WF-02.3 | Fehlende Unterlagen anfordern | P3-03 | ZT-WF-02.3 | A | getestet (bestanden, Simulation) – Anforderung per E-Mail mit Rückmeldefrist und Aufgabe (SMTP-Testserver) |
| WF-02.4 | Stelle und Fachbereich zuordnen/ändern | P3-03 | ZT-WF-02.4 | A | umgesetzt – Stelle per Korrektur änderbar, Fachbereich per Weiterleitung; Stellenwechsel ohne eigenen Test |
| WF-02.5 | Zuständige und Bearbeitungsfristen festlegen | P3-03 | ZT-WF-02.5 | A | getestet (bestanden) – Zuständigkeit beim Prüfungsbeginn, Änderung und neue Frist per Korrektur |
| WF-02.6 | Interne Bemerkungen | P3-02 | ZT-WF-02.6 | A | getestet (bestanden) – Notizen mit Sichtbarkeit (Vorschlag OE-35) |
| WF-02.7 | Weiterleiten, zurückstellen, ablehnen | P3-03, P3-06 | AT-09, AT-17, ZT-WF-02.7 | A | getestet (bestanden, Simulation) |
| WF-03.1 | Zuweisung an einen/mehrere Fachbereiche bzw. Personen | P3-04 | AT-09 | A, E | getestet (bestanden) (API und Browser-Test) |
| WF-03.2 | Automatische E-Mail mit authentifizierungspflichtigem Link, keine Anhänge | P3-04 | AT-09, ZT-WF-03.2 | I | umgesetzt – interne Benachrichtigung getestet; E-Mail mit Link nur bei gesetzter Basisadresse, ohne Anhänge; Inhalt der internen E-Mail ohne eigenen Test |
| WF-03.3 | Fachbereiche sehen nur ausdrücklich zugewiesene Bewerbungen | P1-13, P3-04 | AT-10 | A | getestet (bestanden) |
| WF-03.4 | Änderung/Entzug; Zugriff erlischt sofort | P3-04 | AT-40 | A | getestet (bestanden) |
| WF-04.1 | Drei Entscheidungen mit den jeweiligen Angaben | P3-05 | AT-11, AT-12, AT-13 | A, E | getestet (bestanden) (API und Browser-Test, drei gleichrangige Optionen ohne Vorauswahl) |
| WF-04.2 | Personalabteilung wird benachrichtigt | P3-05 | AT-11 | I | getestet (bestanden) |
| WF-04.3 | Ohne Berechtigung keine externe Nachricht | P3-05 | AT-12 | A | getestet (bestanden) |
| WF-04.4 | Direktversand mit ausdrücklicher Berechtigung | P3-05, P3-06 | AT-39 | A | getestet (bestanden) – nur mit Recht und ohne abweichende Entscheidung anderer Fachbereiche |
| WF-04.5 | Interne Gründe/Notizen nicht in externe Nachrichten | P4-01 | ZT-WF-04.5 | U, A | in Arbeit – interne Platzhalter in externen Vorlagen gesperrt, Warnhinweis in der Vorschau bei übernommenen internen Texten (getestet); vollständige Vorlagenprüfung mit Phase 4 |
| WF-04.6 | Mehrere Fachbereiche: Einzelentscheidungen gespeichert, keine automatische Ablehnung | P3-05 | ZT-WF-04.6 | A | getestet (bestanden) – Widerspruch erzeugt Klärungsaufgabe |
| WF-05.1 | Vertagung nur mit zukünftigem Datum, Grund, Verantwortlichem | P3-07 | AT-13 | A | getestet (bestanden) |
| WF-05.2 | Am Wiedervorlagedatum Aufgabe und Benachrichtigung | P3-07 | AT-14 | I | getestet (bestanden) |
| WF-05.3 | Anzeige im Dashboard; erneute Entscheidung möglich | P3-07, P3-09 | ZT-WF-05.3 | E | umgesetzt – Kalender und Kennzahl „Fällige Wiedervorlagen“; erneute Entscheidung aus „Zurückgestellt“ |
| WF-05.4 | Keine doppelte Benachrichtigung bei wiederholter Jobausführung | P3-07 | AT-14 | I | getestet (bestanden) |
| WF-05.5 | Aufbewahrungsregeln bleiben trotz Vertagung wirksam | P5-04 | ZT-WF-05.5 | I | offen |
| WF-06.1 | Statusmodell mit 15 Status | P3-01 | ZT-WF-06.1 | U | getestet (bestanden) – Matrix-Dokument und Code abgeglichen |
| WF-06.2 | Übergänge serverseitig per dokumentierter Matrix | P3-01 | AT-27, ZT-WF-06.2 (alle unzulässigen Paare) | U, A | getestet (bestanden) – alle unzulässigen Paare aus Status und Übergang |
| WF-06.3 | Protokoll: vorheriger/neuer Status, Zeitpunkt, Akteur | P3-01 | ZT-WF-06.3 | A | getestet (bestanden) |
| WF-06.4 | Keine unbemerkte Überschreibung (optimistische Sperre) | P3-01 | AT-26 | A | getestet (bestanden) |
| WF-06.5 | Versandstatus getrennt; Fehlschläge nie als versendet | P3-06 | AT-16, AT-07 | I | getestet (bestanden, Simulation) – Status erst nach Übergabe; Fehlschlag behält Status, Abbruch möglich |

### VG-01, EM-01 – Gespräche und E-Mail (§16, §17)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| VG-01.1 | Termine mit Datum, Uhrzeit, Dauer, Ort, Teilnehmern, Ansprechpartner, Videolink, Notizen, Ergebnis | P4-02 | ZT-VG-01.1 | A, E | getestet (bestanden) – API-Tests und Browser-Test (Termin, Teilnehmende, Videolink); Notiz und Ergebnis per API-Test |
| VG-01.2 | Einladung, Verschiebung, Absage per E-Mail; optionale ICS-Datei | P4-02 | ZT-VG-01.2 | I | getestet (bestanden, Simulation) – ICS mit UID/SEQUENCE, METHOD REQUEST bzw. CANCEL; SMTP-Testserver und Mailpit |
| VG-01.3 | Abschlussentscheidung erfassen | P4-04 | ZT-VG-01.3 | A | getestet (bestanden) – T17 bis T22 per API-Test; seit 0.5.0 mit Freigaberegeln für die Zusage (BET-01) |
| EM-01.1 | SMTP konfigurierbar inkl. Testversand und Versandprotokoll | P2-07 | AT-43 | I, R | getestet (bestanden, Simulation) – Testversand; Versandprotokoll je Bewerbung |
| EM-01.2 | SMTP-Zugangsdaten geschützt | P2-07 | AT-43 | A | getestet (bestanden) |
| EM-01.3 | Zuverlässiger Versand mit begrenzten Wiederholungen | P2-07 | AT-07, ZT-EM-01.3 | I | getestet (bestanden, Simulation) |
| EM-01.4 | Alle Vorlagen aus §17.2 frei bearbeitbar | P4-01 | ZT-EM-01.4 | A, E | getestet (bestanden) – alle Vorlagen einschließlich „Bitte um Einwilligung in den Bewerberpool“ (0.5.0) vorhanden und bearbeitbar |
| EM-01.5 | Platzhalter; nicht auflösbare Pflichtplatzhalter vor Versand erkennen | P4-01 | ZT-EM-01.5 | U | getestet (bestanden) – für alle Vorlagen; Platzhalter `gespraechsdatum`, `gespraechsort`, `videolink`, `eintrittsdatum` ergänzt |
| EM-01.6 | Vorschau und Bearbeitung vor manuellem Versand | P4-01 | ZT-EM-01.6 | E | getestet (bestanden) – alle manuell ausgelösten Bewerbermails (Unterlagenanforderung, Einladung, Terminverschiebung, Terminabsage, Absage, Zusage, Zwischenbescheid); Browser-Test für Einladung, Verschiebung, Absage des Termins und Zwischenbescheid |
| EM-01.7 | Historie: Empfänger, Betreff, Inhalt, Zeitpunkt, Mitarbeiter, Versandstatus | P4-03 | AT-16, ZT-EM-01.7 | A | getestet (bestanden, Simulation) – inkl. erneutem Senden als Kopie (API- und Browser-Test) |
| EM-01.8 | Zustände ausstehend/übergeben/fehlgeschlagen; kein Zustellversprechen; Dublettenvermeidung | P2-07 | ZT-EM-01.8 | I | getestet (bestanden, Simulation) |

### AK-01, DB-01, DB-02 – Akte, Dashboard, Eskalation (§18–20)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| AK-01.1 | Zentrale Akte mit allen Bestandteilen und chronologischer Zeitleiste | P3-02 | ZT-AK-01.1 | E | getestet (bestanden) (Browser-Test) |
| AK-01.2 | Mehrere Bewerbungen derselben Person getrennt; Dublettenhinweis ohne Zusammenführung | P3-02 | ZT-AK-01.2 | A | getestet (bestanden) |
| AK-01.3 | Suche und Filter berechtigungskonform | P3-09 | AT-10, ZT-AK-01.3 | A | getestet (bestanden) |
| DB-01.1 | Rollenbezogene Kennzahlen (alle aus §19) | P3-09 | ZT-DB-01.1 | A | getestet (bestanden) – inkl. „Gespräche in den nächsten 7 Tagen“ (0.4.0); Fachbereich, ausstehende Entscheidungen und Einladungen über die Statuszahlen |
| DB-01.2 | Ansichten: Tabelle, Kanban, Aufgaben, Kalender, Suche, individuelle Filter | P3-09 | ZT-DB-01.2 | E | getestet (bestanden) – Tabelle, Tafel, Aufgaben, Kalender (Monatsliste), Suche, gespeicherte Filter |
| DB-01.3 | Kanban unterliegt denselben Workflow- und Rechteregeln | P3-09 | AT-27, ZT-DB-01.3 | A, E | getestet (bestanden) – Tafel nutzt die serverseitig zulässigen Übergänge; per Tastatur bedienbar (Browser-Test) |
| DB-02.1 | Konfigurierbare Bearbeitungsfristen und Stufen (3/5/10) | P3-08 | AT-15 | I | getestet (bestanden) |
| DB-02.2 | Wochenenden und Feiertage berücksichtigen | P3-08 | AT-15, ZT-DB-02.2 | U | getestet (bestanden) |
| DB-02.3 | Erledigte Aufgaben lösen keine Erinnerungen aus | P3-08 | AT-45 | I | getestet (bestanden) |
| DB-02.4 | Eindeutige Ereignisse verhindern Doppelversand | P3-08 | ZT-DB-02.4 | I | getestet (bestanden) |

### BP-01, ST-02 – Pool und Statistik (§21, §22)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| BP-01.1 | Aufnahme nur mit gesonderter, dokumentierter Einwilligung | P5-01 | AT-21 | A | getestet (bestanden) – AT-21 per API-Test (`test_pool_requires_consent`) und im Browser |
| BP-01.2 | Einwilligung anfordern; Textversion, Zeitpunkt, Gültigkeit dokumentieren | P5-01 | ZT-BP-01.2 | A, E | getestet (bestanden, Simulation) – Link per E-Mail (Mailpit), Fassung des Einwilligungstexts, Zeitpunkt, Kanal und Gültigkeit gespeichert; Einwilligungstext ist ein Entwurf (OE-46) |
| BP-01.3 | Pool durchsuchen, neue Stelle zuordnen | P5-01 | ZT-BP-01.3 | A | getestet (bestanden) – Suche nach Name, Nummer, Stelle, Schlagwort; Zuordnung zu veröffentlichter Stelle |
| BP-01.4 | Widerruf erfassen | P5-01 | AT-22 | A | getestet (bestanden) – Widerruf im Portal (Browser-Test) und Erfassung durch die Personalabteilung |
| BP-01.5 | Bei Ablauf/Widerruf Pool-Zuordnung beenden und löschen (soweit keine andere Rechtsgrundlage) | P5-01, P5-04 | AT-22, ZT-BP-01.5 | I | getestet (bestanden) – Ablauf und Widerruf beenden den Eintrag; danach Löschung zum Löschdatum (`test_withdrawal_ends_pool_and_allows_deletion`, `test_pool_consent_expires`) |
| BP-01.6 | Keine automatische Aufnahme | P5-01 | AT-21 | A | getestet (bestanden) – Aufnahme nur durch eine Person mit gültiger Einwilligung |
| ST-02.1 | Auswertungen nach Zeitraum, Stelle, Einrichtung, Fachbereich, Herkunft | P5-02 | AT-29 | A | getestet (bestanden) – Zeitraum, Stelle, Einrichtung, Fachbereich, Herkunft |
| ST-02.2 | Durchschnittliche Bearbeitungsdauer, Zeit bis zur ersten Entscheidung | P5-02 | ZT-ST-02.2 | U | getestet (bestanden) – Durchschnitte erst ab k Fällen |
| ST-02.3 | Anzahl Gespräche, Einstellungen, Ablehnungen, überfällige Vorgänge | P5-02 | ZT-ST-02.3 | A | getestet (bestanden) |
| ST-02.4 | Filter nach Zeitraum, Fachbereich, Einrichtung, Stelle; berechtigungskonform | P5-02 | AT-29 | A | getestet (bestanden) – AT-29: Filter nach Fachbereich, nur Bewerbungen im Geltungsbereich (`test_statistics_filter_and_scope`) |
| ST-02.5 | CSV- und Excel-Export mit Berechtigungsprüfung | P5-02 | ZT-ST-02.5 | A | getestet (bestanden) – CSV und Excel nur mit `stats.export`; Export protokolliert |
| ST-02.6 | Nach Löschung nur anonymisierte Statistik; Kleingruppenschutz | P5-02, P5-04 | ZT-ST-02.6 | I | getestet (bestanden) – anonymisierte Fakten gelöschter Bewerbungen, Werte unter k unterdrückt (k = 5, OE-26) |

### AD-01 – Administration (§23)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| AD-01.1 | Administration für alle in §23 genannten Bereiche | P1-17, P2-03, P2-07, P3-08, P4-01, P5-04 | ZT-AD-01.1 (Checkliste) | E, M | in Arbeit (Benutzer, Rollen, Organisation, LDAP, Einstellungen, Protokoll, System; ab 0.2.0 SMTP, Vorlagen, Formular, Datenschutzhinweise; ab 0.3.0 Feiertage, Fristen und Eskalation) |
| AD-01.2 | Kritische Einstellungen besonders geschützt, Änderungen protokolliert | P1-05, P1-06 | ZT-AD-01.2 | A | getestet (bestanden) |
| AD-01.3 | Passwörter und Zugangsdaten nie im Klartext | P1-05 | AT-43, ZT-AUTH-01.8 | A | getestet (bestanden) (LDAP; SMTP Phase 2) |

### DS-01, DS-02 – Datenschutz (§24)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| DS-01.1 | Konfigurierbare Aufbewahrungsfristen, automatische Löschdatumsberechnung, tägliche Löschroutine | P5-04 | AT-23 | I | getestet (bestanden) – Regeln konfigurierbar, Löschdatum beim Abschluss, tägliche Routine 02:17 Uhr (Aufruf durch den Zeitplaner im laufenden Betrieb nicht automatisiert geprüft) |
| DS-01.2 | Standard nach Absage sechs Monate (vor Produktivbetrieb bestätigen) | P5-04 | AT-17 | A | getestet (bestanden) – 6 Monate nach Absage, vom Auftraggeber am 10.12.2026 bestätigt (OE-08) |
| DS-01.3 | Begründete, befristete, protokollierte Löschsperren | P5-04 | AT-24 | I | getestet (bestanden) – Grund, Prüfdatum, Aufgabe bei Fälligkeit, Audit (AT-24) |
| DS-01.4 | Dokumente, Kommunikationsdaten, Suchindizes, temporäre Kopien einbezogen | P5-04 | AT-23, ZT-DS-01.4 | I | getestet (bestanden) – Akte, Dateien, Notizen, Bewertungen, Nachrichten, Termine, Aufgaben, Einwilligungen; verwaiste Dateien werden entfernt. Es gibt keinen separaten Suchindex |
| DS-01.5 | Backups mit Fristen; nach Restore Löschungen erneut anwenden | P5-04, P6-04 | AT-31 | I | in Arbeit – Löschjournal außerhalb der Datenbank und `reapply-deletions` getestet; Backup-Skripte mit Fristen folgen in Phase 6 (P6-04) |
| DS-01.6 | Keine unbeabsichtigte Rückkehr gelöschter Bewerbungen | P6-04 | AT-31 | I | offen |
| DS-02.1 | Auskunft, Export, Berichtigung, Löschung, Einschränkung, Widerruf | P5-05 | ZT-DS-02.1 | A, E | getestet (bestanden) – Auskunft als ZIP, Berichtigung über Stammdaten, vorzeitige Löschung, Einschränkung, Widerruf |
| DS-02.2 | Exporte besonders geschützt | P5-05 | ZT-DS-02.2 | A | getestet (bestanden) – Export nur mit `dsr.manage`, ohne Zwischenspeicherung (no-store), Abruf protokolliert |
| DS-02.3 | Versionierte Datenschutzhinweise im Portal | P2-04 | ZT-DS-02.3 | A | getestet (bestanden) – Text ist ein Entwurf (OE-09) |
| DS-02.4 | Keine Übermittlung an externe KI; keine automatisierte Bewertung/Auswahl/Ablehnung | alle | ZT-DS-02.4 (Code-Review, Netzwerkisolation) | M | umgesetzt (keine externen Dienste) |
| DS-02.5 | Nur fiktive Daten in Entwicklung und Test | alle | ZT-DS-02.5 (Review der Fixtures) | M | getestet (bestanden) |

### SI-01, SI-02 – Sicherheit und Protokollierung (§25, §26)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| SI-01.1 | HTTPS, verschlüsselte LDAP-Verbindung mit Zertifikatsprüfung, sichere SMTP-Konfiguration | P1-02, P1-10, P2-07 | AT-46, AT-56, ZT-SI-01.1 | I | in Arbeit (LDAP und SMTP mit Zertifikats- und Hostnamenprüfung getestet; HTTPS am externen Proxy) |
| SI-01.2 | Mehr-Faktor-Authentifizierung | P1-09 | ZT-SI-01.2 | A, E | getestet (bestanden) |
| SI-01.3 | Serverseitige Zugriffskontrolle auf alle Objekte und Dokumente; standardmäßig keine Rechte | P1-13 | AT-10, AT-60 | A | getestet (bestanden) |
| SI-01.4 | Schutz gegen SQL-Injection, XSS, CSRF; Rate-Limiting; Spam-Schutz ohne externen Dienst | P1-03, P1-08, P2-06 | ZT-SI-01.4, P6-02 (ZAP) | A, I | in Arbeit (CSRF, Rate-Limits, Sperre, Spam-Schutz ohne externen Dienst getestet; ZAP Phase 6) |
| SI-01.5 | Argon2id, sichere Sitzungen, automatischer Sitzungsablauf | P1-07, P1-08 | ZT-SI-01.5 | U, A | getestet (bestanden) |
| SI-01.6 | Automatische Schadsoftwareprüfung; keine öffentlich zugänglichen Unterlagen | P2-05 | AT-04, AT-44 | I | getestet (bestanden) |
| SI-01.7 | Verschlüsselte Backups; keine Secrets im Code; keine Bewerberdaten in Fehlerprotokollen | P1-01, P1-03, P6-04 | ZT-SI-01.7 (Secret-Scan, Log-Prüfung) | I | in Arbeit (keine Secrets im Code, keine Bewerberdaten in Logs; Backups Phase 6) |
| SI-01.8 | Prüfung von Abhängigkeiten und Images auf Schwachstellen | P1-01, P6-02 | ZT-SI-01.8 | I | getestet (bestanden): pip-audit, npm audit und Trivy in der CI ohne kritische/hohe Befunde |
| SI-01.9 | API-Doku und Verwaltungsendpunkte nicht ungeschützt | P1-03 | ZT-SI-01.9 | A | getestet (bestanden) |
| SI-02.1 | Protokollierung aller in §26 genannten Ereignisse | P1-06 + jeweilige Aufgaben | ZT-SI-02.1 (je Ereignistyp) | A | in Arbeit (Ereignisse aus Phasen 1–5 protokolliert; Vollständigkeitsprüfung je Ereignistyp in Phase 6) |
| SI-02.2 | Akteur, Zeitpunkt, Aktion, Referenz; keine unnötigen sensiblen Inhalte | P1-06 | ZT-SI-02.2 | U | umgesetzt |
| SI-02.3 | Schutz gegen unberechtigte Veränderung | P1-06 | ZT-SI-02.3 (Hash-Kette, DB-Rechte) | I | getestet (bestanden) |
| SI-02.4 | Eigenes Berechtigungs- und Löschkonzept für Protokolle | P1-06, P5-06 | ZT-SI-02.4 | A | getestet (bestanden) – Lese- und Exportrecht getrennt; Aufbewahrung 24 Monate mit `purge-audit-log` (OE-49) |

### BET-01 – Beteiligung und Freigaben (§27)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| BET-01.1 | Konfigurierbare Beteiligung von Interessenvertretungen und Schwerbehindertenvertretung | P5-03 | ZT-BET-01.1 | A | getestet (bestanden) – generische Regeln je Rolle und Einheit (welche Gremien: OE-10) |
| BET-01.2 | Zusätzliche Freigabeschritte; optionale Freigabe durch Geschäftsführung | P5-03 | ZT-BET-01.2 | A | getestet (bestanden) – erforderliche Freigaben vor der Zusage (T21); Freigabe durch Geschäftsführung als Regel möglich |
| BET-01.3 | Zugriff auf notwendige Vorgänge beschränkt und protokolliert | P5-03 | ZT-BET-01.3 | A | getestet (bestanden) – Geltungsbereich „Beteiligung“ nur bei offener Anfrage; Abruf und Entscheidung protokolliert |

### NF – Nichtfunktionale Anforderungen (§28)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| NF-01 | 95 % typischer Seitenaufrufe < 2 s | P6-03 | AT-32 | L, R | offen |
| NF-02 | Mindestens 50 gleichzeitige Benutzer | P6-03 | AT-32 | L, R | offen |
| NF-03 | Mindestens 10.000 Bewerbungen | P6-03 | AT-32 | L, R | offen |
| NF-04 | Erster Versandversuch der Eingangsbestätigung binnen 60 s | P2-07 | AT-06 | I | getestet (bestanden, Simulation) |
| NF-05 | Datensicherung mindestens täglich | P6-04 | AT-25, ZT-NF-05 | I | offen |
| NF-06 | RPO 24 h | P6-04 | AT-25 | R | offen |
| NF-07 | RTO max. 4 h | P6-04 | AT-25 | R | offen |
| NF-08 | Löschroutine mindestens täglich | P5-04 | AT-23, ZT-NF-08 | I | getestet (bestanden) – tägliche Routine (Funktion getestet; Zeitplan im Betrieb nicht automatisiert geprüft) |
| NF-09 | Wiedervorlagenprüfung mindestens stündlich | P3-07 | AT-14 | I | getestet (bestanden) – Jobfunktion; stündlicher Zeitplan im Worker konfiguriert, dessen Auslösung nicht gesondert getestet |
| NF-10 | WCAG 2.2 AA für das öffentliche Portal | P2-02 | AT-41, ZT-NF-10 (axe + manuelle Prüfung) | E, M | in Arbeit (axe ohne Befund, Tastaturbedienung per E2E; manuelle Prüfung mit Screenreader offen) |
| NF-11 | Keine Abhängigkeit von anderen VAMIREO-Projekten | P1-02 | AT-33, AT-34, AT-35 | R | in Arbeit (Parallelbetrieb und Neustart ohne Beeinträchtigung getestet, AT-35 Simulation) |
| NF-12 | Zeitzone Europe/Berlin; eindeutige interne Zeitspeicherung (§28 Text) | P1-04 | ZT-NF-12 (Sommer-/Winterzeit, Jahreswechsel) | U | getestet (bestanden) |
| NF-13 | Referenzumgebung, Testdatenumfang, typische Seitenaufrufe vor Leistungsabnahme dokumentiert (§28 Text) | P6-03 | Review | M | offen |

### DEP-01 – Docker-Bereitstellung (§29)

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| DEP-01.1 | Compose mit Frontend, Backend, PostgreSQL, Redis, Worker, Scheduler, ClamAV | P1-02 | AT-33 | I | umgesetzt (inkl. ClamAV) |
| DEP-01.2 | Projektspezifische Netzwerke und Volumes; keine Namens-/Portkonflikte | P1-02 | AT-35, ZT-DEP-01.2 | I | getestet (bestanden) – `scripts/check-parallel.sh` |
| DEP-01.3 | Persistente Volumes, Healthchecks, Neustartregeln, konfigurierbare Ports und Ressourcenlimits | P1-02 | ZT-DEP-01.3 | I | umgesetzt |
| DEP-01.4 | Migrationen, zentrale Konfiguration, `.env.example`, getrennte Dev-/Prod-Konfiguration | P1-02, P1-04 | AT-30, ZT-DEP-01.4 | I | umgesetzt |
| DEP-01.5 | Backup-/Restore-Skripte, dokumentierter Updateprozess | P6-04, P6-05 | AT-25, AT-30 | I, R | offen |
| DEP-01.6 | Datenbank und interne Dienste standardmäßig nicht öffentlich erreichbar | P1-02 | ZT-DEP-01.6 (Portscan) | I | umgesetzt (ZT-Portscan ausstehend) |
| DEP-01.7 | Keine Produktiv-Secrets in Beispieldateien | P1-02 | ZT-DEP-01.7 (Secret-Scan) | I | umgesetzt |
| DEP-01.8 | Dokumente, Datenbank, Konfiguration konsistent sichern | P6-04 | AT-25 | I | offen |

### LF – Lieferumfang (§32)

| ID | Anforderung | Aufgabe | Nachweis | Status |
|---|---|---|---|---|
| LF-01 | Quellcode, Compose, Migrationen, `.env.example` | P1–P6 | Repository | in Arbeit |
| LF-02 | `README.md`, `CHANGELOG.md`, `CLAUDE.md` | P0-07 | Repository | umgesetzt |
| LF-03 | `INSTALLATION.md`, `ADMINISTRATION.md`, `BENUTZERHANDBUCH.md` | P1-19, P2-11, P3-10, P3-13, P4-05, P6-08 | Review | in Arbeit (INSTALLATION.md, ADMINISTRATION.md und BENUTZERHANDBUCH.md auf Stand 0.3.1, in der Anwendung unter sys → Info → Handbuch; weitere Phasen folgen) |
| LF-04 | `DATENSCHUTZ.md`, `SICHERHEIT.md`, `BACKUP_RESTORE.md`, `UPDATE.md` | P5-07, P6-08 | Review | in Arbeit (`DATENSCHUTZ.md` seit 0.5.0 als Entwurf; übrige Phase 6) |
| LF-05 | `TESTPLAN.md`, `TESTREPORT.md`, `ANFORDERUNGSMATRIX.md` | P0-05, P1-19, je Phase | Review | in Arbeit (Stand 0.3.1) |
| LF-06 | Architekturplan, Datenbankmodell, Rollen-/Rechtematrix, Workflow-/Statusmatrix | P0-01 bis P0-04 | `docs/` | umgesetzt |
| LF-07 | OpenAPI-Dokumentation; Unit-, Integrations-, API-, E2E-Tests; ausschließlich fiktive Testdaten | alle | CI-Lauf | in Arbeit |

### EX – Ergänzungen des Auftraggebers (ab 0.3.1)

Wünsche des Auftraggebers vom 10.12.2026, die im Pflichtenheft nicht oder nur allgemein enthalten sind (vgl. §23 „System- und Versionsinformationen“, §32 Handbücher).

| ID | Anforderung | Aufgabe | Tests | Ebene | Status |
|---|---|---|---|---|---|
| EX-01 | Software-Info in sys: Entwicklungsstand (Version, Projektstatus, Änderungen je Version) für alle Mitarbeitenden | P3-11 | ZT-EX-01 | U, E | getestet (bestanden) |
| EX-02 | Editor für formatierten Text (WYSIWYG) für Stellenausschreibungen, persönliche Nachricht bei der manuellen Erfassung und weitere lange Texte; sichere Speicherung | P3-12 | ZT-EX-02 | U, A, E | getestet (bestanden) (Umfang siehe OE-40; Screenreader-Test offen) |
| EX-03 | Fortlaufendes Handbuch, in sys verlinkt, bei jeder Änderung ergänzt | P3-13 | ZT-EX-03 | U, E, M | getestet (bestanden) (Pflege als Regel in `CLAUDE.md`) |
| EX-04 | Impressum und Datenschutzhinweis auf der Karriereseite, frei eingebbar | P3-14 | ZT-EX-04, AT-41 (axe) | A, E | getestet (bestanden) (Texte des Auftraggebers fehlen: OE-09, OE-37) |
| EX-05 | Firma im Kopf der Karriereseite, Daten aus der Organisation | P3-15 | ZT-EX-05 | A, E | getestet (bestanden) (Auswahl bei mehreren Gesellschaften: OE-38) |
| EX-06 | Alle Mitarbeitenden über Updates per E-Mail informieren | P3-16 | ZT-EX-06 | U, A, E | getestet (bestanden, E-Mail als Simulation: SMTP-Testserver, Mailpit) (Abbestellen: OE-41) |
| EX-07 | E-Mail an Mitarbeitende, sobald ihnen eine Bewerbung zugewiesen wird (Wunsch vom 10.12.2026) | P4-06 | ZT-EX-07 | A | getestet (bestanden, Simulation) – Weiterleitung an Fachbereiche (seit 0.3.0) und neue Zuständigkeit in der Personalabteilung (0.4.0); ohne öffentliche Adresse nur Hinweis in der Anwendung |
| EX-08 | Bewerbungen aus dem Bewerbungspostfach (`bewerbung@…`, Kopano/IMAP) ohne Abschreiben übernehmen (Wunsch vom 10.12.2026); ergänzt BW-04 | P5-08 | ZT-EX-08 | A, E | getestet (bestanden, Simulation: IMAP-Testserver `test-imap`; kein Nachweis gegen Kopano) – Übernahme per Klick, Zuordnung, Verwerfen; keine automatische Anlage (OE-52) |
| EX-09 | Administration nur mit lokalen Konten, immer mit Zwei-Faktor-Anmeldung; Anmeldung als Administration ohne AD möglich (Technische Anforderungen VAMIREO, 11.12.2026; OE-11) | P5-09 | ZT-EX-09 | A | getestet (bestanden) |
| EX-10 | Windows-Anmeldung (Single Sign-on) auf den Terminalservern und Domänen-PCs (Wunsch vom 11.12.2026) | P5-09 | ZT-EX-10 | U, A | getestet (bestanden, Simulation: Kerberos-Tickets vom Samba-Test-AD; kein Windows-Client, nicht gegen das AD des Auftraggebers; Einzelheiten OE-54) |
| EX-11 | Installation als App auf Computer, Smartphone und Tablet (Technische Anforderungen VAMIREO) | P5-09 | ZT-EX-11 | E | getestet (bestanden: Manifest, Service Worker, Offline-Seite im Browser-Test; Installation auf realen Geräten ausstehend; App-Symbol OE-53) |
| EX-12 | Handbuch durchsuchbar und druckbar (Technische Anforderungen VAMIREO); ergänzt EX-03 | P5-09 | ZT-EX-12 | U, E | getestet (bestanden) |
| EX-13 | Logo oben links austauschbar, Hochladen unter sys → Organisation (Technische Anforderungen VAMIREO) | P5-09 | ZT-EX-13 | A, E | getestet (bestanden) |
| EX-14 | Bundesfreiwilligendienst: Rubrik in der Akte (von der Personalabteilung gesetzt, Filter in der Liste) und manuell versendbarer Hinweis auf die externe Stelle als pflegbare E-Mail-Vorlage, nicht versendbar solange der Platzhalter im Text steht (Wunsch vom 17.12.2026, OE-55) | P5-10 | ZT-EX-14 | A, E | umgesetzt (0.5.6) – Nachweis siehe `TESTREPORT.md`; Vorlagentext mit den Kontaktdaten der externen Stelle(n) trägt der Auftraggeber ein |
| EX-15 | Signaturen der Ansprechpartner, gepflegt von der Personalabteilung; Auswahl des Ansprechpartners bei einer Stelle setzt „Öffentlich angezeigter Kontakt“ (Wunsch vom 17.12.2026, OE-55) | P5-10 | ZT-EX-15 | A, E | umgesetzt (0.5.6) – Nachweis siehe `TESTREPORT.md` |
| EX-16 | Karriereportal so ähnlich wie möglich wie die bisherige Stellenseite der Website, damit es diese ersetzen kann; Einleitung über die volle Breite (Wunsch vom 21.12.2026, OE-51) | P5-11 | ZT-EX-16 | U, E | getestet (bestanden; Vergleich per Bildschirmfoto mit der Website, fachliche Durchsicht durch den Auftraggeber ausstehend) |

## 2. Abnahmetests → Anforderungen, Phase, Automatisierung

„Umgebung“: S = automatisiert mit simulierter Infrastruktur (Test-AD, Mailpit), R = zusätzlich in realer Testumgebung des Auftraggebers durchzuführen. Gemäß §30.1 werden S-Ergebnisse im Testreport ausdrücklich als Simulation gekennzeichnet.

| AT | Anforderungen | Phase | Testebene | Automatisiert | Umgebung |
|---|---|---|---|---|---|
| AT-01 | BW-01.1/2, BW-02.1, BW-03.2, WF-01.1/2 | 2 | E, A | ja | S |
| AT-02 | BW-01.2/6, UI-01.8 | 2 | A, E | ja | S |
| AT-03 | BW-02.1–3 | 2 | A | ja | S |
| AT-04 | BW-02.4, SI-01.6 | 2 | I (ClamAV, EICAR) | ja | S |
| AT-05 | BW-03.3 | 2 | A, E | ja | S |
| AT-06 | WF-01.3–6, NF-04 | 2 | I | ja | S, R |
| AT-07 | WF-01.8/9, EM-01.3, WF-06.5 | 2 | I | ja | S |
| AT-08 | BW-04.1/2 | 2 | E | ja | S |
| AT-09 | WF-03.1/2, ORG-01.4 | 3 | A, E | ja | S |
| AT-10 | AUTH-02.6, WF-03.3, TA-04, SI-01.3 | 1 (Basis), 3 | A | ja | S |
| AT-11 | WF-04.1/2 | 3 | A | ja | S |
| AT-12 | WF-04.3 | 3 | A | ja | S |
| AT-13 | WF-05.1 | 3 | A, E | ja | S |
| AT-14 | WF-05.2/4, NF-09 | 3 | I (Job zweimal ausführen) | ja | S |
| AT-15 | DB-02.1/2 | 3 | U, I | ja | S |
| AT-16 | WF-06.5, EM-01.7 | 3/4 | I | ja | S, R |
| AT-17 | WF-02.7, DS-01.2 | 3/4 | I | ja | S |
| AT-18 | AUTH-01.11 | 1 | I, E | ja | S, R |
| AT-19 | AUTH-01.16 | 1 | I | ja | S, R |
| AT-20 | ST-01.4/7 | 2 | A | ja | S |
| AT-21 | BP-01.1/6 | 5 | A | ja | S |
| AT-22 | BP-01.4/5 | 5 | I | ja | S |
| AT-23 | DS-01.1/4, NF-08 | 5 | I | ja | S |
| AT-24 | DS-01.3 | 5 | I | ja | S |
| AT-25 | ARCH-01.4, NF-05–07, DEP-01.5/8 | 6 | I + Zeitmessung | teilweise | R |
| AT-26 | WF-06.4 | 3 | A (parallele Anfragen) | ja | S |
| AT-27 | WF-06.2, DB-01.3, AUTH-02.6 | 3 | A (alle unzulässigen Übergänge) | ja | S |
| AT-28 | UI-01.7 | 2 | E (Smartphone-Viewports) | ja | S |
| AT-29 | ST-02.1/4 | 5 | A | ja | S |
| AT-30 | ARCH-01.4, DEP-01.4/5 | 6 | I (Update über Migrationsstände) | teilweise | R |
| AT-31 | DS-01.5/6 | 6 | I | ja | S, R |
| AT-32 | NF-01–03 | 6 | L (Locust) | ja | R |
| AT-33 | ARCH-01.1/2/5, DEP-01.1, NF-11 | 1, 6 | I (leere Umgebung) | teilweise | S, R |
| AT-34 | ARCH-01.6, NF-11 | 6 | M | nein | R |
| AT-35 | ARCH-01.5, DEP-01.2, NF-11 | 1, 6 | I (Skript, Fremdprojekt parallel) | ja (`scripts/check-parallel.sh`) | S, R |
| AT-36 | UI-01.4 | 1, 6 | U (Prüfsumme) + M | teilweise | – |
| AT-37 | UI-01.2/3/6 | 6 | M | nein | – |
| AT-38 | AUTH-01.21/23 | 1 | I, E | ja | S |
| AT-39 | WF-04.4 | 3/4 | A | ja | S |
| AT-40 | WF-03.4 | 3 | A | ja | S |
| AT-41 | UI-01.9, NF-10 | 2 | E (Tastatur, axe) + M (Screenreader) | teilweise (Tastatur und axe automatisiert; Screenreader manuell offen) | S |
| AT-42 | AUTH-02.7 | 1 | A | ja | S |
| AT-43 | EM-01.1/2, AD-01.3 | 2 | I, E | ja | S, R |
| AT-44 | BW-02.5, SI-01.6 | 2 | A | ja | S |
| AT-45 | DB-02.3 | 3 | I | ja | S |
| AT-46 | AUTH-01.1/2/5, SI-01.1 | 1 | I | ja | S, R |
| AT-47 | AUTH-01.3/11 | 1 | I | ja | S, R |
| AT-48 | AUTH-01.9/16 | 1 | I | ja | S, R |
| AT-49 | AUTH-01.12/14 | 1 | I | ja | S, R |
| AT-50 | AUTH-01.10, AUTH-02.1 | 1 | I | ja | S |
| AT-51 | AUTH-01.17 | 1 | I (verkürztes Intervall) | ja | S, R |
| AT-52 | AUTH-01.16/17 | 1 | I | ja | S, R |
| AT-53 | AUTH-01.18/22 | 1 | I (Test-AD gestoppt) | ja | S, R |
| AT-54 | AUTH-01.7 | 1 | I (Container-Startzeit unverändert) | ja | S |
| AT-55 | AUTH-01.25, ARCH-01.6 | 1, 6 | M | nein | R |
| AT-56 | AUTH-01.6 | 1 | I (fremde CA, abgelaufen, falscher Hostname) | ja | S, R |
| AT-57 | AUTH-02.3, ORG-01.4 | 1 | A | ja | S |
| AT-58 | AUTH-01.13/20 | 1 | I | ja | S |
| AT-59 | AUTH-01.19 | 1 | A | ja | S |
| AT-60 | SI-01.3, AUTH-02.6 | 1 | A (alle Endpunkte) | ja | S |
| AT-61 | AUTH-02.5 | 1 | I | ja | S |
