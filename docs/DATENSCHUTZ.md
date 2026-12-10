# Datenschutz – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.5.0 (Phasen 1 bis 5) |
| Stand | 10.12.2026 |
| Status | **Entwurf** zur Prüfung durch die Datenschutzbeauftragte. Rechtliche Bewertungen (Rechtsgrundlagen, Verzeichnis von Verarbeitungstätigkeiten, ggf. Datenschutz-Folgenabschätzung) trifft der Auftraggeber. |
| Zweck | Beschreibt, welche personenbezogenen Daten die Anwendung verarbeitet, wer worauf zugreift, wie lange Daten gespeichert und wie sie gelöscht werden und wie Betroffenenrechte technisch unterstützt werden. |

Bedienung: `BENUTZERHANDBUCH.md` 5.11–5.15. Einstellungen: `ADMINISTRATION.md` 7, 18, 19. Offene Punkte: `OFFENE_ENTSCHEIDUNGEN.md`.

## 1. Grundsätze

- **Keine externen Dienste.** Die Anwendung läuft vollständig auf dem eigenen Server. Es gibt keine Übermittlung an Cloud-Dienste, keine externe KI, keine Webfonts, kein CDN und keinen CAPTCHA-Dienst. Ausgehend: nur SMTP (eigener Mailserver), LDAP (eigenes AD) und die Signaturaktualisierung des Virenscanners (OE-13).
- **Keine automatisierten Entscheidungen** (Art. 22 DSGVO). Die Anwendung bewertet, sortiert oder lehnt nichts automatisch ab. Bewertungen, Gesprächsergebnisse und Entscheidungen erfassen Menschen; es gibt keine Gesamtpunktzahl.
- **Datenminimierung.** Das Bewerbungsformular enthält nur die konfigurierten Felder; Angaben zu besonderen Kategorien (Art. 9 DSGVO) werden standardmäßig nicht erhoben (OE-10). Interne E-Mails enthalten nur Bewerbungsnummer und Link, keine Unterlagen und keine Namen in Kalenderdateien für interne Teilnehmende (OE-42).
- **Zugriff nach Zuständigkeit.** Jede Aktion wird serverseitig objektbezogen geprüft. Administratoren haben keine fachlichen Rechte; neue Benutzer haben keine Rechte.
- **Nur fiktive Daten** in Entwicklung, Tests und Demodaten.

## 2. Datenkategorien

| Kategorie | Beispiele | Herkunft | Speicherort |
|---|---|---|---|
| Stammdaten | Name, Anschrift, E-Mail, Telefon, frühester Eintritt | Portal oder manuelle Erfassung | Datenbank (`applications`) |
| Unterlagen | Lebenslauf, Zeugnisse, Anschreiben | Upload (nach Virenprüfung) | Volume `documents`, Metadaten in der Datenbank |
| Verfahrensdaten | Status und Verlauf, Zuweisungen, Entscheidungen der Fachbereiche, Notizen, Bewertungen, Wiedervorlagen, Aufgaben | interne Bearbeitung | Datenbank |
| Termine | Vorstellungsgespräche, Teilnehmende, Ergebnis, Notiz | interne Bearbeitung | Datenbank |
| Kommunikation | Text versendeter E-Mails, Versandstatus, Kalenderdateien | Versand | Datenbank (`email_messages`) |
| Einwilligungen | Pool-Einwilligung mit Textfassung, Zeitpunkt, Kanal, Gültigkeit, Widerruf | Portal-Link oder Erfassung | Datenbank (`consents`) |
| Beteiligung | Anfragen, Entscheidungen und Kommentare der Beteiligten | interne Bearbeitung | Datenbank (`approval_requests`) |
| Protokolle | Audit-Einträge (Akteur, Zeitpunkt, Aktion, Objektkennung; keine Inhalte) | automatisch | Datenbank (`audit_log`, nur anfügbar) |
| Anonymisierte Kennzahlen | Monat, Stelle, Einheit, Herkunft, Endstatus, Dauern – ohne Personenbezug | beim Abschluss bzw. vor der Löschung | Datenbank (`application_facts`) |
| Löschnachweis | Bewerbungsnummer, Zeitpunkt, Art, Regel, Anzahl gelöschter Elemente | bei der Löschung | Datenbank (`deletion_log`), Journal im Volume `deletion_journal` |

Technische Protokolle der Container enthalten keine Bewerberdaten.

## 3. Zugriffskonzept

Rollen und Rechte: `ROLLEN_RECHTE.md`. Für den Datenschutz wesentlich:

| Rolle (Standard) | Zugriff auf Bewerbungen | Datenschutzfunktionen |
|---|---|---|
| Personalabteilung | im Geltungsbereich (global oder Organisationseinheit) | Pool, Löschsperren, Einschränkung, Datenauskunft, Löschübersicht, Beteiligungsregeln, Auswertungen |
| Fachbereichsleitung | nur zugewiesene Bewerbungen | – |
| Geschäftsführung | Übersicht; Akte nur bei offener Freigabeanfrage (Geltungsbereich „Beteiligung“) | Auswertungen, Freigaben |
| Interessenvertretung | nur bei offener Beteiligungsanfrage | Freigaben |
| Datenschutzbeauftragte | keine Akteneinsicht; Bereich „Datenschutz und Löschung“ über die Löschübersicht | Aufbewahrungsregeln, Datenschutz- und Einwilligungstexte, Impressum, Löschsperren, vorzeitige Löschung, Datenauskunft, Audit-Protokoll mit Export |
| Administrator | keiner | technische Verwaltung, Audit-Protokoll lesen |

Jeder Abruf einer Bewerbung, jeder Download einer Unterlage und jede Datenschutzaktion wird protokolliert.

## 4. Aufbewahrung und Löschung (DS-01)

| Abschluss | Frist | Beginn | Status |
|---|---|---|---|
| Absage | 6 Monate | Absage | vom Auftraggeber am 10.12.2026 bestätigt (OE-08) |
| Rückzug | 6 Monate | Rückzug | Vorschlag (OE-08) |
| Administrativer Abschluss | 6 Monate | Abschluss | Vorschlag (OE-08) |
| Einstellung | 3 Monate | Eintritt; die Unterlagen gehen außerhalb des Systems in die Personalakte | Vorschlag (OE-08) |
| Bewerberpool | 12 Monate | Erteilung der Einwilligung | Vorschlag (OE-46) |
| Audit-Protokoll | 24 Monate | Eintrag | Vorschlag (OE-49) |
| Backups | 30 Tage | Sicherung | Vorschlag, Umsetzung Phase 6 |

- **Löschdatum:** wird beim Abschluss berechnet und in der Akte angezeigt. Geänderte Fristen gelten nur für künftige Abschlüsse (OE-50).
- **Tägliche Löschroutine** (02:17 Uhr): löscht jede Bewerbung, deren Löschdatum erreicht ist, wenn keine Löschsperre und keine gültige Pool-Einwilligung besteht. Gelöscht werden Stammdaten, Unterlagen (Dateien), Verlauf, Zuweisungen, Entscheidungen, Notizen, Bewertungen, Termine, Nachrichten (einschließlich Kalenderdateien), Aufgaben, Benachrichtigungen mit Bezug, Einwilligungen, Pool-Eintrag und Beteiligungsanfragen. Verwaiste Dateien entfernt die Routine ebenfalls.
- **Was bleibt:** der Löschnachweis (mit Bewerbungsnummer, OE-25) und anonymisierte Kennzahlen. Audit-Einträge bleiben bis zum Ablauf ihrer eigenen Frist; sie enthalten nur Kennungen, keine Inhalte.
- **Löschsperre** (DS-01.3): mit Grund und Prüfdatum; am Prüfdatum entsteht eine Prüfaufgabe. Anlage, Verlängerung und Aufhebung werden protokolliert.
- **Löschjournal und Backups:** Jede Löschung wird zusätzlich außerhalb der Datenbank vermerkt. Nach einer Wiederherstellung werden damit alle seither erfolgten Löschungen erneut angewendet, bevor der Betrieb freigegeben wird (AT-31; Backup- und Restore-Skripte folgen in Phase 6).

## 5. Bewerberpool (BP-01)

- Aufnahme nur aus beendeten Verfahren und nur mit **gesonderter, freiwilliger Einwilligung**; keine automatische Aufnahme.
- Die Einwilligung wird per persönlichem Link (30 Tage gültig) im Portal erteilt oder auf anderem Weg erteilt und mit Form, Datum und Nachweis erfasst. Gespeichert werden die Fassung des Einwilligungstexts, Zeitpunkt, Kanal und Gültigkeit.
- Widerruf jederzeit über denselben Link oder formlos; die Personalabteilung erfasst ihn dann. Mit Widerruf oder Ablauf endet der Pool-Eintrag; die Bewerbung wird zum Löschdatum gelöscht.
- Der Einwilligungstext ist ein **Entwurf** und muss vor dem Echtbetrieb ersetzt werden (sys → Datenschutz und Impressum, Geltungsbereich „Einwilligung Bewerberpool“, OE-46).

## 6. Betroffenenrechte (DS-02)

| Recht | Umsetzung in der Anwendung |
|---|---|
| Auskunft und Kopie (Art. 15) | Akte → „Datenauskunft herunterladen“: ZIP mit allen gespeicherten Angaben (`data.json`) und den Unterlagen. Interne Notizen sind enthalten; vor der Herausgabe auf Angaben Dritter prüfen (OE-48). Der Abruf wird protokolliert, die Datei nicht auf dem Server gespeichert. |
| Berichtigung (Art. 16) | „Stammdaten bearbeiten“ in der Akte; auch bei eingeschränkter Verarbeitung möglich. |
| Löschung (Art. 17) | „Vorzeitig löschen“ mit Grund und Bestätigung durch Eingabe der Bewerbungsnummer; Löschnachweis bleibt. Eine aktive Löschsperre geht vor und muss zuerst aufgehoben werden. |
| Einschränkung (Art. 18) | „Verarbeitung einschränken“: Statuswechsel, Notizen, Bewertungen, Uploads und Versand gesperrt, bis die Einschränkung aufgehoben wird. |
| Widerruf (Art. 7 Abs. 3) | Pool-Einwilligung über den Link oder durch Erfassung. |

Fristen und Nachweis der Bearbeitung einer Anfrage (Eingang, Erledigung) werden derzeit außerhalb der Anwendung geführt; die einzelnen Aktionen stehen im Audit-Protokoll. Eine eigene Verwaltung von Betroffenenanfragen ist nicht umgesetzt.

## 7. Auswertungen (ST-02)

- Nur zusammengefasste Zahlen, keine Auswertung über einzelne Personen.
- **Kleingruppenschutz:** Werte unter *k* (Standard 5, OE-26) werden als „< k“ ausgewiesen; Durchschnitte erst ab *k* Fällen.
- Laufende Bewerbungen zählen nur im Geltungsbereich der anfragenden Person; Kennzahlen gelöschter Bewerbungen nur bei globaler oder einheitsbezogener Berechtigung.
- Exporte (CSV, Excel) enthalten nur die Kennzahlen, erfordern ein eigenes Recht und werden protokolliert.

## 8. Protokollierung (SI-02)

- Audit-Einträge sind durch eine Hash-Kette gesichert; die Anwendung kann sie nicht ändern oder löschen.
- Lesen: Recht `audit.read`; Export als CSV zusätzlich `audit.export` (ab Werk nur Datenschutzbeauftragte). Der Export wird selbst protokolliert.
- Alte Einträge entfernt der Betrieb nach Ablauf der Frist mit `purge-audit-log` (manuell, OE-49).

## 9. Technische und organisatorische Maßnahmen (Auszug)

- Verschlüsselte Übertragung über den vorgelagerten Reverse-Proxy (HTTPS) und LDAPS bzw. STARTTLS mit Zertifikatsprüfung.
- Getrennte Netzwerke; Datenbank und Redis ohne Internetzugang. Container mit schreibgeschütztem Dateisystem und ohne zusätzliche Rechte.
- Virenprüfung aller Uploads; Quarantäne für auffällige Dateien.
- Zwei-Faktor-Anmeldung für Personen mit Systemrechten; Sitzungs-Zeitlimits; Sperre nach Fehlversuchen.
- Gleichzeitige Bearbeitung wird erkannt (keine stillen Überschreibungen).
- Geheimnisse als Docker-Secrets, nicht im Repository und nicht in API-Antworten.

## 10. Offene Punkte für die Datenschutzbeauftragte

OE-08 (übrige Fristen), OE-09 (Datenschutzhinweise im Portal), OE-10 und OE-47 (Beteiligung), OE-25 (Bewerbungsnummer im Löschnachweis), OE-26 (*k*), OE-46 (Einwilligungstext und Gültigkeit Pool), OE-48 (Umfang der Auskunft), OE-49 (Aufbewahrung Audit-Protokoll), OE-50 (Wirkung geänderter Fristen). Außerdem: Verzeichnis von Verarbeitungstätigkeiten und Bewertung, ob eine Datenschutz-Folgenabschätzung erforderlich ist.
