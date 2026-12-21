# Testreport – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.5.7 (Phasen 1 bis 5, Korrektur 7: Karriereportal wie die Website der Gesellschaft) |
| Testdatum | 21.12.2026 |
| Testplan | `TESTPLAN.md` |
| Gesamtbewertung | Alle ausgeführten automatisierten Tests bestanden, lokal und in der CI. Ergebnisse mit Test-AD, Mailpit, SMTP-Testserver und IMAP-Testserver sind **Simulation**. Reale Tests gegen Mailserver und Bewerbungspostfach (Kopano) des Auftraggebers stehen aus (OE-03, OE-52); die AD-Anbindung hat der Auftraggeber bestätigt. **Die Anwendung ist nicht produktionsbereit.** |

## 1. Testumgebung

| Komponente | Version / Beschreibung |
|---|---|
| Ausführung | Entwicklungs-Container (Linux), Docker 29.9, Compose v5.7 |
| Backend-Tests | Python 3.13.18 (lokal); CI und Image verwenden Python 3.12 |
| Datenbank (Tests) | PostgreSQL 17.12; eigene Datenbank je Testlauf, Anwendungsrolle `recruiting_app` |
| Verzeichnisdienst | **Simulation:** Samba AD DC 4.19.5 (`deploy/test-ad`) mit Test-CA, LDAPS auf Port 636, fiktive Konten; seit 0.5.5 zugleich Kerberos-Server (KDC) mit Dienstkonto, SPN `HTTP/recruiting.testad.vamireo.test` und AES-Keytab |
| Virenscanner | ClamAV 1.4.7 (`clamav/clamav:1.4`), echter `clamd`, Signaturstand des Images; Signaturaktualisierung in den Tests abgeschaltet |
| E-Mail | **Simulation:** Mailpit 1.34.1 im E2E-Stack; in den Backend-Tests lokaler SMTP-Testserver (aiosmtpd) mit eigener Test-CA |
| Bewerbungspostfach (IMAP) | **Simulation:** eigener IMAP-Testserver (`deploy/test-imap`, Python-Standardbibliothek) mit IMAPS und STARTTLS, Test-CA, `MOVE` und `UIDPLUS` abschaltbar; im E2E-Stack als Dienst `test-imap` mit zwei fiktiven Nachrichten. Kein Test gegen Kopano |
| E2E-Stack | `compose.yaml` + `compose.test.yaml` mit selbst gebauten Images `vamireo-recruiting-backend:0.5.7` und `vamireo-recruiting-proxy:0.5.7` (nginx 1.30.8), PostgreSQL 17.12, Redis 7.4, ClamAV, Test-AD, Mailpit, IMAP-Testserver |
| Image-Bau lokal | Aus der Entwicklungsumgebung waren die Debian- und Alpine-Paketspiegel nicht erreichbar. Die **lokal** getesteten Images wurden deshalb ohne den Schritt „Systempakete aktualisieren“ gebaut. Die CI baut die Images mit diesem Schritt, scannt sie (Job `images`) und führt den E2E-Test damit aus (Job `e2e`). | Für 0.5.5 fehlt dem lokalen Backend-Image zusätzlich die Kerberos-Bibliothek (Debian-Paket nicht erreichbar); die Windows-Anmeldung wurde deshalb lokal nur in den Backend-Tests geprüft, nicht im Image. Die CI baut das vollständige Image.
| Browser | Playwright 1.63.0, Chromium (headless); @axe-core/playwright 4.14.1 |
| Node | 22.23 |

## 2. Ergebnisse je Testart

| Testart | Befehl | Ergebnis |
|---|---|---|
| Backend: Unit, API, Integration | `pytest -q` in `backend/` mit `RECRUITING_TEST_REQUIRE_LDAP=1` und `RECRUITING_TEST_REQUIRE_CLAMAV=1` | **266 bestanden** (Stand 0.5.7), 0 fehlgeschlagen, 0 übersprungen (lokal; CI siehe §6) |
| – davon Unit | `tests/unit` | 23 bestanden (darunter abgelaufenes LDAP-Zertifikat, AT-56; 4 zum Einlesen der Keytab) |
| – davon API (inkl. ClamAV und SMTP-Testserver) | `tests/api` | 210 bestanden (darunter 5 zu 0.5.7 in `test_release_057.py`, 5 zu 0.5.6 in `test_release_056.py`, darunter 6 zu den Administrationsregeln in `test_admin_rules.py`, darunter 12 zum E-Mail-Eingang in `test_mail_intake.py`, 5 zur Gestaltung des Karriereportals in `test_portal_design.py`, 19 zu Löschkonzept, Bewerberpool, Beteiligung, Auswertungen, Betroffenenrechten und Audit in `test_phase5.py`, darunter 13 zu Gesprächen, Kalenderdateien, Zusage, Kommunikationsverlauf und Zuweisungsmail in `test_phase4.py`, 32 zum Bewerbungsablauf in `test_workflow.py`, 10 in `test_richtext_legal.py` und 7 in `test_release_notes.py`) |
| – davon LDAP-Integration (Simulation) | `tests/ldap` | 33 bestanden (darunter 14 zur Windows-Anmeldung mit echten Kerberos-Tickets vom Test-AD in `test_kerberos.py`) |
| Backend: Lint / Format | `ruff check`, `ruff format --check` | ohne Befund |
| Backend: Typprüfung | `mypy app` | ohne Befund (116 Dateien) |
| Backend: Abhängigkeiten | `pip-audit --skip-editable` | keine bekannten Schwachstellen |
| Frontend: Lint / Format | `npm run lint` (ESLint, Prettier) | ohne Befund |
| Frontend: Typprüfung | `npm run typecheck` | ohne Befund |
| Frontend: Unit | `vitest run` | **10 bestanden** (darunter 5 zu Software-Info, Handbuch und Handbuchsuche) |
| Frontend: Abhängigkeiten | `npm audit --omit=dev` | 0 Schwachstellen |
| End-to-End inkl. axe | `npx playwright test` gegen einen frisch gestarteten Stack | **42 bestanden** (5 aus Phase 1, 6 aus Phase 2, 4 aus Phase 3, 5 aus Phase 4, 4 aus 0.3.1, 4 aus 0.5.0, 3 aus 0.5.1, 2 aus 0.5.2, 3 aus 0.5.5, 2 aus 0.5.6, 4 aus 0.5.7) lokal mit den Images 0.5.7 (lokale Variante, siehe §1); CI siehe §6 |
| Parallelbetrieb | `scripts/check-parallel.sh -f compose.yaml -f compose.test.yaml` | bestanden (lokal und CI) |
| Nginx-Grenzwerte | manuell gegen den Stack | Upload 3 MB erreicht das Backend; Upload 60 MB → 413; 3 MB an eine andere API → 413; Absendungen ab der 7. Anfrage je Minute und IP → 429 |
| Image-Scan (Trivy) | CI-Job `images` | beide Images ohne kritische und hohe Befunde |

## 3. Abnahmetests

Legende Status: **bestanden (S)** = automatisiert bestanden in simulierter Umgebung · **bestanden** = ohne Simulationsanteil · **teilweise** = Teil der Prüfkriterien nachgewiesen · **offen** = nicht ausgeführt.
Spalte „R ausstehend“: Der Test ist zusätzlich in der realen Testumgebung des Auftraggebers durchzuführen.

### 3.0000000 Korrektur 0.5.7: Karriereportal wie die Website

Nachweise in `backend/tests/api/test_release_057.py` und `e2e/tests/release-0.5.7.spec.ts`. Verglichen wurde zusätzlich per Bildschirmfoto mit der bisherigen Stellenseite der Website (Breite 1100 Pixel, hell und dunkel, Smartphone 390 Pixel); dafür wurden die Verweise der Website **nur lokal** eingetragen. In den automatisierten Tests stehen ausschließlich fiktive Adressen (`example.org`).

| Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|
| Verweise der Website pflegen | Startseite, Band, Seitennavigation (Überschrift, Verweise, Kästen) und Fußzeile mit Symbolen gespeichert und im Portal angezeigt; Bezeichnungen bereinigt; Formatfehler vor dem Speichern mit Zeilennummer, unzulässige Adressen (`javascript:`, `data:`, `ftp:`, ohne Schema, mit Leerzeichen) und unbekannte Symbole vom Server abgewiesen; Höchstzahlen geprüft | bestanden | – |
| Aktuelle Seite | Verweis auf `/karriere/` dieses Servers öffnet das Portal und trägt `aria-current="page"` | bestanden | – |
| Bild der Seitennavigation | Hochladen und Entfernen unter sys → Organisation mit Audit; öffentlich abrufbar; SVG abgewiesen; ohne Recht 403; im Portal mit leerem Alternativtext, auf dem Smartphone ausgeblendet | bestanden | – |
| Einleitung über die volle Breite | Breite der Einleitung entspricht der Breite des Inhaltsbereichs (vorher höchstens 78 Zeichen je Zeile) | bestanden | – |
| Suche im Band | filtert sofort, Ergebnis als Statusmeldung mit „Suche zurücksetzen“, Adresse `?q=…`; von anderen Seiten mit Enter zur gefilterten Übersicht | bestanden | – |
| Schriften lokal | „Roboto Condensed“ geladen (`document.fonts.check`), keine Anfrage an fremde Server | bestanden | – |
| Barrierefreiheit | axe ohne Befund hell, dunkel und mobil, auch Suche ohne Treffer und Einstellungen mit Fehlern; keine waagerechte Scrollleiste bei 390 Pixeln | bestanden | ja (Screenreader, AT-41) |
| Anschrift im Kopf abschaltbar | ausgeschaltet: Kopf nur mit Logo; Standard bleibt eingeschaltet (Tests aus 0.3.1 unverändert bestanden) | bestanden | – |

### 3.000000 Korrektur 0.5.6: Bundesfreiwilligendienst und Signaturen

Nachweise in `backend/tests/api/test_release_056.py` und `e2e/tests/release-0.5.6.spec.ts`. Der Versand ist **Simulation** (lokaler SMTP-Testserver bzw. Mailpit); die Vorlage mit den echten Kontaktdaten der externen Stelle(n) trägt der Auftraggeber ein.

| Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|
| Rubrik setzen und filtern (EX-14) | Rubrik „bfd“ in der Akte gesetzt, im Protokoll nur mit Feldname vermerkt, in Liste und Filter (auch „Ohne Rubrik“) sichtbar; unbekannte Rubrik abgewiesen; Entfernen möglich; Rubrik bei manueller Erfassung übernommen; im Browser über „Angaben korrigieren“ und Filter `?rubric=bfd` mit axe ohne Befund | bestanden | – |
| Hinweis auf die externe Stelle (EX-14) | Vorlage nur bei Rubrik „bfd“ angeboten; Vorschau warnt, solange der Platzhalter im Text steht; Versand mit Platzhalter (auch im bearbeiteten Text) abgewiesen, keine Nachricht angelegt; nach Vervollständigen der Vorlage versendet ohne Statuswechsel | bestanden (S) | ja (Text mit echten Kontaktdaten) |
| Signaturen (EX-15) | Personalabteilung pflegt Signaturen (max. 1.000 Zeichen, leer entfernt, Audit); Administrator und Person ohne Recht erhalten 403; Auswahl des Ansprechpartners bei „Neue Stelle“ setzt die Signatur in „Öffentlich angezeigter Kontakt“, von Hand geänderter Text bleibt erhalten; Kontakttext bis 1.000 Zeichen | bestanden | – |
| Zuweisungsmail (Rückfrage 17.12.2026) | bereits vorhanden und getestet (EX-07): Weiterleitung an Fachbereich oder Person und neue Zuständigkeit in der Personalabteilung lösen E-Mail und Hinweis in der Anwendung aus | bestanden (S), unverändert | ja |

### 3.00000 Korrektur 0.5.5: Grundausstattung und Windows-Anmeldung

Nachweise in `backend/tests/api/test_admin_rules.py`, `backend/tests/ldap/test_kerberos.py`, `backend/tests/unit/test_kerberos_keytab.py`, `frontend/src/pages/info/info.test.ts` und `e2e/tests/release-0.5.5.spec.ts`. **Die Windows-Anmeldung ist Simulation:** echte Kerberos-Tickets vom Samba-Test-AD, angefordert mit der MIT-Kerberos-Bibliothek; kein Windows-Client, kein Browser mit Windows-Anmeldung, nicht Ihr Active Directory. Der Test auf einem Terminalserver ist ein Abnahmeschritt beim Auftraggeber.

| Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|
| Zwei-Faktor-Pflicht für Administration | Einstellung lässt sich nicht abschalten (Wert bleibt an); Konto mit Systemrechten kann seine Zwei-Faktor-Anmeldung nicht entfernen | bestanden | – |
| Systemrechte nur für lokale Konten | Zuweisung einer Rolle mit Systemrechten an ein AD-Konto abgewiesen; bestehende Zuweisung an ein AD-Konto gibt keine Systemrechte und ist markiert, dieselbe Rolle an einem lokalen Konto wirkt; per Windows-Anmeldung angemeldetes AD-Konto erhält auf der Verwaltungsschnittstelle 403 | bestanden | – |
| Windows-Anmeldung: Ablauf | ohne Ticket Aufforderung `Negotiate`; mit gültigem Ticket angemeldet, Konto beim ersten Mal angelegt, Audit mit Anmeldeart „kerberos“ | bestanden (S) | ja |
| Windows-Anmeldung: Zugangsregeln | Nichtmitglied der Zugangsgruppe und im AD gesperrtes Konto abgewiesen, obwohl das Ticket gültig ist | bestanden (S) | ja |
| Windows-Anmeldung: Abwehr | wiederverwendetes Ticket, NTLM-Token, unbrauchbare Daten, Ticket für einen anderen Dienst und fremde Domäne abgewiesen; ohne Einrichtung 404 | bestanden (S) | – |
| Windows-Anmeldung: Einrichtung | Statusanzeige der Keytab (Einträge, Verschlüsselung, Hinweise) ohne Schlüssel; Speichern mit Versionsprüfung; ohne Recht 403; Anmeldung mit Passwort bleibt möglich | bestanden | – |
| App-Installation | Manifest (Typ `application/manifest+json`, Start und Bereich `/app/`, Symbole 192/512 und maskierbar), Service Worker registriert, Offline-Hinweisseite ohne Verbindung; Service Worker lässt `/api/` unberührt | bestanden | ja (Installation auf Geräten) |
| Handbuchsuche | Treffer über beide Handbücher mit Hervorhebung; mehrere Wörter UND-verknüpft; Sprung in das andere Handbuch zum Abschnitt; Hinweise bei zu kurzer Eingabe und ohne Treffer; axe ohne Befund | bestanden | – |
| Druckansicht | im Druckmedium ohne Seitennavigation, Kopfzeile, Suche, Inhaltsverzeichnis und Schaltflächen; Versionsnummer sichtbar | bestanden | – |
| Logos unter sys → Organisation | beide Logo-Karten auf der Seite Organisation, nicht mehr unter Einstellungen; Hochladen des Portal-Logos dort (Regression 0.5.1); axe ohne Befund | bestanden | – |

### 3.0000 Korrektur 0.5.2: E-Mail-Eingang aus dem Bewerbungspostfach

Nachweise in `backend/tests/api/test_mail_intake.py` und `e2e/tests/release-0.5.2.spec.ts`. **Alle IMAP-Nachweise sind Simulation** (IMAP-Testserver); der Abruf aus dem Kopano-Postfach des Auftraggebers ist ein Abnahmeschritt (Administrationshandbuch §20, OE-52).

| Prüfgegenstand | Ist-Ergebnis | Status |
|---|---|---|
| Abruf über IMAPS mit eigener CA; Verschieben nach „VAMIREO-uebernommen“ | Nachrichten gespeichert und im Postfach verschoben; Ordner bei Bedarf angelegt | bestanden (S) |
| Abruf über STARTTLS ohne `MOVE`; Modus „Löschen“ | Ersatz über `COPY`/`\Deleted`/`EXPUNGE`; im Löschmodus Postfach danach leer | bestanden (S) |
| Kein doppelter Abruf | erneuter Durchgang und erneut eingelieferte Nachricht mit gleicher Message-ID werden übersprungen | bestanden (S) |
| Fehlerfälle | fremde CA, falsches Passwort, fehlender Ordner: verständliche Meldung ohne Passwort; nichts gespeichert | bestanden (S) |
| Anhänge | ZIP abgelehnt und mit Grund vermerkt; übergroße Nachricht nur mit Absender und Betreff; Virenfund (EICAR in DOCX) gesperrt und nicht übernehmbar | bestanden (S) |
| Audit | Eingang und Bearbeitung protokolliert, ohne Absender, Betreff oder Dateinamen | bestanden |
| Rechte | Administration richtet ein, sieht aber keine Nachrichten (403); Personalabteilung kann das Postfach nicht einrichten (403); Übernahme ohne `application.mail_intake` abgewiesen | bestanden |
| Übernahme per Klick | Formular vorbelegt (Herkunft, Eingang, Name, E-Mail, Nachricht, Stelle); gewählter Anhang als Lebenslauf in der Akte; Nachrichteninhalt danach gelöscht; zweite Übernahme abgewiesen | bestanden (S) |
| Zuordnung zu bestehender Bewerbung | Vorschlag nach Absenderadresse; Anhang in der Akte; Status unverändert | bestanden |
| Verwerfen, Zurückholen, Bereinigung | Verwerfen mit Grund, Zurückholen innerhalb der Frist; Bereinigung löscht nach 30 Tagen samt Dateien | bestanden |
| Oberfläche | sys → E-Mail-Eingang (Postfach): Einrichten, Verbindung testen, Abruf; E-Mail-Eingang mit Hinweis auf der Startseite, Übernahme, Verwerfen (axe auf allen Seiten) | bestanden (S) |

### 3.000 Korrektur 0.5.1: Karriereportal im Stil der Website

Nachweise in `backend/tests/api/test_portal_design.py` und `e2e/tests/release-0.5.1.spec.ts`. Vorlage war die bisherige Stellenseite der Gesellschaft; ihr Aufbau, ihre Farben und Schriften wurden am 10.12.2026 ausgewertet (OE-51). Die optische Abnahme durch den Auftraggeber steht aus.

| Prüfgegenstand | Ist-Ergebnis | Status |
|---|---|---|
| Überschrift, Einleitung und Leistenfarbe pflegen (sys → Einstellungen) | gespeichert und im Portal angezeigt; Einleitung per Positivliste bereinigt (Skripte, `javascript:`-Links, Bilder und fremde Adressen entfernt); leere Einleitung bleibt leer | bestanden |
| Zu helle Leistenfarbe | `#1f82c0` (4,19 : 1 mit Weiß) mit verständlicher Meldung am Feld abgelehnt; `#1a73ab` angenommen | bestanden |
| Logo des Karriereportals | Hochladen (PNG/JPEG/WebP, Inhaltsprüfung), Anzeige im Portal-Kopf, Entfernen; das Logo der Anwendung bleibt unverändert; Audit-Einträge; ohne Recht 403 | bestanden |
| Stellen als aufklappbare Leisten | per Maus und Tastatur (Enter) auf- und zuklappbar; Inhalt wird beim Aufklappen geladen; „Jetzt bewerben“ führt zum Formular | bestanden |
| Datenschutz-Leiste, Fußzeile | zeigt den veröffentlichten Datenschutzhinweis; Fußzeile mit Impressum, Datenschutz und © der Gesellschaft | bestanden |
| Barrierefreiheit (axe, WCAG 2.2 AA) | ohne Befund im hellen und dunklen Farbschema, mobil, für Übersicht, aufgeklappte Stelle, Datenschutz-Leiste, Formular und Einstellungsseite | bestanden |
| Keine externen Ressourcen | keine Anfragen an fremde Server (Prüfung in jedem Browser-Test) | bestanden |

### 3.00 Phase 5 (neu in 0.5.0)

Nachweise in `backend/tests/api/test_phase5.py` (API, echte Datenbank, Dateisystem, SMTP-Testserver) und `e2e/tests/release-0.5.0.spec.ts` (Browser, Mailpit).

| AT | Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|---|
| AT-17 | Freigabe der Absage | Absage nach Übergabe dokumentiert; Löschdatum = Absagedatum + 6 Monate, in der Akte angezeigt | bestanden (S) | ja |
| AT-21 | Bewerberpool ohne Einwilligung | Aufnahme ohne gültige Einwilligung abgewiesen (409); im Browser erscheint „In den Pool aufnehmen“ erst nach erteilter Einwilligung | bestanden | – |
| AT-22 | Einwilligung widerrufen | Widerruf im Portal und durch Erfassung beendet den Pool-Eintrag; ohne weiteren Speichergrund löscht die Routine die Bewerbung zum Löschdatum; Ablauf nach 12 Monaten ebenso | bestanden (S) | – |
| AT-23 | Löschfrist erreicht | Akte und alle abhängigen Datensätze (Unterlagen, Notizen, Bewertungen, Nachrichten, Termine, Aufgaben, Einwilligungen) gelöscht, Datei aus dem Volume entfernt; Löschnachweis, anonymisierter Fakt, Journal-Eintrag; Audit-Eintrag ohne Namen; Abruf danach 404 | bestanden | – |
| AT-24 | Aktive Löschsperre | Routine löscht nicht; Sperre mit Grund, Prüfdatum und Audit; Prüfaufgabe bei Fälligkeit; nach Aufhebung wird gelöscht | bestanden | – |
| AT-29 | Statistik nach Fachbereich | Filter nach Einheit liefert nur deren Bewerbungen; Personen mit Einheits-Geltungsbereich sehen nur ihre Einheit; Werte unter k unterdrückt; Export nur mit Recht | bestanden | – |
| AT-31 | Wiederherstellung mit zwischenzeitlich gelöschten Daten | **Teil:** wieder eingespielter Datensatz wird über das Löschjournal erneut gelöscht (`reapply-deletions`). Backup und Restore selbst folgen in Phase 6 | teilweise | ja |

Weitere Phase-5-Tests: Regeländerung wirkt nur auf künftige Abschlüsse, Einstellung zählt ab Eintritt, vorzeitige Löschung nur mit Bestätigung, Einschränkung sperrt Bearbeitung und erlaubt Berichtigung, Datenauskunft vollständig ohne technische Schlüssel, Einwilligung über den Portal-Link, erforderliche Freigabe sperrt die Zusage und begrenzt den Zugriff Beteiligter, Rückzug beendet offene Anfragen, Excel-Export mit gültiger Struktur, Audit-Filter und -Export, Bereinigung des Audit-Protokolls mit gültiger Hash-Kette.

### 3.0 Phase 4 (neu in 0.4.0)

Nachweise in `backend/tests/api/test_phase4.py` (API, echte Datenbank, SMTP-Testserver) und `e2e/tests/phase4.spec.ts` (Browser, Mailpit).

| AT | Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|---|
| AT-16 | Freigabe der Einladung | Einladung mit Termin, Ort oder Videolink und internen Teilnehmenden; Kalenderdatei `termin.ics` (RFC 5545) im Anhang; Status „Eingeladen“ erst nach SMTP-Übergabe. Verschieben sendet dieselbe UID mit höherer SEQUENCE; interne Teilnehmende erhalten eine eigene Datei ohne Namen der Bewerberin bzw. des Bewerbers. Im Browser in Mailpit geprüft | bestanden (S) | ja (Import in Outlook/Exchange) |
| AT-17 | Freigabe der Absage | unverändert gegenüber 0.3.0. Löschdatum seit 0.5.0 geprüft (3.00) | teilweise (0.4.0) | ja |
| AT-39 | Direktversand durch Fachbereich mit ausdrücklichem Recht | Regression: Versand nur mit Recht und bei einheitlicher Entscheidung, protokolliert; ohne Recht 403 | bestanden | – |
| AT-43 | SMTP-Konfiguration | Regression: Testversand im Browser an Mailpit, Passwort in keiner Antwort | bestanden (S) | ja |

Weitere Phase-4-Tests: Terminprüfung (Zukunft, Ende nach Beginn, Ort oder Link, gültige Teilnehmende), Terminabsage mit `METHOD:CANCEL` und Rückkehr in die Prüfung (T18), Rückzug sagt geplante Termine ab, Gespräch dokumentieren erst ab Terminbeginn (T17) und nachträglich korrigieren, Zweitgespräch (T20), Zusage mit Eintrittsdatum nach SMTP-Übergabe (T21), Einstellung (T22), Zwischenbescheid mit Vorschau, erneutes Senden als protokollierte Kopie, Kommunikation nur mit Recht, Vorlagenvorschau mit fiktiven Beispieldaten, E-Mail an neu zuständige Personen (P4-06) bzw. nur Benachrichtigung ohne öffentliche Adresse, ICS-Maskierung und Zeilenfaltung.

### 3.1 Phase 3 (neu in 0.3.0)

Nachweise in `backend/tests/api/test_workflow.py` (API, echte Datenbank, SMTP-Testserver) und `e2e/tests/phase3.spec.ts` (Browser, Mailpit).

| AT | Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|---|
| AT-09 | Weiterleitung an Fachbereich | Zuweisung an Einheit und Person; Aufgabe „Zur Sichtung“ und Benachrichtigung für die Mitglieder; Zugriff der Fachbereichsleitung nur nach Zuweisung; im Browser mit Profilbildern der Zuständigen | bestanden (S) | ja (E-Mail) |
| AT-10 | Fremde Bewerbung per URL/API | Fachbereich ohne Zuweisung erhält 404 für Akte und Übergänge; Namenssuche nur in lesbaren Akten | bestanden | – |
| AT-11 | Fachbereich wählt Einladung | Entscheidung gespeichert, Status „Einladung vorgeschlagen“, Aufgabe „Einladung freigeben“ für die Personalabteilung; im Browser mit drei gleichrangigen Optionen ohne Vorauswahl | bestanden | – |
| AT-12 | Ablehnung ohne Versandrecht | Vorschlag gespeichert, keine Nachricht in der Outbox; Direktversand ohne Recht → 403 | bestanden | – |
| AT-13 | Vertagung ohne Datum, Grund oder Verantwortlichen | jeweils abgewiesen (auch Datum heute, Person ohne Zugriff) | bestanden | – |
| AT-14 | Wiedervorlagedatum erreicht | Aufgabe und Benachrichtigung genau einmal, auch bei wiederholter Jobausführung. Geprüft wird die Jobfunktion; der stündliche Zeitplan im Worker ist konfiguriert, seine Auslösung nicht gesondert getestet | bestanden | – |
| AT-15 | Fristüberschreitung | Stufen 1–3 nach Werktagen ausgelöst, je Stufe genau einmal; Wochenenden und Feiertage zählen nicht | bestanden | – |
| AT-16 | Freigabe der Einladung | Status erst nach SMTP-Übergabe; Fehlschlag behält den Status, erzeugt Aufgabe, Abbruch möglich; im Browser mit Vorschau, Versand an Mailpit und anschließendem Status „Eingeladen“ | bestanden (S) | ja |
| AT-17 | Freigabe der Absage | Absage nach Übergabe, Verfahren abgeschlossen, Aufgaben beendet. **Löschdatum nicht geprüft** – Aufbewahrungsfristen folgen mit Phase 5 | teilweise | ja |
| AT-26 | Gleichzeitige Änderungen | veralteter Stand → 409 mit aktuellem Status und Version; keine Überschreibung | bestanden | – |
| AT-27 | Unzulässiger Statuswechsel | alle Paare aus 15 Status und 20 Übergängen, die die Matrix nicht vorsieht, abgewiesen; Status bleibt unverändert; Matrix-Dokument und Code abgeglichen | bestanden | – |
| AT-40 | Entzug der Zuweisung | Zugriff sofort entzogen (404), Aufgaben beendet; Rückholung in die Prüfung (T27) | bestanden | – |
| AT-45 | Abgeschlossene Bewerbung mit offener Erinnerung | Abschluss beendet Aufgaben, Wiedervorlagen und weitere Eskalationen | bestanden | – |

Weitere Phase-3-Tests ohne eigene AT-Nummer: widersprüchliche Entscheidungen erzeugen eine Klärungsaufgabe statt einer Ablehnung (WF-04.6), Direktversand nur bei einheitlicher Entscheidung (AT-39), Vorschau warnt vor übernommenen internen Texten, Notizen-Sichtbarkeit und Bewertungen, Korrekturen im Protokoll ohne Inhalte, Dublettenhinweis, Kennzahlen, Kalender, gespeicherte Filter, Filter „Nur meine“ für Fachbereiche, Profilbilder für Kolleginnen und Kollegen (OE-32), Feiertage und Fristen nur mit Systemrecht, keine Kennzahlen für Administratoren ohne fachliche Rolle.

### 3.2 Phase 2 (neu in 0.2.0)

| AT | Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|---|
| AT-01 | Onlinebewerbung vollständig | Bewerbung auf veröffentlichte Stelle mit Lebenslauf über API und im Browser (mobile Ansicht) eingegangen; Eingangsnummer `BW-2026-…` angezeigt | bestanden (S) | ja |
| AT-02 | Pflichtfelder und Fehlerübersicht | fehlende Pflichtfelder, fehlender Lebenslauf und Pflicht-Zusatzfeld abgewiesen; Fehlerübersicht mit Sprungmarken im Browser | bestanden | – |
| AT-03 | Dateiprüfung | Typ wird am Inhalt geprüft (umbenannte Datei abgewiesen), Einzel- und Gesamtgröße begrenzt; Nginx weist übergroße Anfragen mit 413 ab | bestanden | – |
| AT-04 | Virenprüfung | EICAR-Datei von ClamAV erkannt, in Quarantäne, nicht abrufbar; saubere Datei nach Prüfung abrufbar | bestanden | ja (Signaturaktualisierung) |
| AT-05 | Doppelabsendung | gleicher `submission_key` liefert dieselbe Bewerbung, keine zweite Nummer, keine zweite Bestätigung | bestanden | – |
| AT-06 | Eingangsbestätigung und interne Benachrichtigung | Bestätigung innerhalb von 60 s an SMTP übergeben (im Test gemessen); Aufgabe „Eingang prüfen“ und Benachrichtigung der Personalabteilung angelegt; im E2E-Test in Mailpit empfangen | bestanden (S) | ja |
| AT-07 | SMTP-Ausfall | Bewerbung bleibt gespeichert; Versand wird gestaffelt wiederholt und nach Wiederherstellung zugestellt; nach dem letzten Versuch Status `fehlgeschlagen` und Aufgabe | bestanden (S) | ja |
| AT-08 | Manuelle Erfassung | Bewerbung mit Herkunft und Eingangsdatum erfasst (API und Browser); Bestätigung wählbar; auch ohne E-Mail-Adresse möglich | bestanden | – |
| AT-20 | Stellenzeitsteuerung | geplante Stelle wird veröffentlicht und läuft ab; Veröffentlichung mit vergangener Frist abgewiesen; keine Bewerbung auf nicht annahmefähige Stellen | bestanden | – |
| AT-28 | Mobile Nutzung | Bewerbung in 390 × 844 px vollständig bedienbar, ohne axe-Befund | bestanden | – |
| AT-41 | Barrierefreiheit | axe (WCAG 2.0/2.1/2.2 A und AA) ohne Befund auf allen Portalseiten und den getesteten internen Seiten; Initiativbewerbung vollständig per Tastatur mit sichtbarem Fokus. **Kein Screenreader-Test.** | teilweise | ja |
| AT-43 | SMTP-Konfiguration | Testversand aus der Oberfläche an Mailpit; Passwort erscheint in keiner Antwort; Änderung ohne Neustart wirksam | bestanden (S) | ja |
| AT-44 | Schutz der Unterlagen | Abruf nur mit Recht im Geltungsbereich (sonst 404), anonymer Abruf 401, Dateien in Quarantäne nie abrufbar | bestanden | – |

### 3.3 Phase 1 – in 0.2.0 ergänzt

| AT | Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|---|
| AT-18 | Anmeldung mit Domänen-Zugangsdaten | jetzt auch im Browser: Gruppenmitglied meldet sich an und sieht keine fachlichen Inhalte; Nichtmitglied abgewiesen | bestanden (S) | bestätigt durch Auftraggeber (10.12.2026, siehe §9) |
| AT-35 | Parallelbetrieb | `check-parallel.sh`: projektbezogene Namen, kein `container_name`; Fremdprojekt mit eigener Datenbank und eigenem Redis bleibt beim Neustart unberührt, Daten erhalten | bestanden (S) | ja |
| AT-56 | Ungültige Zertifikate | zusätzlich abgelaufenes Serverzertifikat einer vertrauten CA abgewiesen (lokaler TLS-Server, nicht das Test-AD); Gegenprobe mit gültigem Zertifikat | bestanden (S) | ja |

Alle übrigen Abnahmetests aus Phase 1 (AT-19, AT-38, AT-42, AT-46 bis AT-55, AT-57 bis AT-61, AT-10 Basis, AT-33 vorab, AT-36 Teil) liefen mit der Testsuite 0.4.0 erneut und haben denselben Status wie im Report 0.1.0. Die Abnahmetests aus Phase 2 liefen ebenfalls erneut mit unverändertem Ergebnis; AT-41 umfasst jetzt zusätzlich die internen Seiten aus Phase 3 (Akte, Dialoge, Tafel, Kalender, Feiertage, Fristen).

## 4. End-to-End-Tests (Playwright)

| Test | Ergebnis |
|---|---|
| Anmeldeseite zeigt das Original-Logo unverändert und lädt nichts Externes (UI-01, AT-36) | bestanden |
| Falsche Anmeldedaten: neutrale Meldung | bestanden |
| Administrator: Pflicht zur Zwei-Faktor-Anmeldung, danach Verwaltung im Bereich „sys“ mit aufklappbaren Gruppen, ohne Bewerberzugriff (AT-42) | bestanden |
| Benutzer anlegen, Rolle mit Begründung zuweisen, Erstanmeldung mit Passwortwechsel (AT-38, AT-50) | bestanden |
| Kopfzeile: Benutzereinstellungen mit Profilbild, Designwechsel und Abmelden über das Benutzermenü (Escape schließt das Menü, Fokus zurück) | bestanden |
| Einrichtung durch die Administration: Organisation, Personalabteilung, E-Mail mit Testversand (AT-43), LDAP | bestanden (S) |
| LDAP-Anmeldung im Browser: Zugang über die Gruppe, aber ohne Rechte (AT-18) | bestanden (S) |
| Personalabteilung legt eine Stelle an und veröffentlicht sie mit QR-Code (ST-01) | bestanden |
| Online-Bewerbung mobil mit Upload, Fehlerübersicht, Eingangsnummer und Bestätigung (AT-01, AT-02, AT-06, AT-28); seit 0.5.1 über die aufklappbare Stellenleiste | bestanden (S) |
| Personalabteilung: Aufgabe, Benachrichtigung (Startseite und Glocke in der Kopfzeile, axe), geprüfte Unterlage, Dokumentschutz und manuelle Erfassung (AT-06, AT-08, AT-44) | bestanden (S) |
| Initiativbewerbung vollständig per Tastatur mit sichtbarem Fokus (AT-41) | bestanden |
| Einrichtung: Fachbereich mit Fachbereichsleitung (zuweisungsbezogen); Feiertage und Fristen in „sys“ (axe); keine Kennzahlen für die Administration | bestanden |
| Personalabteilung: Kennzahlen, Tafel per Tastatur („Status ändern“), Prüfung beginnen, Weiterleitung mit Profilbild der Zuständigen (axe auf Startseite, Tafel, Dialog, Akte) | bestanden |
| Fachbereich: Erstanmeldung, Aufgabe „Zur Sichtung“, Entscheidung mit drei gleichrangigen Optionen ohne Vorauswahl (axe) | bestanden |
| Personalabteilung: Einladung mit Termin, Vorschau (Senden erst danach), Versand an Mailpit, Status „Eingeladen“ erst nach Übergabe; Kalender (axe) | bestanden (S) |
| 0.3.1: Stellentext mit dem Editor (Aufzählung über die Werkzeugleiste) erfassen; das Portal zeigt die Liste formatiert (axe auf dem Stellenformular mit Editor) | bestanden |
| 0.3.1: Update-Mitteilung „VAMIREO.recruiting <laufende Version>: Neuerungen“ nach Aktivierung des E-Mail-Versands in Mailpit, je Person genau einmal; Versandstand unter sys → Einstellungen (axe) | bestanden (S) |
| 0.3.1: Administration pflegt Anschrift und Kontakt der Gesellschaft; Software-Info und Handbuch in „sys“ → Info (axe, Handbuch auch in schmaler Ansicht) | bestanden |
| 0.3.1: Datenschutzbeauftragte Person veröffentlicht das Impressum mit dem Editor | bestanden |
| 0.3.1: Karriereportal mobil: Firmenkopf aus der Organisation, Impressum und Datenschutzhinweis im Fuß (axe) | bestanden |
| 0.3.1: Fachbereich sieht in „sys“ nur Software-Info und Handbuch, keine Verwaltungsseiten | bestanden |
| 0.4.0: Einladung enthält Kalenderdatei (Mailpit); Akte zeigt das Gespräch mit Termin und Ort (axe) | bestanden (S) |
| 0.4.0: Termin verschieben mit interner Teilnehmerin und Videolink; Vorschau vor dem Senden; aktualisierte Kalenderdatei an Bewerbende und interne Datei an die Teilnehmerin; Gespräch im Kalender (axe) | bestanden (S) |
| 0.4.0: Zwischenbescheid mit Vorschau senden und erneut senden; Kommunikationsverlauf mit Text und Kennzeichnung der Kopie (axe) | bestanden (S) |
| 0.4.0: sys → Vorlagen: Vorschau mit Beispieldaten (axe) | bestanden |
| 0.4.0: Termin absagen: zurück in die Prüfung, Absage mit Kalenderdatei `METHOD:CANCEL` | bestanden (S) |
| 0.5.0: Rückzug; Einwilligung per Link anfordern (E-Mail in Mailpit), Zustimmung auf der Portalseite ohne Anmeldung, Aufnahme in den Pool mit Schlagworten, Bewerberpool-Seite (axe auf Akte, Portalseite und Pool) | bestanden (S) |
| 0.5.0: Widerruf auf der Portalseite beendet den Pool-Eintrag (axe) | bestanden |
| 0.5.0: Auswertungen mit CSV-Export ohne Personendaten; Beteiligungsregel anlegen (axe auf Seite und Dialog) | bestanden |
| 0.5.0: Datenschutzbeauftragte: Fristen (Absage 6 Monate), vorzeitige Löschung über die Löschübersicht mit Löschnachweis, Audit-Protokoll mit Export (axe) | bestanden |
| 0.5.1: sys → Einstellungen: Überschrift, Einleitung mit dem Editor, zu helle Leistenfarbe abgelehnt, Portal-Logo hochgeladen (axe) | bestanden |
| 0.5.1: Karriereportal hell, mobil: Einleitung, Portal-Logo, Stelle per Tastatur auf- und zuklappen, Datenschutz-Leiste, Fußzeile, „Jetzt bewerben“ (axe) | bestanden |
| 0.5.1: dasselbe im dunklen Farbschema (axe) | bestanden |
| 0.5.2: sys → E-Mail-Eingang (Postfach): IMAPS mit Test-CA einrichten, Verbindung testen, Jetzt abrufen, zwei Nachrichten abgeholt; Administration sieht keine Nachrichten (axe) | bestanden (S) |
| 0.5.2: Personalabteilung: Hinweis auf der Startseite, E-Mail-Eingang, Nachricht mit geprüftem Anhang, Übernahme mit vorbelegten Angaben und Lebenslauf in der Akte, Werbung als Spam verwerfen, Liste „Verworfen“ (axe) | bestanden (S) |

| 0.5.7: sys → Einstellungen: Verweise der Website eintragen, Formatfehler mit Zeilennummer, unzulässige Adresse abgewiesen; Bild der Seitennavigation unter sys → Organisation (axe) | bestanden |
| 0.5.7: Portal wie die Website hell: Kopf nur mit Logo, Band mit Startseite und Verweisen, Seitennavigation mit aktueller Seite und Bild, Einleitung über die volle Breite, lokale Schrift, Fußzeile, Suche im Band (axe) | bestanden |
| 0.5.7: dasselbe im dunklen Farbschema (axe) | bestanden |
| 0.5.7: Portal wie die Website auf dem Smartphone (axe, keine waagerechte Scrollleiste) | bestanden |

## 5. Während der Phase gefundene und behobene Fehler

| Fehler | Behebung |
|---|---|
| 0.5.7 (lokaler Browser-Test, axe): Zwischenüberschriften in aufgeklappten Stellen standen ohne weißen Kasten direkt auf Warmgrau und erreichten in der Akzentfarbe nur 4,26 : 1 | kleinere Überschriften im Portal in dunklerem Blau (`#165a8a`, 6,1 : 1) |
| 0.5.7 (lokaler Browser-Test, axe): Durch die kleinere Schrift waren die Sprungverweise in der Fehlerübersicht des Bewerbungsformulars kleiner als 24 Pixel | Formulare und Hinweise wieder in normaler Schriftgröße; Verweise in Listen mindestens 24 Pixel hoch |
| 0.5.7 (lokaler Browser-Test, axe): Überschrift, aktuelle Seite und Kästen der Seitennavigation im dunklen Farbschema zu kontrastarm | eigene Textfarbe für das dunkle Farbschema |
| 0.5.7 (lokaler Browser-Test, Fehler im Test): Hinweistext in den Einstellungen glich einem älteren Prüftext; erwartete Adresse nach der Suche mit Schrägstrich vor `?q=` | Hinweistext umformuliert; Erwartung im Test angepasst |
| 0.5.6 (lokaler Browser-Test, Fehler im Test): Der neue Test wählte eine Bewerbung ohne E-Mail-Adresse, bei der „Nachricht senden“ zu Recht fehlt | Test wählt jetzt eine offene Bewerbung, an die gesendet werden darf |
| 0.5.5 (lokaler Browser-Test, Fehler im Test): Der Selektor für das Feld „Ort“ traf nach dem Umzug der Logos auch „Portal-Logo hochladen“ auf derselben Seite | Selektor auf exakte Beschriftung umgestellt |
| 0.5.5 (Entwicklung): Windows-Anmeldung wies gültige Tickets als NTLM ab, weil der Mechanismus nicht in Punktschreibweise verglichen wurde; manche Kerberos-Fehler wurden erst beim Lesen von Eigenschaften gemeldet und ergaben einen Serverfehler | Vergleich über `dotted_form`; alle Eigenschaftszugriffe im Fehlerblock, Wiederverwendung als eigener Fehlercode |
| 0.5.3 (CI, Lauf 48781103392): Statuskarte und Formular erhielten denselben React-Schlüssel (Versionsnummer); React stellte die Statuskarte daraufhin doppelt dar (Browser-Test: zwei Schaltflächen „Verbindung testen“) | getrennte Schlüssel `status-…` und `form-…`; Browser-Tests lokal wiederholt (33 bestanden). Version 0.5.3 wurde vor dieser Korrektur übernommen; sie ist deshalb als 0.5.4 nachgeliefert |
| 0.5.3 (Einrichtung beim Auftraggeber): Nach dem Speichern der Postfach-Einstellungen blieb die Meldung eines früheren Verbindungstests („Verbindung abgelehnt“ mit Port 993) stehen, obwohl Port 143 gespeichert und erreichbar war | Statuskarte wird nach dem Speichern neu aufgebaut |
| 0.5.3 (Code-Durchsicht bei der Fehlersuche): Jeder automatische Abruf erhöhte die Version der Postfach-Einstellungen; Speichern nach mehr als einem Abrufzyklus hätte einen Versionskonflikt ergeben | Abrufstatus per `UPDATE` ohne Versionswechsel; `test_fetch_over_imaps_moves_messages_and_checks_attachments` prüft die Version |
| 0.5.3 (Einrichtung beim Auftraggeber, kein Fehler der Anwendung): Kopano-Gateway ohne Zertifikat bzw. ohne STARTTLS in der Fähigkeitenliste; VAMIREO verweigert die unverschlüsselte Anmeldung wie vorgesehen | Zertifikat eingerichtet, IMAPS empfohlen; Administrationshandbuch §20 |
| 0.5.2 (Browser-Test): Nach „Jetzt abrufen“ zeigte die Statuskarte weiter das Ergebnis des vorherigen Verbindungstests statt der Bestätigung des Abrufs | Statuskarte zeigt das Ergebnis der zuletzt ausgelösten Aktion |
| 0.5.2 (Browser-Test, Fehler im Test): Der Menüpunkt „E-Mail-Eingang“ liegt in der eingeklappten Gruppe „Bewerbungen“ | Test klappt die Gruppe auf |
| 0.5.2 (Entwicklung): Eine transaktionsbezogene Sperre gegen parallele Abrufe wäre mit dem Commit je Nachricht freigegeben worden | sitzungsbezogene Advisory-Sperre auf eigener Verbindung |
| 0.5.2 (Entwicklung, Fehler im Test): Zertifikatserzeugung für den IMAP-Testserver in einem noch nicht angelegten Verzeichnis; EICAR hinter einem PDF-Kopf wurde von ClamAV nicht als Fund gewertet | Verzeichnis wird angelegt; Testdatei wie in den übrigen Tests als DOCX |
| 0.5.1 (CI, Lauf 48548455323): Nach dem Speichern der Einstellungen verschwand die Meldung „Gespeichert …“ sofort, weil das Formular mit der neuen Version neu aufgebaut wurde (Zustand ging verloren). Lokal blieb sie wegen langsamerer Antworten kurz sichtbar, in der CI nicht | Hinweiszustand liegt auf der Seite statt im Formular; Browser-Test prüft die Meldung nach dem Speichern |
| 0.5.1 (Browser-Test, axe): Links im Portal (`#1f6fd6`) erreichten auf dem warmgrauen Hintergrund nur 4,04 : 1 | eigene Linkfarbe `#165a8a` (6,1 : 1) im Portal |
| 0.5.1 (Browser-Test, axe): Farbmuster mit Beispieltext neben der Farbwahl war bei zu heller Farbe selbst nicht lesbar | Muster entfernt; die Prüfung erfolgt beim Speichern mit Meldung am Feld |
| 0.5.1 (Browser-Test): Der versteckte Zusatz im Linknamen erzeugte „Jetzt bewerben : …“ mit Leerzeichen | Linkname über `aria-label` („Jetzt bewerben: <Stelle>“, sichtbarer Text am Anfang, WCAG 2.5.3) |
| 0.5.1 (Browser-Test, Fehler im Test): Die Bezeichnung „Karriereportal“ des Navigationsbands enthält „ort“ und machte die Feldsuche „Ort“ im Formular mehrdeutig; der Listeneintrag „Dokumentation und Teamarbeit“ war in der aufgeklappten Leiste doppelt | Band heißt „Hauptnavigation“; Test sucht den Listeneintrag exakt |
| 0.5.0 (Entwicklung): Die Bereinigung des Audit-Protokolls scheiterte am Schutz-Trigger, der jedes `DELETE` abweist | Wartungsschalter `recruiting.audit_maintenance` nur für die Transaktion des Befehls; Trigger lässt nur dann Löschen zu; Test `test_purge_audit_log_keeps_chain_valid` |
| 0.5.0 (Entwicklung): Aufbewahrungsregel erhöhte die Versionsnummer doppelt (manuell und durch die optimistische Sperre) | nur noch die Sperre zählt hoch |
| 0.5.0 (Entwicklung): Die Datenauskunft prüfte auf einen falschen Prüfstatus der Unterlagen („sauber“ statt „clean“) und hätte geprüfte Unterlagen nicht exportiert | korrekter Statuswert; Test `test_data_subject_export` prüft die Dateien im ZIP |
| 0.5.0 (Entwicklung): Der Test „Beteiligung erst ab Phase 5“ erwartete noch die Sperre des Geltungsbereichs | Test auf die neue Freigabe umgestellt |
| 0.5.0 (Browser-Test, Fehler im Test): erwarteter Regeltext statt der angezeigten Kurzbezeichnung, mehrdeutige Schaltfläche „Einwilligen“/„Nicht einwilligen“, axe in einer Seite ohne eigenen Browser-Kontext, Beschreibung im Eingabefeld statt als Text, falscher Pfad zum Audit-Protokoll | Tests angepasst; die Anwendung war jeweils korrekt |
| 0.5.0 (CI-Vorprüfung): Migration `20261212_0007` entsprach nicht der Formatierung (`ruff format`) | formatiert |
| 0.4.0 (Entwicklung): Kalenderdatei maskierte Semikolons falsch (`\;` als ungültige Escape-Sequenz im Python-Quelltext) | korrekte Maskierung; Test `test_ics_escaping_and_folding` |
| 0.4.0 (Entwicklung): Der Policy-Abdeckungstest kannte nur Richtlinien `application.*` unter `/applications`; die neuen Gesprächsendpunkte prüfen `interview.*` | Test lässt `object:interview.*` zu; Architektur §16.9 |
| 0.4.0 (Browser-Test): Nach einer 429-Antwort der Anmeldebremse leert die Anmeldeseite das Passwortfeld; die Anmeldehilfe im neuen Test füllte es nicht erneut aus (Fehler im Test) | Passwort wird je Versuch neu eingetragen |
| 0.4.0 (Browser-Test): Im neuen Test war die Prüfung auf „Abgesagt“ mehrdeutig (Kennzeichen und Feldbezeichnung, Fehler im Test) | Prüfung auf das Kennzeichen |
| 0.4.0 (Browser-Test): Der Test aus 0.3.1 erwartete die Update-Mitteilung fest für Version 0.3.1 | Test liest die laufende Version aus `VERSION` |
| 0.4.0 (lokal): Ein separat gestartetes Test-AD belegte Port 16636; das Test-AD des E2E-Stacks blieb ohne Netz, die LDAP-Browser-Tests schlugen fehl (Umgebung, nicht Anwendung) | separaten Container vor dem Lauf stoppen (TESTPLAN §4c) |
| E2E (0.3.1): Gelegentlich scheiterte eine Anmeldung in der schnellen Testfolge an der Anmeldebremse des Proxys (10 Anmeldungen je Minute und IP, gewollt). Die Oberfläche zeigte dabei nur „Die Aktion ist fehlgeschlagen.“ | Verständliche Meldung bei 429 („Zu viele Anfragen in kurzer Zeit …“); der Browser-Test wartet in diesem Fall und meldet sich erneut an. Die Grenze selbst bleibt unverändert. |
| CI (0.3.1, axe): Breite Tabellen im Administrationshandbuch scrollten waagerecht, waren aber per Tastatur nicht erreichbar (WCAG 2.1.1, `scrollable-region-focusable`). Lokal nicht aufgefallen, weil die Tabellen dort ohne Scrollen passten | Tabellenbereich ist fokussierbar und als Region benannt; der Browser-Test prüft das Handbuch zusätzlich in schmaler Ansicht (800 px) |
| 0.3.1 (Entwicklung): Der Editor stürzte auf der Seite „Datenschutz und Impressum“ ab, wenn er neu aufgebaut wurde (Zugriff auf eine bereits zerstörte Editor-Instanz) | Editor wird nur einmal erzeugt; Attribute werden nachträglich gesetzt; Prüfungen auf zerstörte Instanz |
| axe (0.3.1): Werkzeugleisten-Schaltflächen mit Kurztext („Ü1“, „1.“) passten nicht zum zugänglichen Namen (WCAG 2.5.3) | Symbole statt Kurztext, Name über `aria-label` |
| axe (0.3.1): Kontaktlinks im Kopf des Karriereportals unter 24 px Zielgröße (WCAG 2.5.8) | Mindesthöhe 24 px |
| 0.3.1 (Entwicklung): Migration erzeugte doppelte Constraint-Namen | Namen in der Migration über `op.f()` |
| axe (0.3.0): Schaltfläche „Status ändern“ auf der Tafel hatte einen zugänglichen Namen ohne den sichtbaren Text (WCAG 2.5.3) | Name „Status ändern für BW-…“ |
| 0.3.0: Der Listenfilter „Nur meine“ berücksichtigte nur die Zuständigkeit in der Personalabteilung; die Kennzahl „Meine offenen Zuweisungen“ führte Fachbereiche damit auf eine leere Liste (Fund bei der Dokumentationsdurchsicht) | Filter umfasst aktive Zuweisungen an die Person, vertretene Personen und eigene Einheiten; Test ergänzt |
| 0.3.0 (Entwicklung): Versandgekoppelte Übergänge wurden in derselben Datenbanksitzung mit veraltetem Zustand abgeschlossen | Sperrabfragen laden den Datensatz neu (`populate_existing`) |
| **CI: Test-AD startete nicht** (der private TLS-Schlüssel gehörte nach dem Checkout einem fremden Benutzer; Samba startet dann nicht). Die LDAP-Integrationstests wurden in der CI deshalb **übersprungen statt ausgeführt**. Betrifft auch 0.1.0, siehe §7. | Entrypoint kopiert die Zertifikate mit korrekten Rechten; in der CI sind LDAP und ClamAV Pflicht (fehlender Dienst = Fehlschlag statt Überspringen); der CI-Schritt bricht ab, wenn das Test-AD nicht `healthy` wird |
| axe: sichtbarer Text des Design-Umschalters passte nicht zum zugänglichen Namen | sichtbarer Text „Helles Design“ / „Dunkles Design“ |
| axe: Links in der Fehlerübersicht mit zu geringem Kontrast | Links erben die Textfarbe der Meldung, unterstrichen |
| axe: Zielgröße von Links in Listen unter 24 × 24 px | Mindesthöhe für Listenlinks |
| Tastaturtest: Fokus im Datumsfeld nicht sichtbar (Fokus liegt im Datumswähler des Browsers) | Fokusrahmen auch bei `:focus-within` |
| Nginx startete nicht: `proxy_read_timeout` doppelt gesetzt | Standardwert auf Server-Ebene, Upload-Locations überschreiben ihn |
| Volume für Unterlagen im Container nicht beschreibbar | Verzeichnis im Image mit Eigentümer `recruiting` und Rechten 0700 |
| Vorlagen an Bewerbende konnten den internen Platzhalter `{{link}}` enthalten; er wurde beim Versand leer ersetzt, ein interner Link wäre nie versendet worden (Fund bei der Dokumentationsdurchsicht) | Platzhalter wird beim Speichern abgewiesen; Test `test_template_editing_rules` erweitert |
| E2E-Tastaturtest scheiterte gelegentlich: Der Dateidialog öffnete sich, bevor Playwright ihn abfing (Fehler im Test, nicht in der Anwendung) | Abfang des Dateidialogs vor Testbeginn aktiviert; danach drei Läufe auf frischem Stack ohne Fehlschlag |

## 6. CI

| Lauf | Commit | Ergebnis |
|---|---|---|
| 48394098201 | `cef78a5` | `backend`, `frontend`, `images` bestanden; `e2e` fehlgeschlagen (Test-AD startete nicht, §5) |
| 48395889867 | `b069d4c` | alle Jobs bestanden: `backend` (129 bestanden, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy), `e2e` (11 bestanden, Parallelbetriebstest bestanden) |
| 48398465819 | `61f5bea` | alle Jobs bestanden (Dokumentationsstand 0.2.0 vor der Design-Anpassung) |
| 48443337323 | `dcdc54e` | alle Jobs bestanden (0.3.0: Oberfläche und Browser-Tests Phase 3; `e2e` mit den in der CI gebauten und gescannten Images, 15 bestanden) |
| 48444982270 | `cb4b6d8` | alle Jobs bestanden: `backend` (166 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy), `e2e` (15 bestanden) |
| 48499825277 | `973af3a` | `backend`, `frontend`, `images` bestanden; `e2e` fehlgeschlagen (15 bestanden, 1 fehlgeschlagen, 3 nicht ausgeführt: Tabellen im Handbuch, §5) |
| 48501324785 | `6a9a6d7` | alle Jobs bestanden: `backend` (176 Tests), `frontend`, `images` (Trivy), `e2e` (19 bestanden) |
| 48504643026 | `0df5fd2` | alle Jobs bestanden: `backend` (183 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy), `e2e` (19 bestanden, darunter Update-Mitteilung über Mailpit) |
| 48514179107 | `24a3ff8` | alle Jobs bestanden (0.4.0: Code für Phase 4 mit den Backend-Tests, noch ohne Browser-Tests Phase 4) |
| 48516688463 | `f91c4e2` | alle Jobs bestanden: `backend` (196 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy), `e2e` (24 bestanden, darunter 5 zu Phase 4 über Mailpit) |
| 48533357621 | `b00def7` | alle Jobs bestanden (0.5.0): `backend` (215 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy, mit Systempaket-Aktualisierung), `e2e` (28 bestanden, darunter 4 zu Phase 5 über Mailpit) |
| 48547215139 | `66abe62` | alle Jobs bestanden (0.5.1): `backend` (220 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy, mit Systempaket-Aktualisierung), `e2e` (31 bestanden, darunter 3 zum Karriereportal im neuen Stil) |
| 48548455323 | `babe656` | `backend`, `frontend`, `images` bestanden; `e2e` fehlgeschlagen (28 bestanden, 1 fehlgeschlagen, 2 nicht ausgeführt: verschwindende Speichermeldung in den Einstellungen, §5) |
| 48550673068 | `0d075c8` | alle Jobs bestanden (0.5.1 mit Korrektur der Speichermeldung): `backend` (220 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy), `e2e` (31 bestanden) |
| 50783502703 | `c49006c` | alle Jobs bestanden (0.5.7): `backend` (266 Tests, LDAP, Kerberos-Tickets vom Test-AD und ClamAV verpflichtend), `frontend`, `images` (Trivy, vollständige Images), `e2e` (42 bestanden, darunter 4 zum Karriereportal wie die Website) |
| 50026231030 | `9c81e3b` | alle Jobs bestanden (0.5.6): `backend` (261 Tests, LDAP, Kerberos-Tickets vom Test-AD und ClamAV verpflichtend), `frontend`, `images` (Trivy, vollständige Images), `e2e` (38 bestanden, darunter 2 zu 0.5.6) |
| 48842370883 | `b9686eb` | alle Jobs bestanden (0.5.5): `backend` (256 Tests, LDAP, Kerberos-Tickets vom Test-AD und ClamAV verpflichtend), `frontend`, `images` (Trivy, vollständige Images mit Systempaket-Aktualisierung und Kerberos-Bibliothek), `e2e` (36 bestanden, darunter 3 zu 0.5.5) |
| 48783865637 | `b378e0d` | alle Jobs bestanden (0.5.4): `backend` (232 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy), `e2e` (33 bestanden) |
| 48781103392 | `bee4ec3` | `backend` (232 Tests), `frontend`, `images` bestanden; `e2e` fehlgeschlagen (31 bestanden, 1 fehlgeschlagen, 1 nicht ausgeführt: doppelte Statuskarte, §5) |
| 48644889140 | `0249610` | alle Jobs bestanden (0.5.2): `backend` (232 Tests, LDAP und ClamAV verpflichtend), `frontend`, `images` (Trivy, mit Systempaket-Aktualisierung), `e2e` (33 bestanden, darunter 2 zum E-Mail-Eingang gegen den IMAP-Testserver) |

Der Lauf für die Umstellung auf das VAMIREO-Design (Kopfzeile, Seitennavigation, Profilbild) ist im Pull Request #3 sichtbar. Dieser Nachtrag zum Testreport selbst ändert keinen Code.

## 7. Korrektur zum Testreport 0.1.0

Der Report 0.1.0 gab für die CI an: „pytest mit Test-AD als Simulation“. Das war unzutreffend. Das Test-AD startete in der CI nicht (§5), die 19 LDAP-Integrationstests wurden dort übersprungen, und der Job war trotzdem grün. Die lokal ausgeführten Läufe für 0.1.0 (84 bestanden, davon 19 LDAP) sind davon nicht betroffen; sie liefen gegen ein funktionierendes Test-AD. Seit 0.2.0 führt die CI die LDAP-Tests verpflichtend aus.

## 8. Offene Punkte für die Abnahme

1. Reale Tests (Spalte „R ausstehend“) in der Testumgebung des Auftraggebers – Voraussetzung OE-24, OE-01 und OE-03.
2. AT-41: Test mit Screenreader (NVDA oder VoiceOver).
3. ClamAV: Signaturaktualisierung in der Zielumgebung (OE-13).
4. Datenschutzhinweise für das Portal: Der Text des Auftraggebers fehlt; das System zeigt bis dahin einen als „nicht freigegeben“ gekennzeichneten Entwurf (OE-09).
5. Impressum: Inhalt und verantwortliche Person durch den Auftraggeber; ohne veröffentlichtes Impressum zeigt das Portal keinen Impressums-Link (OE-37). Vor einem Echtbetrieb zwingend.
6. Editor: Test mit Screenreader und Einfügen aus Word/Outlook (TESTPLAN §6).
7. Fachliche Durchsicht von Oberfläche, Portal und Logo-Darstellung (AT-36/AT-37, OE-04).
8. Kalenderdateien: Import in Outlook/Exchange des Auftraggebers; Gesprächsdokumentation, Zusage und Einstellung im Browser (bisher nur API-Tests).
9. AT-31 vollständig mit Backup und Restore (Phase 6).
10. Aufbewahrungsfristen außer der Absage, Einwilligungstext für den Bewerberpool, Umfang der Datenauskunft und `DATENSCHUTZ.md` durch die Datenschutzbeauftragte prüfen (OE-08, OE-46, OE-48).
11. Tägliche Löschroutine: Auslösung um 02:17 Uhr im laufenden Betrieb beobachten (nicht automatisiert geprüft). Vor dem Update auf 0.5.0 die Löschübersicht beachten: Bereits beendete Verfahren erhalten ein Löschdatum.
12. E-Mail-Eingang: Abruf aus dem Kopano-Postfach des Auftraggebers mit fiktiver Test-E-Mail (Administrationshandbuch §20); Aufbewahrung im Ordner „VAMIREO-uebernommen“ und Hinweis auf die Datenschutzhinweise in der Eingangsbestätigung klären (OE-52).
13. Karriereportal: Verweise der Website, Portal-Logo und Bild der Seitennavigation in der Installation des Auftraggebers eintragen (Administrationshandbuch §6.1) und das Ergebnis mit der Website vergleichen; anschließend auf der Website auf das Portal verlinken.

## 9. Rückmeldungen des Auftraggebers aus der realen Umgebung

| Datum | Gegenstand | Rückmeldung | Einordnung |
|---|---|---|---|
| 10.12.2026 | LDAP/AD-Anbindung | „Die LDAP-Anbindung … funktioniert“ – in der Installation des Auftraggebers eingerichtet und in Betrieb | Anmeldung mit Domänen-Zugangsdaten (AT-18) gilt damit real als bestätigt. Kein Testprotokoll im Repository; einzelne Prüfkriterien (z. B. abgelaufenes Zertifikat AT-56, Revalidierung AT-51/AT-52, deaktiviertes AD-Konto AT-61) sind real nicht einzeln nachgewiesen und bleiben mit Simulation belegt. |
