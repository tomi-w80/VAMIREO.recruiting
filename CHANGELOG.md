# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.
Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [Semantic Versioning](https://semver.org/lang/de/). Vor 1.0.0 entspricht die Minor-Version der abgeschlossenen Entwicklungsphase (`0.<Phase>.<Korrektur>`).

## [Unveröffentlicht]

## [0.5.7] – 2026-12-21

Karriereportal wie die bisherige Stellenseite der Website (Wunsch vom 21.12.2026), damit es die Seite `stellenangebote.html` vollständig ersetzen kann (OE-51). **Nicht produktionsbereit.**

### Hinzugefügt

- **Rahmen wie auf der Website, frei pflegbar** unter sys → Einstellungen → Karriereportal, eine Zeile je Verweis im Format „Bezeichnung | Adresse“:
  - Verweis „Startseite“ links im hellblauen Band und bis zu 6 Verweise rechts im Band (z. B. Aktuelles, Veranstaltungen, Dienstleistungen).
  - Linke Seitennavigation mit Überschrift (z. B. „Das sind wir“), bis zu 15 Verweisen und bis zu 3 hervorgehobenen Kästen (z. B. „Ansprechpartner“). Ein Verweis auf das Portal selbst wird als aktuelle Seite markiert.
  - Bis zu 10 Verweise in der Fußzeile, wahlweise mit Symbol (Fragezeichen, Telefon, Auto, Fahne, Dokument, Info, Paragraf, Brief, Haus); Impressum und Datenschutz des Portals stehen immer dahinter.
  - Leere Bereiche werden nicht angezeigt; zulässig sind nur Adressen mit `https://`, `http://`, `/` oder `mailto:`.
- **Bild über der Seitennavigation** (sys → Organisation), z. B. das Symbol aus der Seitennavigation der Website.
- **Suche im grünen Kasten des Bands:** filtert die Stellen sofort (auch nach Arbeitsort); die gefilterte Übersicht hat eine eigene Adresse (`/karriere/?q=…`).
- Schriften „Roboto Condensed“ und „Anton“ werden lokal mit der Anwendung ausgeliefert (SIL Open Font License), ohne Abruf aus dem Internet.

### Geändert

- **Einleitungstext über die ganze Breite** des Inhaltsbereichs statt etwa der Hälfte.
- Seite 1024 Pixel breit und mittig, Abstände, Schriftgrößen, Leisten und Fußzeile (grüne Linie, braunes Band, grüne Leiste mit ©) wie auf der Website.
- Stellenleisten zeigen nur noch den Titel (wie auf der Website); Ort, Umfang und weitere Eckdaten stehen beim Aufklappen.
- Anschrift und Kontakt der Gesellschaft im Kopf lassen sich abschalten (Einstellung „Name, Anschrift und Kontakt … im Kopf anzeigen“), wenn das Logo den Namen schon enthält.
- Die bisherige Suche mit Ortsfilter über der Stellenliste entfällt; sie ist durch die Suche im Band ersetzt.

### Hinweise zum Update

- Keine Datenbankmigration. Ohne neue Einstellungen sieht das Portal bis auf Schrift, Breite und Suche aus wie in 0.5.6; Name und Anschrift im Kopf bleiben eingeschaltet.
- Vorschlag für die Einträge Ihrer Website: Administrationshandbuch §6.1.

## [0.5.6] – 2026-12-17

Bundesfreiwilligendienst und Signaturen der Ansprechpartner (Wünsche vom 17.12.2026, OE-55). **Nicht produktionsbereit.** E-Mail-Versand nur gegen einen lokalen Testserver geprüft (Simulation).

### Hinzugefügt

- **Rubrik „Bundesfreiwilligendienst“:** Die Personalabteilung ordnet eine Bewerbung in der Akte („Angaben korrigieren“ → Rubrik) oder bei der manuellen Erfassung dem Bundesfreiwilligendienst zu. Die Rubrik steht als Kennzeichen in Akte und Bewerbungsliste; die Liste lässt sich danach filtern (auch „Ohne Rubrik“). Im Karriereportal gibt es keine eigene Rubrik, und die Anwendung ordnet nichts automatisch zu.
- **Hinweis auf die externe Stelle:** Neue E-Mail-Vorlage „Bundesfreiwilligendienst: Hinweis auf die externe Stelle“. Sie wird bei Bewerbungen der Rubrik in der Akte über „Nachricht senden“ angeboten, ist vor dem Versand bearbeitbar und ändert den Status nicht. Die Kontaktdaten der externen Stelle(n) tragen Sie einmal in sys → E-Mail-Vorlagen ein; solange der Platzhalter im Text steht, wird die Nachricht nicht versendet.
- **Signaturen der Ansprechpartner:** Neue Seite Stellen → Signaturen (Recht „Signaturen der Ansprechpartner pflegen“, Standardrolle Personalabteilung). Wird bei einer Stelle der Ansprechpartner gewählt, setzt die Anwendung seine Signatur in „Öffentlich angezeigter Kontakt“ ein; der Text bleibt änderbar.

### Geändert

- „Öffentlich angezeigter Kontakt“ einer Stelle fasst jetzt bis zu 1.000 statt 300 Zeichen.
- Gespeicherte Filter der Bewerbungsliste können die Rubrik enthalten.

### Hinweise zum Update

- Neue Spalten `applications.rubric`, `users.contact_signature` und längeres `job_postings.contact_display` (Migration 0010); das neue Recht erhält die Standardrolle Personalabteilung automatisch.
- **Vor der ersten Nutzung** die Vorlage „Bundesfreiwilligendienst: Hinweis auf die externe Stelle“ in sys → E-Mail-Vorlagen mit den Kontaktdaten der externen Stelle(n) vervollständigen.

## [0.5.5] – 2026-12-11

Grundausstattung nach dem Dokument „Technische Anforderungen VAMIREO“ (Repository VAMIREO.sys, Fassung 1.2) und Windows-Anmeldung für die Terminalserver. **Nicht produktionsbereit.** Die Windows-Anmeldung ist nur gegen das Samba-Test-AD als Kerberos-Server geprüft (Simulation), nicht gegen Ihr Active Directory und nicht mit einem Windows-Browser.

### Hinzugefügt

- **Windows-Anmeldung (Single Sign-on):** Auf den Terminalservern und auf Domänen-PCs meldet der Browser die Person mit ihrer Windows-Anmeldung an (Kerberos/SPNEGO), ohne Eingabe von Benutzername und Passwort. Einrichtung unter sys → LDAP/Active Directory → „Windows-Anmeldung“; Voraussetzung sind ein Dienstkonto mit SPN `HTTP/<Hostname>` und eine Keytab-Datei (Administrationshandbuch §5.1). Ohne Einrichtung bleibt die Funktion unsichtbar.
  - Es gelten dieselben Regeln wie bei der Anmeldung mit Passwort: Mitgliedschaft in der Zugangsgruppe, Sperre im AD, regelmäßige Nachprüfung der Sitzung.
  - Nur Kerberos mit AES; NTLM wird abgelehnt. Wiederverwendete Tickets werden erkannt.
  - Nach dem Abmelden wird nicht sofort wieder automatisch angemeldet; die Schaltfläche „Mit Windows-Anmeldung anmelden“ steht auf der Anmeldeseite.
- **Als App installieren:** VAMIREO.recruiting lässt sich auf Computer, Smartphone und Tablet als App installieren (Benutzermenü → „Als App installieren“; auf iPhone und iPad über „Teilen“ → „Zum Home-Bildschirm“). Ohne Verbindung erscheint eine Hinweisseite; Bewerberdaten werden nie auf dem Gerät gespeichert. Bei einer neuen Version erscheint ein Hinweis mit „Neu laden“.
- **Handbuch durchsuchbar:** Suchfeld über beide Handbücher mit hervorgehobenen Treffern und Sprung zum Abschnitt.
- **Handbuch druckbar:** Schaltfläche „Drucken“; gedruckt wird nur der Text mit Versionsnummer, auch als PDF.

### Geändert

- **Administration nur mit lokalen Konten:** Systemrechte (Bereich sys) wirken nur noch für lokale Konten. Einem AD-Konto lassen sich keine Rollen mit Systemrechten mehr zuweisen; bestehende Zuweisungen bleiben sichtbar, wirken aber nicht und sind in der Benutzerverwaltung markiert. So bleibt die Administration auch bei Ausfall des AD möglich.
- **Zwei-Faktor-Anmeldung für Administration immer an:** Die Einstellung „Zwei-Faktor-Pflicht für Systemrechte“ ist nicht mehr abschaltbar; Konten mit Systemrechten können ihre Zwei-Faktor-Anmeldung nicht entfernen (OE-11 entschieden).
- **Logos unter sys → Organisation:** Logo der Anwendung und Logo des Karriereportals werden jetzt unter sys → Organisation hochgeladen statt unter sys → Einstellungen.
- **Lizenz:** GNU GPL v3 für alle VAMIREO-Anwendungen bestätigt (OE-29 entschieden).

### Hinweise zum Update

- **Vor dem Update** `scripts/generate-secrets.sh` erneut ausführen: Es legt die (zunächst leere) Datei `secrets/kerberos.keytab` an. Ohne diese Datei startet `docker compose` nicht. Vorhandene Geheimnisse bleiben unverändert.
- Haben bisher AD-Konten Systemrechte genutzt, vor dem Update ein lokales Administrationskonto mit Zwei-Faktor-Anmeldung einrichten.
- Neue Datenbanktabelle `kerberos_replay` (Migration 0009), wird beim Start automatisch angelegt.

## [0.5.4] – 2026-12-11

Korrektur zu 0.5.3. **Nicht produktionsbereit.**

### Behoben

- sys → E-Mail-Eingang (Postfach): Die Statuskarte wurde nach dem Speichern doppelt angezeigt, weil Statuskarte und Formular intern dieselbe Kennung trugen (in 0.5.3 eingeführt; die Funktionen selbst waren nicht betroffen).

## [0.5.3] – 2026-12-11

Korrektur zu 0.5.2 aus der Einrichtung des E-Mail-Eingangs beim Auftraggeber (Kopano). **Nicht produktionsbereit.**

### Behoben

- sys → E-Mail-Eingang (Postfach): Nach dem Speichern blieb das Ergebnis eines früheren Verbindungstests stehen (z. B. „Verbindung abgelehnt“ mit alten Einstellungen). Die Statuskarte wird jetzt nach jedem Speichern zurückgesetzt.
- Jeder automatische Abruf erhöhte die Versionsnummer der Postfach-Einstellungen. Wer die Maske länger als einen Abrufzyklus geöffnet hatte, erhielt beim Speichern einen Versionskonflikt. Der Abrufstatus wird jetzt ohne Versionswechsel gespeichert.

### Dokumentation

- Administrationshandbuch §20: Hinweise zu Kopano (Zertifikat des Gateways, STARTTLS nicht angeboten → IMAPS auf Port 993, Freischaltung von IMAP für das Konto).

## [0.5.2] – 2026-12-10

Korrektur zu Phase 5: E-Mail-Eingang aus dem Bewerbungspostfach. **Nicht produktionsbereit.** Der IMAP-Abruf ist nur gegen einen simulierten IMAP-Server geprüft, nicht gegen Kopano; siehe `docs/TESTREPORT.md`.

### Hinzugefügt

- **E-Mail-Eingang:** Die Anwendung holt E-Mails aus dem Bewerbungspostfach (z. B. `bewerbung@meine-lebenshilfe.de`) alle 2 Minuten per IMAP ab (IMAPS oder STARTTLS, Zertifikatsprüfung nicht abschaltbar). Bewerbungen werden **nicht** automatisch angelegt.
- **Arbeitsbereich → E-Mail-Eingang** (neues Recht `application.mail_intake`, ab Werk Personalabteilung): Nachrichten mit Text und Anhängen sichten und
  - **als neue Bewerbung übernehmen** – die manuelle Erfassung ist mit Herkunft „E-Mail“, Eingangszeitpunkt, Name, E-Mail-Adresse, Nachrichtentext und ggf. der genannten Stelle vorbelegt; Anhänge werden ausgewählt und als Unterlagen übernommen,
  - **einer bestehenden Bewerbung zuordnen** (nachgereichte Unterlagen; Vorschläge nach Absenderadresse und Bewerbungsnummer),
  - **verwerfen** (keine Bewerbung, Spam, doppelt) und innerhalb von 30 Tagen zurückholen.
- Hinweis auf der Startseite, wenn Nachrichten auf Bearbeitung warten.
- **sys → Bewerbungseingang → E-Mail-Eingang (Postfach)** (neues Recht `system.mail_intake.manage`, ab Werk Administrator): Server, Zugang, Ordner, Verhalten nach dem Abruf (verschieben nach „VAMIREO-uebernommen“ oder löschen), Verbindungstest, sofortiger Abruf, Status des letzten Abrufs. Die Administration sieht keine Nachrichten.
- Anhänge durchlaufen dieselben Prüfungen wie Uploads (Dateityp, Größe, Virenprüfung); nicht zulässige Anhänge werden nicht gespeichert, sondern mit Grund angezeigt.
- Tägliche Bereinigung um 02:47 Uhr: verworfene Nachrichten und Vermerke übernommener Nachrichten werden nach 30 Tagen gelöscht.
- Migration `20261213_0008` (Tabellen `imap_config`, `inbound_mails`; Rechte für die bestehenden Rollen Personalabteilung und Administrator).
- Teststack: simulierter IMAP-Server `test-imap` (nur Python-Standardbibliothek, fiktive Testnachrichten).

## [0.5.1] – 2026-12-10

Korrektur zu Phase 5: Karriereportal im Stil der Website der Gesellschaft. **Nicht produktionsbereit.**

### Geändert

- **Karriereportal im Stil der bisherigen Stellenseite** (Vorlage: `lebenshilfe-hz-qlb.de/stellenangebote.html`): weißer Kopf mit Logo, hellblaues Navigationsband (Stellenangebote, Initiativbewerbung), warmgrauer Inhaltsbereich, Überschrift „Unsere Stellenangebote“, Fußzeile in Erdbraun und Grün mit Impressum und Datenschutz.
- **Stellen als aufklappbare Leisten** statt Karten. Ein Klick (oder Enter/Leertaste) klappt die Stelle auf und zeigt Eckdaten, Aufgaben, Profil, Ansprechpartner, „Jetzt bewerben“ und einen Link zur Stellenanzeige als eigene Seite. Die Anzeige wird erst beim Aufklappen geladen. Suche und Ortsfilter erscheinen ab zwei Stellen.
- Letzte Leiste: **„Hinweise zum Datenschutz in Bezug auf Ihre Bewerbungsunterlagen“** mit dem veröffentlichten Datenschutzhinweis des Portals.
- Farben der Website wurden übernommen, wo sie lesbar sind; zu helle Töne sind für WCAG 2.2 AA leicht abgedunkelt (Leisten `#1a73ab` statt `#1f82c0`, Fußzeile `#6f6460` statt `#877a75`, Links `#165a8a`). Schrift „Roboto Condensed“ nur, wenn sie auf dem Gerät installiert ist; es werden keine Webfonts, Bilder oder Skripte der Website geladen.

### Hinzugefügt

- **sys → Einstellungen → Karriereportal:** Überschrift der Stellenübersicht, Einleitung (mit Editor formatierbar) und Farbe der Stellenleisten. Zu helle Farben werden mit Hinweis abgelehnt (Kontrast mit weißer Schrift mindestens 4,5 : 1).
- **Logo des Karriereportals:** eigenes Logo nur für das Portal (z. B. das Logo der Gesellschaft); die Anwendung behält ihr Logo (OE-04). Hochladen und Entfernen werden protokolliert.

### Behoben

- sys → Einstellungen: Die Meldung „Gespeichert. Die Einstellungen gelten ab sofort.“ verschwand sofort wieder, weil das Formular nach dem Speichern mit der neuen Version neu aufgebaut wurde. Sie bleibt jetzt stehen, bis wieder etwas geändert wird.

## [0.5.0] – 2026-12-10

Phase 5: Weitere Funktionen. **Nicht produktionsbereit.** E-Mail-Nachweise als Simulation (SMTP-Testserver, Mailpit); siehe `docs/TESTREPORT.md`.

### Hinzugefügt

- **Löschkonzept:** Löschdatum je Bewerbung, berechnet beim Abschluss nach der Aufbewahrungsregel (Absage 6 Monate – vom Auftraggeber bestätigt –, Rückzug und Abschluss 6 Monate, Einstellung 3 Monate nach Eintritt). Tägliche Löschroutine um 02:17 Uhr löscht Akte, Unterlagen, Notizen, Nachrichten und Termine vollständig; es bleiben ein Löschnachweis ohne Personendaten und anonymisierte Kennzahlen.
- **Löschsperren** mit Grund und Prüfdatum (Aufgabe bei Fälligkeit), **Einschränkung der Verarbeitung**, **Datenauskunft** als ZIP und **vorzeitige Löschung** mit Bestätigung durch die Bewerbungsnummer – im neuen Bereich „Datenschutz und Löschung“ der Akte.
- **Löschübersicht:** anstehende Löschungen und Löschnachweise; der Datenschutzbereich lässt sich dort auch ohne Akteneinsicht öffnen.
- **Bewerberpool:** Einwilligung per persönlichem Link (Portalseite mit Einwilligen, Ablehnen und Widerruf) oder Erfassung einer anderweitig erteilten Einwilligung; Aufnahme mit Schlagworten, Zuordnung zu Stellen, Suche; Ende bei Widerruf oder Ablauf (12 Monate). Neue E-Mail-Vorlage „Bitte um Einwilligung in den Bewerberpool“.
- **Beteiligung und Freigaben:** Regeln je Rolle und Organisationseinheit (sys → Datenschutz → Beteiligung und Freigaben); Anfragen beim Beginn der Entscheidungsfindung; erforderliche Freigaben vor der Zusage; Geltungsbereich „Beteiligung“ für Rollenzuweisungen freigeschaltet (Zugriff nur bei offener Anfrage).
- **Auswertungen:** Kennzahlen, Bearbeitungsdauern, Eingang je Monat und Verteilungen nach Einrichtung, Fachbereich, Stelle, Herkunft und Status; Filter; jede Grafik mit Tabelle; Export als CSV und Excel; Schutz kleiner Gruppen (Werte unter 5 werden nicht ausgewiesen).
- **sys → Aufbewahrung und Löschung:** Fristen je Abschlussart pflegen.
- **Audit-Protokoll:** Filter nach Zeitraum und CSV-Export (eigenes Recht); Befehl `purge-audit-log` für die Aufbewahrung (Standard 24 Monate).
- Einstellungen „Mindestgruppengröße in Auswertungen“ und „Aufbewahrung des Audit-Protokolls“.
- Löschjournal im eigenen Volume `deletion_journal`; Befehle `reapply-deletions` und `run-retention`.
- `docs/DATENSCHUTZ.md` (Entwurf zur Prüfung durch die Datenschutzbeauftragte).
- Migration `20261212_0007`.

### Geändert

- Beim Update erhalten bereits beendete Verfahren ein Löschdatum. Liegt es in der Vergangenheit, löscht die nächste tägliche Routine diese Bewerbungen – bei Bedarf vorher eine Löschsperre anlegen.
- Bei eingeschränkter Verarbeitung sind Statuswechsel, Notizen, Bewertungen, Uploads und Versand gesperrt.
- Endet ein Verfahren, werden offene Beteiligungsanfragen zurückgezogen.

## [0.4.0] – 2026-12-10

Phase 4: Kommunikation. **Nicht produktionsbereit.** E-Mail-Nachweise als Simulation (SMTP-Testserver, Mailpit); die LDAP-Anbindung hat der Auftraggeber in seiner Umgebung bestätigt (siehe `docs/TESTREPORT.md`).

### Hinzugefügt

- **Vorstellungsgespräche:** Termin mit Beginn, Dauer, Ort, optionalem Videolink (nur https), Ansprechperson und internen Teilnehmenden (mit Profilbild). Die Akte zeigt alle Gespräche mit Status, Teilnehmenden, Ergebnis und Notiz.
- **Kalenderdatei:** Einladung, Terminverschiebung und Terminabsage enthalten eine Kalenderdatei (`termin.ics`) mit gleichbleibender Kennung und steigender Versionsnummer; Kalenderprogramme aktualisieren den Termin daher, statt einen zweiten anzulegen. Interne Teilnehmende erhalten eine eigene Kalenderdatei ohne Namen der Bewerberin bzw. des Bewerbers.
- **Termin verschieben** (Akte → Gespräche) mit bearbeitbarer Vorschau; wer nicht mehr teilnimmt, erhält eine Absage des Termins.
- **Neue Schritte im Ablauf:** Gespräch dokumentieren (Ergebnis positiv, offen oder negativ, Notiz), Termin absagen (zurück in die Prüfung), Entscheidungsfindung beginnen, zu einem weiteren Gespräch einladen, Zusage versenden (mit optionalem Eintrittsdatum), Einstellung erfassen. Zusage und weitere Einladung gelten erst nach Übergabe an den Mailserver.
- Nach einem dokumentierten Gespräch entsteht die Aufgabe „Abschließende Entscheidung nach dem Gespräch“ für die Personalabteilung (Frist unter sys → Fristen und Eskalation).
- **Kommunikationsverlauf:** Text jeder E-Mail aufklappbar, Absender (Person oder System), Kennzeichnung „mit Kalenderdatei“; bereits versendete E-Mails lassen sich als Kopie **erneut senden**; neue **Einzelnachricht** (Zwischenbescheid) mit bearbeitbarer Vorschau, ohne Statuswechsel.
- **E-Mail-Vorlagen:** Vorschau mit fiktiven Beispieldaten vor dem Speichern; neue Vorlagen Terminverschiebung, Terminabsage, Zusage, interne Zuweisung und interner Gesprächstermin; neue Platzhalter `{{gespraechsdatum}}`, `{{gespraechsort}}`, `{{videolink}}`, `{{eintrittsdatum}}`.
- **E-Mail bei neuer Zuständigkeit:** Wer in der Personalabteilung neu für eine Bewerbung zuständig wird, erhält einen Hinweis in der Anwendung und eine E-Mail mit Link (ohne Bewerberdaten). Für die Weiterleitung an Fachbereiche gab es das bereits.
- **Übersicht:** Kennzahl „Gespräche in den nächsten 7 Tagen“; der Kalender zeigt geplante Gespräche mit Uhrzeit.
- sys → Einstellungen weist darauf hin, wenn die öffentliche Adresse fehlt und deshalb keine internen E-Mails mit Link versendet werden.
- Migration `20261211_0006`.

### Geändert

- Wird eine Bewerbung zurückgezogen oder abgeschlossen, werden geplante Gespräche abgesagt und interne Teilnehmende informiert.
- Beim Erneut-Versuchen fehlgeschlagener E-Mails heißt die Schaltfläche jetzt „Erneut versuchen“; „Erneut senden“ steht für eine Kopie einer bereits versendeten E-Mail.

## [0.3.1] – 2026-12-10

Korrekturversion zu Phase 3 mit Ergänzungen des Auftraggebers. **Nicht produktionsbereit.** E-Mail- und LDAP-Nachweise weiterhin als Simulation (siehe `docs/TESTREPORT.md`).

### Hinzugefügt

- **Software-Info** (sys → Info): aktuelle Version, Projektstatus aus dem Entwicklungsplan und alle Änderungen je Version aus diesem Changelog. Für alle angemeldeten Personen sichtbar.
- **Handbuch** (sys → Info): Benutzer- und Administrationshandbuch mit Inhaltsverzeichnis, beim Build aus `docs/BENUTZERHANDBUCH.md` und `docs/ADMINISTRATION.md` erzeugt. Das Handbuch wird mit jeder Änderung fortgeschrieben (Regel in `CLAUDE.md`).
- **Editor für formatierten Text (WYSIWYG)** für Stellentexte (Aufgaben und Beschreibung, Anforderungen), die persönliche Nachricht bei der manuellen Erfassung, Datenschutzhinweise und Impressum: Überschriften, fett, kursiv, unterstrichen, Aufzählungen, nummerierte Listen, Zitate, Links. Der Server übernimmt nur diese Formate (Positivliste, Bibliothek `nh3`); Skripte, Stile, Bilder und eingebettete Inhalte werden entfernt.
- **Impressum** des Karriereportals, frei pflegbar und versioniert wie die Datenschutzhinweise (sys → Datenschutz und Impressum, Recht `config.privacy_notices.manage`).
- **Karriereportal:** Fußzeile mit Links „Impressum“ und „Datenschutz“ auf jeder Seite; eigene Seiten `/karriere/impressum` und `/karriere/datenschutz`.
- **Firmenkopf im Karriereportal:** Name, Anschrift und Kontakt der Gesellschaft aus der Organisation. Organisationseinheiten haben dafür die neuen Felder Straße, PLZ, Ort, Telefon, E-Mail und Internetseite; welche Gesellschaft angezeigt wird, steht unter sys → Einstellungen → Karriereportal (ohne Auswahl die erste aktive Gesellschaft).
- **Update-Mitteilungen per E-Mail:** Nach jedem Update erhalten alle aktiven Mitarbeitenden mit E-Mail-Adresse einmal je Version eine E-Mail mit den Änderungen aus diesem Changelog. Übersprungene Versionen werden zusammengefasst. Abschaltbar und mit Versandstand unter sys → Einstellungen → Update-Mitteilungen; versendet wird erst, wenn der E-Mail-Versand aktiv ist.
- Migration `20261210_0005`.
- Tests: 17 API-/Unit-Tests (Bereinigung, Impressum, Firmenkopf, Update-Mitteilungen), 2 Frontend-Unit-Tests, 4 Browser-Tests mit axe.

### Geändert

- Der Bereich **„sys“** ist jetzt für alle angemeldeten Personen sichtbar. Wer keine Verwaltungsrechte hat, sieht dort nur die Gruppe „Info“ (Software-Info, Handbuch).
- „Datenschutzhinweise“ in sys heißt jetzt **„Datenschutz und Impressum“**.
- Vorhandene Stellentexte und Motivationstexte werden bei der Migration in gleichwertiges, maskiertes HTML umgewandelt. Bereits veröffentlichte Datenschutzfassungen bleiben unverändert gespeichert (Nachweis je Bewerbung) und werden erst bei der Anzeige umgewandelt.
- Bewerbende geben die persönliche Nachricht im Portal weiterhin als reinen Text ein; sie wird maskiert gespeichert.
- Greift die Anfragebremse des Proxys (z. B. zu viele Anmeldeversuche in kurzer Zeit), erscheint jetzt „Zu viele Anfragen in kurzer Zeit …“ statt „Die Aktion ist fehlgeschlagen.“
- Breite Tabellen im Handbuch sind per Tastatur erreichbar und scrollbar.

### Nicht geändert (bewusst)

- E-Mail-Vorlagen bleiben reiner Text, weil E-Mails als Text versendet werden. Kurze interne Felder (Notizen, Begründungen, Hinweise in Dialogen) bleiben einfache Textfelder.

## [0.3.0] – 2026-12-10

Phase 3: Bewerbungsworkflow. **Nicht produktionsbereit.** E-Mail- und LDAP-Nachweise wurden als Simulation erbracht (Mailpit, SMTP-Testserver, Samba-Testcontainer); die realen Tests und die Abnahme durch den Auftraggeber stehen aus (siehe `docs/TESTREPORT.md`).

### Hinzugefügt

- **Statusabläufe** nach `docs/WORKFLOW_STATUSMATRIX.md`: Übergänge T02–T16 und T23–T27 ausschließlich über `app/workflow`, mit Statusverlauf, Begründungen, Audit und optimistischer Sperre (Konflikt mit Hinweis auf den neuen Status).
- **Bewerberakte:** Aktionen nur für zulässige und berechtigte Schritte; Korrektur von Stammdaten, Zuständigkeit und Frist mit Pflichtbegründung (Protokoll ohne Inhalte); Nachreichen von Unterlagen mit Virenprüfung; Dublettenhinweis ohne Zusammenführung; interne Notizen mit Sichtbarkeit; freiwillige Bewertungen (Skala 1–5, keine Gesamtpunktzahl).
- **Prüfung durch die Personalabteilung:** Prüfung beginnen, Unterlagen anfordern (E-Mail mit Rückmeldefrist und Aufgabe), Zurückstellen mit Wiedervorlage, Wieder aufnehmen, Rückzug, administrativer Abschluss, optional „Absage anderweitig mitgeteilt“.
- **Weiterleitung** an Organisationseinheiten und Personen mit Rückmeldefrist und Hinweis; Aufgabe „Zur Sichtung“, Benachrichtigung und interne E-Mail mit Link; Entzug mit sofortigem Zugriffsverlust; Rückholung in die Prüfung (T27, OE-33).
- **Entscheidungen im Fachbereich:** Einladung, Ablehnung, Vertagung gleichrangig und ohne Vorauswahl; Aggregationsregel für mehrere Fachbereiche mit Klärungsaufgabe statt automatischer Ablehnung; Direktversand nur mit Recht und bei einheitlicher Entscheidung.
- **Freigabe und Versand:** Einladung und Absage mit bearbeitbarer Vorschau und Warnhinweis bei übernommenen internen Texten. Der Zielstatus wird erst nach der Übergabe an den Mailserver gesetzt; Fehlschlag behält den Status, Abbruch ist möglich.
- **Wiedervorlagen, Fristen und Eskalation:** stündlicher, idempotenter Job; Fristen in Werktagen mit Feiertagskalender (Sachsen-Anhalt 2025–2035 vorbelegt); drei Eskalationsstufen je Aufgabenart konfigurierbar.
- **Übersicht:** Kennzahlen auf der Startseite (aktive und neue Bewerbungen, veröffentlichte Stellen, eigene Zuweisungen, offene und überfällige Aufgaben, fällige Wiedervorlagen, fehlgeschlagene E-Mails, Status), Bewerbungsliste mit Filtern und gespeicherten Filtern, **Tafel** (Ziehen oder per Tastatur über „Status ändern“), **Kalender** für Wiedervorlagen und Fristen.
- **Profilbilder** der Zuständigen in Akte, Weiterleitung, Entscheidungen, Notizen und Wiedervorlagen (OE-32).
- **sys:** Feiertage, Fristen und Eskalation; Einstellungen für „Absage anderweitig mitgeteilt“ und Bewertungskriterien.
- E-Mail-Vorlagen Unterlagenanforderung, Einladung, Absage, Zwischenbescheid, interne Weiterleitung, Erinnerung und Eskalation.
- Migration `20261210_0004`.
- Tests: 32 API-Tests zum Ablauf (u. a. alle unzulässigen Status/Übergangs-Paare), 4 Browser-Tests mit axe.

### Geändert

- Werktagsfristen berücksichtigen jetzt Feiertage (auch die Bearbeitungsfrist neuer Bewerbungen).
- Bewerbungsliste zeigt Name (nur bei lesbaren Akten), Zuständigkeit und laufende Versände; Filter „Nur meine“ umfasst Zuweisungen.

### Offene Entscheidungen

- Neu als Vorschlag: OE-33 (Rückholung aus dem Fachbereich), OE-34 (Bewertungskriterien), OE-35 (Sichtbarkeit von Notizen), OE-36 (kein automatischer Statuswechsel beim Nachreichen).

### Noch nicht enthalten

- Gesprächstermine, Gesprächsergebnis, Zusage und Einstellung (T17–T22), ICS-Dateien, übrige Vorlagen und Kommunikationshistorie (Phase 4).
- Aufbewahrungsfristen und Löschdatum (Phase 5).

## [0.2.0] – 2026-12-09

Phase 2: Bewerbungseingang. **Nicht produktionsbereit.** E-Mail- und LDAP-Nachweise wurden als Simulation erbracht (Mailpit, SMTP-Testserver, Samba-Testcontainer); die realen Tests und die Abnahme durch den Auftraggeber stehen aus (siehe `docs/TESTREPORT.md`).

### Hinzugefügt

- **Stellen:**
  - Anlegen, Bearbeiten, Duplizieren; Status Entwurf, Geplant, Veröffentlicht, Deaktiviert, Abgelaufen, Archiviert.
  - Zeitgesteuerte Veröffentlichung, automatischer Ablauf nach der Bewerbungsfrist und Deaktivierung zum Veröffentlichungsende.
  - Öffentlicher Link und QR-Code (SVG) je Stelle; Stellennummern `ST-JJJJ-NNNN`.
- **Bewerberportal** unter `/karriere/`:
  - Stellenliste mit Suche und Ortsfilter, Stellenseite, Bewerbungsformular, Initiativbewerbung (abschaltbar, standardmäßig aus).
  - Mobil bedienbar; Barrierefreiheit nach WCAG 2.2 AA automatisiert mit axe geprüft, Bedienung vollständig per Tastatur.
  - Fehlerübersicht mit Sprungmarken; Bestätigungsseite mit Bewerbungsnummer `BW-JJJJ-NNNNNN`.
  - Spam-Schutz ohne externe Dienste: verstecktes Feld, signiertes Formular-Token mit Mindestausfüllzeit, Anfragebegrenzung im Proxy.
  - Schutz vor Doppelabsendung über einen Absendeschlüssel.
- **Unterlagen:**
  - Upload mit Prüfung des Dateityps am Inhalt (PDF, DOCX, JPEG, PNG), Grenzen für Dateigröße, Gesamtgröße und Anzahl.
  - Virenprüfung mit ClamAV (neuer Container), Quarantäne, Abruf nur geprüfter Dateien mit Recht und Audit-Eintrag.
  - Automatische Bereinigung nicht abgesendeter Uploads.
- **E-Mail:**
  - SMTP-Konfiguration in der Oberfläche mit STARTTLS, TLS oder ausdrücklich bestätigtem internem Relay, eigener CA, verschlüsselt gespeichertem Passwort und Testversand.
  - Transaktionale Outbox mit gestaffelten Wiederholungen; fehlgeschlagene Nachrichten sichtbar und erneut einreihbar.
  - Bearbeitbare, versionierte Vorlagen: Eingangsbestätigung, Eingangsbestätigung Initiativbewerbung, interne Eingangsbenachrichtigung.
- **Eingang (Übergang T01 in `app/workflow`):** Nummer, Status „Neu eingegangen“, Statushistorie, Aufgabe „Eingang prüfen“ mit Frist in Werktagen, Benachrichtigung der zuständigen Personalabteilung, Audit-Eintrag – alles in einer Transaktion.
- **Manuelle Erfassung** mit Herkunft, Eingangsdatum, Uploads und wählbarer Eingangsbestätigung; E-Mail-Adresse optional.
- **Arbeitsbereich:** Bewerbungsliste mit Suche und Fristmarkierung, Bewerbungsdetail mit Unterlagen, E-Mails und Statusverlauf; Aufgaben und Benachrichtigungen auf der Startseite.
- **Konfiguration:** Zusatzfelder des Bewerbungsformulars, versionierte Datenschutzhinweise für Portal und manuelle Erfassung (mit Kennzeichnung als nicht freigegebener Entwurf), neue Einstellungen für öffentliche Adresse, Uploads, Initiativbewerbungen und Bearbeitungsfrist.
- **Tests und Betrieb:**
  - E2E-Job in der CI mit vollständigem Compose-Stack, Test-AD und Mailpit; LDAP-Anmeldung im Browser.
  - Test für abgelaufene LDAP-Serverzertifikate (AT-56).
  - Skript `scripts/check-parallel.sh` für den Parallelbetrieb neben anderen Projekten (AT-35).
- **Oberfläche im VAMIREO-Design** (angelehnt an VAMIREO.erp):
  - Dunkle Kopfzeile mit Logo, Unternehmensname, Benachrichtigungsglocke mit Zähler, Zahnrad für die Benutzereinstellungen sowie Profilbild und Name mit Benutzermenü (Benutzereinstellungen, Design, Abmelden).
  - Petrolfarbene Seitennavigation mit Anwendungsumschalter („recruiting“, „sys“), Symbolen und aufklappbaren Gruppen; die Gruppe der aktuellen Seite ist aufgeklappt.
  - Verwaltung und Konfiguration im eigenen Bereich „sys“ (Benutzer und Rechte, Bewerbungseingang, System).
  - Optionale Links zu VAMIREO.doku, VAMIREO.erp und VAMIREO.project (Einstellungen; leer = ausgeblendet).
  - Seite „Benutzereinstellungen“ mit freiwilligem Profilbild (nur eigener Upload; in 0.2.0 in der eigenen Kopfzeile sichtbar, Anzeige für andere bei Zuständigkeiten folgt mit Phase 3, OE-32) und Wahl des Farbschemas.
  - Auf Smartphones einklappbare Navigation.
- **Dokumentation:** `docs/BENUTZERHANDBUCH.md`; Installation, Administration, Architektur, Datenmodell, Testplan und Testreport fortgeschrieben.

### Geändert

- Stellenbeschreibungen sind reiner Text statt Markdown (keine HTML-Verarbeitung, siehe `docs/ARCHITEKTUR.md` §16.6).
- `/` leitet auf das Bewerberportal `/karriere/` weiter; die interne Oberfläche bleibt unter `/app/`.
- Designwechsel und Abmelden liegen im Benutzermenü der Kopfzeile; der Menüpunkt zeigt seine Funktion als sichtbaren Text („Helles Design“ / „Dunkles Design“).
- Dunkles Farbschema an das VAMIREO-Anthrazit angeglichen.
- Sichtbarer Fokus auch in Datumsfeldern; Links in Fehlermeldungen kontrastreicher; Mindestgröße für Listenlinks.

### Behoben

- CI: Das Test-AD startete wegen fremder Dateirechte am TLS-Schlüssel nicht, die LDAP-Integrationstests wurden dadurch übersprungen. LDAP- und ClamAV-Tests sind in der CI jetzt Pflicht. Der Testreport 0.1.0 wird dazu in `docs/TESTREPORT.md` §7 korrigiert.
- Volume für Unterlagen war für den Anwendungsbenutzer nicht beschreibbar.
- Vorlagen an Bewerbende konnten den internen Platzhalter `{{link}}` enthalten (wurde leer ersetzt); er wird jetzt beim Speichern abgewiesen.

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
- **CI-Workflow:** Lint, Typprüfung, Tests, Build, `pip-audit`, `npm audit` und Trivy; auf GitHub vollständig bestanden.
- **Dokumentation:** `INSTALLATION.md`, `ADMINISTRATION.md`, `TESTPLAN.md`, `TESTREPORT.md`.

### Sicherheit

- Gefunden und behoben: Ein TOTP-Code war innerhalb seines Zeitfensters mehrfach verwendbar.
- Gefunden und behoben: Der Revalidierungsjob für LDAP-Sitzungen brach wegen einer ungültigen Zeilensperre ab.
- Container-Images aktualisieren beim Build die Systempakete des Basis-Images (Trivy fand 9 hohe Schwachstellen in Debian-Paketen).
- Proxy auf nginx 1.30 (stabile Linie) umgestellt; nginx 1.28 enthielt bekannte kritische Schwachstellen.
