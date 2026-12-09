# Pflichtenheft – VAMIREO.recruiting

| Merkmal | Festlegung |
|---|---|
| Auftraggeber | Lebenshilfe Harzkreis-Quedlinburg gGmbH |
| Projekt | Digitales Bewerbermanagement |
| Version | 1.3 – konsolidierter Entwicklungsauftrag |
| Stand | 09.12.2026 |
| Betrieb | Eigenständige, selbst gehostete Docker-Webanwendung |
| Sprache | Deutsch |

## 1. Projektbeschreibung und Zielsetzung

Entwickle unter dem Namen **VAMIREO.recruiting** eine eigenständige webbasierte Bewerbermanagement-Software, die den gesamten Bewerbungsprozess von der Stellenausschreibung bzw. dem Bewerbungseingang bis zur Einstellung, Ablehnung oder anderweitigen Beendigung digital abbildet.

Die Anwendung vereinfacht die Zusammenarbeit von Personalabteilung, Fachbereichen, Einrichtungsleitungen, Geschäftsführung und gegebenenfalls Interessenvertretungen. Sie soll papierbasierte Prozesse und internen E-Mail-Verkehr reduzieren, Verantwortlichkeiten transparent machen, Bearbeitungsfristen überwachen und eine nachvollziehbare sowie datenschutzgerechte Verarbeitung ermöglichen.

**Verbindlichkeit:** Alle ausdrücklich geforderten Funktionen sind MUSS-Anforderungen, sofern sie nicht als optional oder perspektivisch gekennzeichnet sind. Vorgeschlagene Technologien und Standardwerte sind konfigurierbar bzw. vor Produktivfreigabe abzustimmen. Die Anwendung darf erst nach erfolgreicher Abnahme produktiv eingesetzt werden.

## 2. Eigenständigkeit des Projekts (ARCH-01)

VAMIREO.recruiting ist technisch vollständig eigenständig. VAMIREO.erp und VAMIREO.doku dienen ausschließlich als gestalterische Orientierung. Es besteht keine technische Abhängigkeit von anderen VAMIREO-Anwendungen. Der bestehende zentrale LDAP-/Active-Directory-Dienst wird direkt angebunden.

Verbindlich sind:

- Eigenständiges Git-Repository und eigene Docker-Compose-Umgebung.
- Eigene Datenbank, Datenbankmigrationen, persistente Volumes und projektspezifische Netzwerke.
- Eigene Benutzerprofile, Rollenverwaltung, Administration und Konfiguration.
- Eigene Backup-, Restore- und Updateprozesse.
- Unabhängige Installation, Aktualisierung, Start, Stopp und Deinstallation ohne Beeinträchtigung anderer Projekte.
- Keine gemeinsame Datenbank, kein gemeinsames Anwendungs-Backend und keine zwingende Schnittstelle zu anderen VAMIREO-Anwendungen.

## 3. Corporate Design (UI-01)

- Produktname: **VAMIREO.recruiting**.
- Optische Orientierung an VAMIREO.erp und VAMIREO.doku; übernehme Navigation, Typografie, Symbolsprache und Gestaltung der Bedienelemente soweit Referenzen vorliegen.
- Primärfarbe: Lebenshilfe-Blau `#0069b4`; weitere Farben gemäß bestehendem VAMIREO-Corporate-Design und bereitgestellten Referenzen.
- Das bei Auftragserteilung hochgeladene Original-Logo ist verbindlich zu verwenden. Es darf nicht eigenständig verändert oder neu generiert werden.
- Konfigurierbares Logo und Farbschema, heller und dunkler Darstellungsmodus.
- Einheitliche Gestaltung von Anmeldeseite, Dashboard, Unterseiten und öffentlichem Bewerbungsportal.
- Responsive Darstellung für Desktop, Tablet und Smartphone; deutsche Oberfläche, verständliche Fehlermeldungen, Tastaturbedienbarkeit und ausreichende Kontraste.
- Wenn Designreferenzen fehlen, dokumentiere offene Details und verwende vorläufig konsistente Design-Tokens. Erfinde kein Ersatzlogo als endgültiges Corporate Design.

## 4. Technische Architektur

Vorgeschlagener Technologie-Stack:

| Komponente | Technologie |
|---|---|
| Frontend | React, TypeScript |
| Backend | FastAPI / Python |
| Datenbank | PostgreSQL |
| Hintergrundaufgaben | Celery und Redis |
| Containerisierung | Docker Compose |
| Authentifizierung | LDAP / Active Directory und lokale Konten |
| E-Mail-Versand | SMTP |
| Schadsoftwareprüfung | ClamAV |
| Reverse-Proxy | Nginx-kompatibel |
| API-Dokumentation | REST / OpenAPI |
| End-to-End-Tests | Playwright |

Abweichungen sind zu begründen. Die Anwendung ist hinter einem vorhandenen externen Reverse-Proxy betreibbar. Es dürfen keine zwingenden Abhängigkeiten von externen Cloud-Diensten entstehen. Öffentliche und interne Schnittstellen sind logisch und durch serverseitige Zugriffskontrollen zu trennen.

## 5. Benutzerverwaltung und LDAP-/Active-Directory-Anbindung (AUTH-01)

**MUSS-Anforderung ab der ersten Entwicklungsphase.** LDAP/AD ist keine spätere Erweiterung. Die Anwendung greift direkt auf den bestehenden Verzeichnisdienst zu und bleibt unabhängig von VAMIREO.erp und VAMIREO.doku.

### 5.1 LDAP-Konfiguration

Über die Administrationsoberfläche konfigurierbar:

- LDAP-Server / Domain Controller, Port, LDAPS oder STARTTLS.
- Base-DN, Bind-DN, Bind-Passwort, Benutzer-Suchfilter.
- Eine zugelassene AD-Sicherheitsgruppe (konfigurierbarer Name bzw. DN).
- Zuordnung von LDAP-Attributen für Benutzername, stabile Verzeichnis-ID, Vorname, Nachname und E-Mail.
- Verbindungstest, Test der Benutzerauthentifizierung und Test der Gruppenzugehörigkeit.
- Vertrauenswürdige CA-Zertifikate; Zertifikatsprüfung darf nicht deaktiviert werden.

Änderungen an der LDAP-Konfiguration müssen ohne Neubau oder Neustart der Docker-Container wirksam werden. Geheimnisse sind geschützt zu speichern und niemals im Klartext in Oberfläche, Logs oder Quellcode auszugeben.

### 5.2 Genau eine AD-Zugangsgruppe

Vorgeschlagener Gruppenname: `VAMIREO-recruiting` (frei konfigurierbar).

**Das AD regelt, wer sich anmelden darf. VAMIREO.recruiting regelt, wer welche Funktionen und Bewerberdaten nutzen darf.**

Die Mitgliedschaft in der einen zugelassenen AD-Gruppe ist Voraussetzung für die LDAP-Anmeldung, verleiht jedoch keine fachlichen Rechte. Weitere AD-Gruppen oder eine AD-basierte Rollenzuordnung sind nicht erforderlich und nicht Bestandteil des vorgesehenen Konzepts. Rollen, Fachbereiche, Einrichtungen und Zuständigkeiten werden ausschließlich innerhalb von VAMIREO.recruiting zugewiesen.

### 5.3 Authentifizierung und Sitzungen

- Anmeldung mit bestehenden Windows-Domänen-Zugangsdaten.
- Automatische Anlage eines lokalen Benutzerprofils bei der ersten erfolgreichen LDAP-Anmeldung; Zuordnung über eine stabile Verzeichnis-ID.
- Übernahme und Aktualisierung von Vorname, Nachname, Benutzername und E-Mail-Adresse.
- Neue LDAP-Benutzer erhalten zunächst keine fachlichen Berechtigungen. Die Freischaltung erfolgt durch einen berechtigten Administrator.
- Keine Speicherung von AD-Benutzerpasswörtern.
- Deaktivierte AD-Konten, fehlende Gruppenmitgliedschaft und intern deaktivierte Benutzer werden abgewiesen.
- Regelmäßige Überprüfung bestehender LDAP-Sitzungen, standardmäßig alle fünf Minuten (konfigurierbar). Nach Entzug der AD-Zugangsberechtigung ist die Sitzung spätestens nach dem Prüfintervall zu beenden.
- Bei nicht verifizierbarer AD-Berechtigung keine neue LDAP-Anmeldung; bestehende LDAP-Sitzungen nach Ablauf des Prüfintervalls sperren, bis die Berechtigung erneut bestätigt werden kann.
- Intern entzogene Rechte werden bei der nächsten serverseitigen Anfrage wirksam.
- LDAP-Synchronisation darf intern vergebene Rollen, Organisationseinheiten und Berechtigungen nicht überschreiben.

### 5.4 Interne Rollen- und Berechtigungsverwaltung (AUTH-02)

| Standardrolle | Aufgaben und Zugriff |
|---|---|
| Administrator | Technische Administration und Benutzerverwaltung, kein automatisches fachliches Leserecht |
| Personalabteilung | Steuerung der Bewerbungsverfahren im zugewiesenen Zuständigkeitsbereich |
| Fachbereichsleitung | Sichtung und Entscheidung zu ausdrücklich zugewiesenen Bewerbungen |
| Fachbereichsmitarbeiter | Bearbeitung zugewiesener Bewerbungen entsprechend erteilter Rechte |
| Geschäftsführung | Berechtigungsgesteuerte Übersicht und optionale Freigaben |
| Interessenvertretung | Verfahrensbezogene Beteiligung im erforderlichen Umfang |
| Datenschutzbeauftragter | Datenschutzbezogene Prüfungen im erforderlichen Umfang |

- Individuelle Rollen erstellen und deren Einzelberechtigungen konfigurieren.
- Mehrere Rollen je Benutzer, mehrere Einrichtungen und Fachbereiche sowie Stellvertretungen unterstützen.
- Rollenvergabe, Änderungen und Entzug protokollieren.
- Benutzer intern deaktivieren; dieser Zustand hat Vorrang vor AD-Gruppenmitgliedschaft.
- Alle Berechtigungen serverseitig und objektbezogen prüfen; kein Zugriff durch Manipulation von URLs oder API-Aufrufen.
- Technische Administratoren dürfen ohne ausdrücklich erteilte fachliche Rolle keine Bewerberdaten über die Anwendung einsehen. Infrastrukturadministratoren sind organisatorisch gesondert zu betrachten.

### 5.5 Lokale Benutzerkonten

Lokale Konten müssen ausdrücklich angelegt werden können, insbesondere für Mitarbeiter ohne AD-Konto und Notfalladministration. Mindestens ein lokales Administratorkonto muss unabhängig vom Verzeichnisdienst funktionieren. Für lokale Benutzer gelten dieselben internen Rollen- und Rechteprüfungen. Kein automatischer Rückfall auf lokale Authentifizierung nach fehlgeschlagenem LDAP-Login; eindeutige Trennung der Kontotypen.

### 5.6 Abnahme der ersten Entwicklungsphase

LDAP-Anbindung, lokale Konten und interne Rollenverwaltung müssen bereits zum Abschluss der ersten Entwicklungsphase vollständig umgesetzt und mit den Tests AT-18, AT-19, AT-38, AT-42 sowie AT-46 bis AT-61 geprüft sein.

## 6. Organisationsstruktur (ORG-01)

In der Administration frei verwaltbar: Gesellschaften, Standorte, Einrichtungen, Fachbereiche, Abteilungen, Verantwortliche und Stellvertreter. Mitarbeiter können mehreren Organisationseinheiten zugeordnet sein. Pro Fachbereich muss mindestens ein zuständiger Mitarbeiter festgelegt werden können. Zuständigkeiten bestimmen den fachlichen Zugriff zusätzlich zu den Rollen.

## 7. Stellenmanagement (ST-01)

Die Personalabteilung kann Stellenausschreibungen erstellen, bearbeiten, veröffentlichen, deaktivieren und archivieren.

Stammdaten: Stellenbezeichnung, Stellennummer, Gesellschaft, Einrichtung, Fachbereich, Arbeitsort, Stellenbeschreibung, Anforderungsprofil, Beschäftigungsumfang, Vertragsart, Eintrittstermin, Bewerbungsfrist, zuständiger Fachbereich und Ansprechpartner.

- Öffentliches Stellenportal und eindeutige öffentliche URL pro veröffentlichter Stelle.
- Vorschau, Duplizieren, zeitgesteuerte Veröffentlichung und automatische Deaktivierung bei Fristablauf.
- QR-Code je Stelle und Möglichkeit zur Einbindung bzw. Verlinkung auf der Unternehmenswebsite.
- Initiativbewerbungen ohne Stellenzuordnung ermöglichen.
- Abgelaufene oder deaktivierte Stellen dürfen serverseitig keine neuen Bewerbungen annehmen, sofern sie nicht wieder freigegeben werden.

## 8. Öffentliches Bewerbungsformular

### 8.1 Formularfelder (BW-01)

Ohne Benutzerkonto und Registrierung nutzbar.

| Feld | Pflichtfeld |
|---|---|
| Vorname | Ja |
| Nachname | Ja |
| E-Mail-Adresse | Ja |
| Telefonnummer | Nein |
| Anschrift | Nein |
| Gewünschte Stelle | Ja, außer Initiativbewerbung |
| Frühestmöglicher Eintritt | Nein |
| Gewünschte Wochenarbeitszeit | Nein |
| Persönliche Nachricht / Motivation | Nein |
| Lebenslauf | Je Stelle konfigurierbar |
| Anschreiben | Nein |
| Zeugnisse | Nein |
| Weitere Nachweise | Nein |

Die Personalabteilung kann zusätzliche Formularfelder und Pflichtfelder konfigurieren. Geburtsdatum, Geschlecht, Familienstand und Bewerbungsfoto sind standardmäßig keine Pflichtfelder. Datensparsamkeit ist zu beachten. Pflichtfelder und Eingaben sind client- und serverseitig zu validieren.

### 8.2 Dokumentenupload (BW-02)

- Mehrere Dokumente; PDF, DOCX, JPG und PNG.
- Standardgrenzen: 20 MB je Datei, 50 MB je Bewerbung; konfigurierbar.
- Serverseitige Prüfung von Dateigröße, Dateityp und tatsächlichem Dateiinhalt.
- Schadsoftwareprüfung, Quarantäne verdächtiger Dateien; ungeprüfte Dateien dürfen nicht zur Ansicht oder zum Download freigegeben werden.
- Geschützte Speicherung außerhalb öffentlich erreichbarer Verzeichnisse; Zugriff nur nach serverseitiger Berechtigungsprüfung.
- Unvollständige Uploads und verwaiste Dateien zeitnah bereinigen.

### 8.3 Absenden (BW-03)

Datenschutzhinweise vor dem Absenden bereitstellen. Nach erfolgreicher Übermittlung erscheint eine Bestätigungsseite mit eindeutiger Bewerbungsnummer. Mehrfachklicks oder Wiederholungen derselben Übermittlung dürfen keine unbeabsichtigten Dubletten erzeugen (Idempotenz). Unterschiedliche legitime Bewerbungen derselben Person bleiben möglich.

## 9. Automatisierter Bewerbungseingang (WF-01)

Nach erfolgreichem Eingang automatisch:

1. Bewerberdaten und Dokumente dauerhaft speichern.
2. Eindeutige Bewerbungsnummer vergeben, z. B. `BW-2027-000123` (Jahr entspricht Eingangsjahr).
3. Eingangszeitpunkt erfassen und Status „Neu eingegangen“ setzen.
4. Versandauftrag für automatische Eingangsbestätigung an Bewerber erzeugen.
5. Zuständige Personalabteilung benachrichtigen.
6. Bearbeitungsaufgabe erstellen und im Dashboard anzeigen.
7. Vorgang protokollieren.

Bewerbung und Versandaufträge müssen konsistent gespeichert werden, beispielsweise mittels transaktionalem Outbox-Verfahren. Ein SMTP-Ausfall darf keine Bewerbung verlieren lassen. Fehlgeschlagene E-Mails werden automatisch erneut eingeplant und bleiben für berechtigte Mitarbeiter sichtbar. Keine unkontrollierten Dauerschleifen.

Beispiel für die Eingangsbestätigung (editierbare Vorlage):

> Guten Tag {{vorname}} {{nachname}},
>
> vielen Dank für Ihre Bewerbung und Ihr Interesse an einer Mitarbeit in unserem Unternehmen. Ihre Bewerbung für die Stelle „{{stellenbezeichnung}}“ ist erfolgreich bei uns eingegangen und wird nun geprüft.
>
> Ihre Bewerbungsnummer lautet: {{bewerbungsnummer}}.
>
> Sobald eine Entscheidung getroffen wurde, werden wir uns mit Ihnen in Verbindung setzen.
>
> Mit freundlichen Grüßen
>
> Ihre Personalabteilung – Lebenshilfe Harzkreis-Quedlinburg gGmbH

Für Initiativbewerbungen eine passende Variante ohne Stellenbezeichnung vorsehen.

## 10. Manueller Bewerbungseingang (BW-04)

Die Personalabteilung kann Bewerbungen aus E-Mail, Post, persönlicher Übergabe, Personalvermittlung oder externen Jobportalen erfassen. Unterlagen können hochgeladen, Herkunft und Eingangsdatum gespeichert werden. Datenschutzhinweise müssen auch bei manueller Erfassung bereitgestellt werden können. Der Versand einer Eingangsbestätigung ist bei manueller Erfassung auswählbar.

## 11. Prüfung durch die Personalabteilung (WF-02)

Zentrale Übersicht aller zuständigen neuen Bewerbungen. Funktionen:

- Bewerberdaten und Dokumente einsehen, ergänzen und korrigieren.
- Fehlende Unterlagen anfordern.
- Stelle und Fachbereich zuordnen oder Zuordnung ändern.
- Zuständige Mitarbeiter und Bearbeitungsfristen festlegen.
- Interne Bemerkungen hinterlegen.
- Bewerbungen weiterleiten, zurückstellen oder ablehnen.

## 12. Weiterleitung an Fachbereiche (WF-03)

Die Personalabteilung kann eine Bewerbung einem oder mehreren Fachbereichen bzw. konkret ausgewählten Mitarbeitern zuweisen. Zugewiesene Mitarbeiter erhalten automatisch eine E-Mail mit internem, authentifizierungspflichtigem Link. Bewerbungsunterlagen werden nicht als interne E-Mail-Anhänge verschickt. Fachbereiche sehen ausschließlich ausdrücklich zugewiesene Bewerbungen. Zuweisungen können geändert oder entzogen werden; der Zugriff muss bei Entzug sofort serverseitig erlöschen.

## 13. Entscheidung durch den Fachbereich (WF-04)

In der Bewerberakte sind drei deutlich erkennbare Entscheidungsmöglichkeiten bereitzustellen:

| Entscheidung | Erfasste Angaben | Folgeaktion |
|---|---|---|
| **Einladung** | Optionale Begründung, Terminvorschlag, Gesprächsort, Teilnehmer und Bemerkung | Status „Einladung vorgeschlagen“, Personalabteilung benachrichtigen |
| **Ablehnung** | Interner Ablehnungsgrund und ergänzende Bemerkung möglich | Status „Ablehnung vorgeschlagen“, Personalabteilung benachrichtigen |
| **Auf später vertagen** | Wiedervorlagedatum, Grund und Verantwortlicher verpflichtend; optionaler Zwischenbescheid | Status „Zurückgestellt“, Wiedervorlage anlegen, Personalabteilung benachrichtigen |

Standardmäßig trifft der Fachbereich eine interne Entscheidung; die externe Kommunikation erfolgt erst nach Freigabe durch die Personalabteilung. Über eine ausdrückliche interne Berechtigung können bestimmte Fachbereiche Einladungen oder Absagen unmittelbar versenden. Ohne diese Berechtigung darf die Entscheidung keine externe Nachricht auslösen. Interne Ablehnungsgründe und Notizen dürfen nicht unbeabsichtigt in externe Nachrichten übernommen werden.

Bei mehreren zuständigen Fachbereichen werden deren Einzelentscheidungen nachvollziehbar gespeichert. Die Personalabteilung entscheidet bei widersprüchlichen Empfehlungen über das weitere Vorgehen; keine automatische Ablehnung.

## 14. Wiedervorlagen und Erinnerungen (WF-05)

- Vertagung ohne konkretes zukünftiges Wiedervorlagedatum, Grund und Verantwortlichen verhindern.
- Am Wiedervorlagedatum Bewerbung erneut in der Aufgabenliste anzeigen und Verantwortlichen benachrichtigen.
- Wiedervorlage im Dashboard anzeigen; erneute Entscheidung ermöglichen.
- Keine doppelte Benachrichtigung für dasselbe Wiedervorlageereignis durch wiederholte Job-Ausführung.
- Vertagung darf nicht zur unbegrenzten Speicherung führen; Aufbewahrungsregeln bleiben wirksam.

## 15. Statusverwaltung (WF-06)

| Status | Bedeutung |
|---|---|
| Neu eingegangen | Bewerbung erfasst |
| In Prüfung | Personalabteilung prüft |
| Unterlagen angefordert | Rückmeldung steht aus |
| Im Fachbereich | Bewerbung zugewiesen |
| Einladung vorgeschlagen | Positive Fachbereichsentscheidung |
| Ablehnung vorgeschlagen | Negative Fachbereichsentscheidung |
| Zurückgestellt | Wiedervorlage festgelegt |
| Eingeladen | Einladung an SMTP übergeben |
| Gespräch durchgeführt | Vorstellungsgespräch erfolgt |
| In Entscheidungsfindung | Abschließende Prüfung |
| Zusage erteilt | Zusage an SMTP übergeben |
| Eingestellt | Verfahren erfolgreich beendet |
| Abgelehnt | Absage an SMTP übergeben |
| Zurückgezogen | Bewerber hat Bewerbung zurückgezogen |
| Abgeschlossen | Verfahren administrativ beendet |

Alle Übergänge serverseitig anhand einer dokumentierten Statusübergangsmatrix prüfen. Jede Änderung mit vorherigem und neuem Status, Zeitpunkt und Akteur protokollieren. Gleichzeitige Änderungen durch mehrere Mitarbeiter dürfen nicht unbemerkt überschrieben werden (z. B. Versionsprüfung/optimistische Sperre). Der Versandstatus ist getrennt vom fachlichen Status zu führen; fehlgeschlagene Nachrichten dürfen nicht als versendet dargestellt werden.

### 15.1 Prozessübersicht

```mermaid
flowchart TD
  A[Onlinebewerbung oder manuelle Erfassung] --> B[Speichern und Eingangsbestätigung]
  B --> C[Personalabteilung: prüfen und zuordnen]
  C --> D[Fachbereich: sichten und entscheiden]
  D --> E[Einladung vorschlagen]
  D --> F[Ablehnung vorschlagen]
  D --> G[Vertagen mit Wiedervorlage]
  E --> H[Freigabe und Einladung]
  F --> I[Freigabe und Absage]
  G --> J[Erinnerung zum Wiedervorlagedatum]
  J --> D
  H --> K[Vorstellungsgespräch]
  K --> L[Abschließende Entscheidung]
  L --> M[Zusage und Einstellung]
  L --> I
  I --> N[Löschfrist überwachen]
  M --> O[Verfahren abschließen und Löschfrist prüfen]
```

Die Grafik zeigt den Standardablauf. Direkter Versand bei ausdrücklich erteilter Berechtigung sowie weitere zulässige Übergänge werden in der Workflow-Matrix spezifiziert.

## 16. Vorstellungsgespräche (VG-01)

Integrierte Terminverwaltung mit Datum, Uhrzeit, Dauer, Ort, Teilnehmern, Ansprechpartner, optionalem Videokonferenz-Link, internen Gesprächsnotizen und Ergebnis. Einladungen, Terminverschiebungen und Terminabsagen per E-Mail; optionale ICS-Kalenderdatei. Abschlussentscheidung erfassen. Direkte Exchange-/Microsoft-365-Kalenderintegration ist eine optionale spätere Erweiterung, keine Voraussetzung für die Erstversion.

## 17. E-Mail-Kommunikation (EM-01)

### 17.1 SMTP

Administrativ konfigurierbar: Server, Port, Verschlüsselung, Authentifizierung, Absenderadresse, Absendername, Reply-To, Testversand und Versandprotokoll. Zugangsdaten geschützt speichern. Versandaufträge zuverlässig und mit begrenzten Wiederholungen ausführen.

### 17.2 Vorlagen

Frei bearbeitbare Vorlagen für Eingangsbestätigung, Unterlagenanforderung, Einladung, Terminverschiebung, Terminabsage, Zwischenbescheid, Absage, Zusage, Bewerberpool, interne Weiterleitung, Erinnerung und Eskalation.

Platzhalter unterstützen, z. B. `{{vorname}}`, `{{nachname}}`, `{{stellenbezeichnung}}`, `{{bewerbungsnummer}}`, `{{gespraechsdatum}}`, `{{gespraechsort}}`, `{{ansprechpartner}}`, `{{unternehmen}}`. Nicht auflösbare Pflichtplatzhalter müssen vor Versand erkannt werden. Vorschau und Bearbeitung vor manuellem Versand.

### 17.3 Kommunikationshistorie

Empfänger, Betreff, Inhalt, Versandzeitpunkt, verantwortlicher Mitarbeiter und Versandstatus zur Bewerbung speichern. Zustände: ausstehend, an SMTP übergeben, fehlgeschlagen. SMTP-Übergabe ist kein Nachweis der Zustellung. Eindeutige Versandaufträge und Wiederholungslogik zur Vermeidung von Dubletten; technisch nicht garantierbare SMTP-Exactly-once-Zustellung nicht versprechen.

## 18. Digitale Bewerberakte (AK-01)

Pro Bewerbung zentrale Akte mit Stammdaten, Unterlagen, Stellenzuordnung, Verantwortlichen, internen Bemerkungen, Bewertungen, Kommunikation, Vorstellungsgesprächen, Entscheidungen, Statushistorie, Wiedervorlagen und Löschdatum. Chronologische Zeitleiste.

Mehrere Bewerbungen derselben Person getrennt verwalten. Auf mögliche Dubletten hinweisen, aber keine automatische Zusammenführung. Such- und Filterfunktionen berücksichtigen die Berechtigungen.

## 19. Dashboard (DB-01)

Rollenbezogene Kennzahlen: neue und aktive Bewerbungen, offene Stellen, Bewerbungen im Fachbereich, ausstehende Entscheidungen, Einladungen, anstehende Vorstellungsgespräche, überfällige Bearbeitungen, fällige Wiedervorlagen und fehlgeschlagene E-Mail-Versendungen.

Ansichten: Tabelle, Kanban, Aufgaben, Kalender, Suche und individuelle Filter. Kanban-Statuswechsel unterliegen denselben serverseitigen Workflow- und Berechtigungsregeln wie die Bewerberakte.

## 20. Eskalationsmanagement (DB-02)

Konfigurierbare Bearbeitungsfristen; vorgeschlagene Standards:

- Nach 3 Werktagen: Erinnerung an Verantwortlichen.
- Nach 5 Werktagen: Erinnerung an Verantwortlichen und Personalabteilung.
- Nach 10 Werktagen: Eskalation an definierte übergeordnete Stelle.

Wochenenden und konfigurierbare Feiertage berücksichtigen; für die vorgeschlagenen Fristen gelten Montag bis Freitag abzüglich Feiertagen als Arbeitstage. Erledigte Aufgaben lösen keine weiteren Erinnerungen aus. Ereignisse eindeutig speichern, um Doppelversand bei wiederholten Jobs zu verhindern.

## 21. Bewerberpool (BP-01)

Nach Beendigung des Verfahrens Aufnahme geeigneter Bewerber für künftige Stellen nur mit gesonderter freiwilliger und dokumentierter Einwilligung. Einwilligung anfordern, Textversion, Zeitpunkt und Gültigkeit dokumentieren, Pool durchsuchen, neue Stelle zuordnen und Widerruf erfassen. Bei Ablauf oder Widerruf Pool-Zuordnung beenden und Daten löschen, soweit keine andere zulässige Rechtsgrundlage besteht. Keine automatische Aufnahme. Vorgeschlagene Dauer: zwölf Monate, vorbehaltlich datenschutzrechtlicher Freigabe.

## 22. Statistiken und Auswertungen (ST-02)

Berechtigungsgesteuerte tabellarische und grafische Auswertungen für Personalabteilung und Geschäftsführung:

- Bewerbungen nach Zeitraum, Stelle, Einrichtung, Fachbereich und Herkunft.
- Durchschnittliche Bearbeitungsdauer und Zeit bis zur ersten Entscheidung.
- Anzahl Vorstellungsgespräche, Einstellungen, Ablehnungen und überfällige Vorgänge.
- Filter nach Zeitraum, Fachbereich, Einrichtung und Stelle.
- CSV- und Excel-Export mit Berechtigungsprüfung.
- Nach Löschung personenbezogener Daten ausschließlich tatsächlich anonymisierte Statistiken erhalten; kleine Gruppen berücksichtigen, wenn Rückschlüsse möglich sind.

## 23. Administration (AD-01)

Eigene Administration für Benutzer, Rollen, Berechtigungen, LDAP-Konfiguration (eine Zugangsgruppe), Organisationsstruktur, SMTP, E-Mail-Vorlagen, Bewerbungsformular, Nummernkreise, Upload-Grenzwerte, Corporate Design, Logo, Erinnerungsfristen, Eskalationsregeln, Feiertage, Aufbewahrungs- und Löschregeln, Systemprotokolle, System- und Versionsinformationen.

Kritische Einstellungen besonders schützen und Änderungen protokollieren. Passwörter und technische Zugangsdaten niemals im Klartext anzeigen.

## 24. Datenschutz (DS-01, DS-02)

Die Anwendung muss die organisatorische Umsetzung der Anforderungen aus DSGVO, BDSG und einschlägigen arbeitsrechtlichen Vorschriften unterstützen. Die endgültige Freigabe der Rechtsgrundlagen, Hinweise, Fristen und Beteiligungsprozesse obliegt dem Auftraggeber und seinem Datenschutzbeauftragten.

### 24.1 Löschkonzept

- Konfigurierbare Aufbewahrungsfristen je Abschlussart und Zweck, automatische Berechnung des Löschdatums und tägliche Löschroutine.
- Vorgeschlagener Standardwert nach Absage: sechs Monate; keine pauschale gesetzliche Frist. Vor Produktivbetrieb bestätigen.
- Begründete, befristet überprüfbare und protokollierte Löschsperren, z. B. bei Rechtsstreitigkeiten.
- Zugehörige Dokumente, personenbezogene Kommunikationsdaten, Suchindizes und temporäre Kopien in das Löschkonzept einbeziehen.
- Datensicherungen mit definierten Aufbewahrungsfristen; nach Wiederherstellung vor Betriebsfreigabe zwischenzeitlich fällige bzw. erfolgte Löschungen erneut anwenden.
- Keine unbeabsichtigte Rückkehr gelöschter Bewerbungen in den regulären Betrieb.

### 24.2 Betroffenenrechte

Datenauskunft, Datenexport, Berichtigung, Löschung, Einschränkung der Verarbeitung und Einwilligungswiderruf unterstützen. Exporte besonders schützen. Versionierte Datenschutzhinweise für das öffentliche Formular bereitstellen.

### 24.3 KI und Datenverarbeitung

Keine Übermittlung realer Bewerberdaten an externe KI-Dienste. Keine automatisierte KI-Bewertung, keine automatische Bewerberauswahl und keine automatisierte Ablehnung aufgrund persönlicher Merkmale. Bei Entwicklung und Tests ausschließlich fiktive Daten verwenden.

## 25. Informationssicherheit (SI-01)

- HTTPS, verschlüsselte LDAP-Verbindungen mit Zertifikatsprüfung und sichere SMTP-Konfiguration.
- Unterstützung von Mehr-Faktor-Authentifizierung für interne Zugänge.
- Serverseitige Zugriffskontrolle auf alle fachlichen Objekte und Dokumente; standardmäßig keine Rechte.
- Schutz gegen SQL-Injection, XSS, CSRF (soweit technisch erforderlich), Rate-Limiting, Spam-Schutz ohne zwingenden externen Dienst.
- Sichere Passwortspeicherung lokaler Konten (z. B. Argon2id), sichere Sitzungen, automatischer Sitzungsablauf.
- Automatische Schadsoftwareprüfung, keine öffentlich zugänglichen Bewerbungsunterlagen.
- Verschlüsselte Datensicherungen, keine Secrets im Quellcode, keine Bewerberdaten in technischen Fehlerprotokollen.
- Prüfung von Softwareabhängigkeiten und Container-Images auf bekannte Sicherheitslücken vor Produktivfreigabe.
- API-Dokumentation und interne Verwaltungsendpunkte nicht ungeschützt veröffentlichen.

## 26. Protokollierung (SI-02)

Nachvollziehbar und gegen unberechtigte Veränderung geschützt protokollieren: Anmeldungen, fehlgeschlagene Anmeldungen, Zugriff auf Unterlagen, Downloads, Änderungen von Bewerberdaten, Weiterleitungen, Entscheidungen, Statusänderungen, E-Mail-Versand, Berechtigungsänderungen, Exporte und Löschungen. Akteur, Zeitpunkt, Aktion und notwendige Referenz speichern; keine unnötigen sensiblen Inhalte im Auditlog. Eigenes Berechtigungs- und Löschkonzept für Protokolle.

## 27. Beteiligungs- und Freigabeprozesse (BET-01)

Konfigurierbare Beteiligung zuständiger Interessenvertretungen und der Schwerbehindertenvertretung, soweit im jeweiligen Verfahren erforderlich. Die Personalabteilung kann zusätzliche Freigabeschritte festlegen; optionale Freigabe durch die Geschäftsführung. Zugriffe auf notwendige Vorgänge beschränken und protokollieren. Konkrete organisatorische Beteiligungsregeln vor Produktivbetrieb abstimmen.

## 28. Nichtfunktionale Anforderungen

| ID | Anforderung | Messbares Ziel |
|---|---|---|
| NF-01 | Ladezeit | 95 % typischer Seitenaufrufe unter 2 Sekunden |
| NF-02 | Gleichzeitige Benutzer | Mindestens 50 |
| NF-03 | Datenbestand | Mindestens 10.000 Bewerbungen |
| NF-04 | Eingangsbestätigung | Erster Versandversuch innerhalb von 60 Sekunden bei verfügbarem SMTP |
| NF-05 | Datensicherung | Mindestens täglich |
| NF-06 | Maximaler Datenverlust im Notfall (RPO) | 24 Stunden |
| NF-07 | Wiederherstellungszeit (RTO) | Maximal 4 Stunden |
| NF-08 | Löschroutine | Mindestens täglich |
| NF-09 | Wiedervorlagenprüfung | Mindestens stündlich |
| NF-10 | Barrierefreiheit öffentliches Portal | WCAG 2.2 AA als Zielstandard |
| NF-11 | Eigenständigkeit | Keine Abhängigkeit von anderen VAMIREO-Projekten |

Referenzumgebung, Testdatenumfang und typische Seitenaufrufe vor der Leistungsabnahme dokumentieren. Zeitzone standardmäßig Europe/Berlin; Zeitpunkte intern eindeutig speichern und lokal anzeigen.

## 29. Docker-Bereitstellung (DEP-01)

Eigene Docker-Compose-Konfiguration mit Frontend, Backend, PostgreSQL, Redis, Hintergrundverarbeitung, Aufgabenplanung und ClamAV bzw. begründet gleichwertigen Komponenten. Projektspezifische Netzwerke und Volumes; keine Namens- oder Portkonflikte mit anderen Projekten.

Verpflichtend: persistente Volumes, Healthchecks, Neustartregeln, konfigurierbare Ports und Ressourcenlimits, Migrationen, zentrale Konfiguration, Backup- und Restore-Skripte, dokumentierter Updateprozess, `.env.example`, getrennte Entwicklungs- und Produktivkonfiguration. Datenbank und interne Dienste standardmäßig nicht öffentlich erreichbar. Keine Produktiv-Secrets in Beispieldateien. Dokumente, Datenbank und notwendige Konfiguration konsistent sichern.

## 30. Abnahmetests

Die folgenden 61 Testfälle sind die verbindliche Mindestbasis. Claude Code muss daraus ausführbare Testschritte und bei geeigneten Fällen automatisierte Tests ableiten. Alle weiteren MUSS-Anforderungen sind ebenfalls über eine Anforderungs- und Testmatrix abzudecken; die Liste ist kein Ersatz für vollständige Testabdeckung.

| ID | Testfall | Erwartetes Ergebnis |
|---|---|---|
| AT-01 | Vollständige Onlinebewerbung absenden | Bewerbung und Unterlagen gespeichert, eindeutige Nummer vergeben |
| AT-02 | Pflichtfeld fehlt | Absenden serverseitig verhindert, verständliche Fehlermeldung |
| AT-03 | Unzulässiger Dateityp / überschrittene Upload-Grenze | Datei abgewiesen, auch bei manipuliertem MIME-Typ |
| AT-04 | Ungefährliche EICAR-Schadsoftware-Testdatei hochladen | Datei isoliert oder gesperrt; kein Download für Fachanwender |
| AT-05 | Dieselbe Formularübermittlung mehrfach absenden | Keine unbeabsichtigte Dublette |
| AT-06 | Bewerbung erfolgreich eingegangen | Eingangsbestätigung und interne Benachrichtigung ausgelöst, Aufgabe vorhanden; erster Versandversuch binnen 60 Sekunden bei verfügbarem SMTP |
| AT-07 | SMTP nicht verfügbar | Bewerbung bleibt gespeichert; Fehler sichtbar; erneuter Versand eingeplant |
| AT-08 | Bewerbung manuell erfassen | Vollständige Bewerberakte und Herkunft gespeichert |
| AT-09 | Bewerbung an Fachbereich weiterleiten | Zuweisung und Benachrichtigung korrekt; berechtigter Zugriff möglich |
| AT-10 | Fremde Bewerbung per URL oder API aufrufen | Zugriff serverseitig verweigert, keine Daten preisgegeben |
| AT-11 | Fachbereich wählt Einladung | Empfehlung gespeichert, Personalabteilung benachrichtigt |
| AT-12 | Fachbereich ohne Versandrecht wählt Ablehnung | Empfehlung gespeichert, keine externe Absage |
| AT-13 | Ohne gültiges Datum, Grund oder Verantwortlichen vertagen | Speicherung verhindert |
| AT-14 | Wiedervorlagedatum erreicht | Aufgabe und Benachrichtigung innerhalb des Prüfintervalls; kein Doppelversand bei Job-Wiederholung |
| AT-15 | Bearbeitungsfrist überschritten | Konfigurierte Eskalation unter Beachtung der Arbeitstage ausgelöst |
| AT-16 | Personalabteilung gibt Einladung frei | Einladung an SMTP übergeben und protokolliert; bei Versandfehler kein fälschlicher Versandstatus |
| AT-17 | Personalabteilung gibt Absage frei | Absage und Löschdatum korrekt dokumentiert |
| AT-18 | Anmeldung über LDAP | Anmeldung erfolgreich; ausschließlich intern vergebene fachliche Rechte wirksam |
| AT-19 | Gesperrter LDAP-Benutzer meldet sich an | Zugriff verweigert |
| AT-20 | Abgelaufene Stellenausschreibung | Keine neue Bewerbung möglich, auch nicht per API |
| AT-21 | Bewerberpool ohne Einwilligung | Aufnahme verhindert |
| AT-22 | Einwilligung widerrufen | Pool-Zuordnung beendet, Löschung soweit kein anderer Speichergrund |
| AT-23 | Löschfrist erreicht | Daten, Dokumente und personenbezogene Kommunikationsdaten gemäß Löschkonzept gelöscht |
| AT-24 | Aktive rechtliche Löschsperre | Automatische Löschung verhindert und Sperre nachvollziehbar |
| AT-25 | Datensicherung wiederherstellen | Konsistenter, funktionsfähiger Datenbestand; RTO dokumentiert |
| AT-26 | Zwei gleichzeitige Entscheidungen | Änderungskonflikt erkannt; keine unbemerkte Überschreibung |
| AT-27 | Unzulässiger Statuswechsel per API | Wechsel verhindert |
| AT-28 | Bewerbungsformular mobil verwenden | Bewerbung vollständig durchführbar |
| AT-29 | Statistik nach Fachbereich filtern | Korrekte und berechtigungskonforme Auswertung |
| AT-30 | Softwareupdate ausführen | Daten bleiben vollständig erhalten |
| AT-31 | Backup mit zwischenzeitlich gelöschten Daten wiederherstellen | Löschvorgaben vor Betriebsfreigabe erneut angewendet |
| AT-32 | Belastungstest mit 50 Benutzern und 10.000 Bewerbungen | Definierte Leistungsziele eingehalten |
| AT-33 | Installation ohne andere VAMIREO-Projekte | Anwendung vollständig funktionsfähig |
| AT-34 | Andere VAMIREO-Projekte herunterfahren | Recruiting bleibt funktionsfähig |
| AT-35 | Recruiting-Container neu starten | Keine Beeinträchtigung anderer Projekte |
| AT-36 | Logo überprüfen | Bereitgestelltes Original-Logo verwendet |
| AT-37 | Corporate Design überprüfen | Entspricht den bereitgestellten Designvorgaben |
| AT-38 | Lokales Benutzerkonto ohne LDAP verwenden | Anmeldung erfolgreich, interne Rechte wirksam |
| AT-39 | Fachbereich mit expliziter direkter Versandberechtigung | Berechtigter Versand möglich und protokolliert |
| AT-40 | Zuweisung zu Fachbereich entziehen | Sofortiger Entzug des Zugriffs auf Bewerbung und Dokumente |
| AT-41 | Bewerbungsportal per Tastatur bedienen | Alle wesentlichen Funktionen erreichbar, Fokus sichtbar |
| AT-42 | Technischer Administrator ohne fachliche Rolle | Kein Zugriff auf Bewerbungsunterlagen über die Anwendung |
| AT-43 | SMTP-Testversand aus Administration | Ergebnis korrekt angezeigt, keine Zugangsdaten offengelegt |
| AT-44 | Unberechtigter Zugriff auf Dokumenten-URL | Zugriff verweigert |
| AT-45 | Abgeschlossene Bewerbung mit offener Erinnerung | Keine weitere Erinnerung |
| AT-46 | LDAP-Verbindung testen | Erfolgreiche verschlüsselte Verbindung |
| AT-47 | Anmeldung mit AD-Konto in zugelassener Gruppe | Anmeldung erfolgreich |
| AT-48 | Anmeldung ohne Mitgliedschaft in zugelassener AD-Gruppe | Zugriff verweigert |
| AT-49 | Erstmalige LDAP-Anmeldung | Benutzerprofil ohne fachliche Rechte angelegt |
| AT-50 | Interne Rolle zuweisen | Zugewiesene Rechte wirksam; keine zusätzliche AD-Gruppe erforderlich |
| AT-51 | Benutzer aus zugelassener AD-Gruppe entfernen | Zugriff spätestens nach Prüfintervall entzogen |
| AT-52 | AD-Konto deaktivieren | Neue Anmeldung verweigert; bestehende Sitzung spätestens nach Prüfintervall beendet |
| AT-53 | LDAP-Server nicht erreichbar | Lokaler Administrator kann sich anmelden; LDAP-Zugriff nicht unkontrolliert möglich |
| AT-54 | LDAP-Konfiguration ändern | Kein Container-Neubau oder -Neustart erforderlich |
| AT-55 | ERP und Doku herunterfahren | LDAP-Anmeldung in Recruiting weiterhin möglich |
| AT-56 | Ungültiges LDAP-Zertifikat | Verbindung verweigert |
| AT-57 | Mehrere interne Rollen zuweisen | Korrekte Kombination unter Beachtung objektbezogener Rechte |
| AT-58 | LDAP-Benutzerdaten synchronisieren | Interne Rollen und Zuordnungen bleiben unverändert |
| AT-59 | Interne Rolle entziehen | Fachliche Berechtigung bei nächster serverseitiger Anfrage entzogen |
| AT-60 | Benutzer ohne fachliche Rolle | Kein Zugriff auf Bewerberdaten, auch nicht über direkte API-Aufrufe |
| AT-61 | Benutzer intern deaktivieren | Zugriff trotz AD-Gruppenmitgliedschaft verweigert |

### 30.1 Testdokumentation

Für jeden Test: Test-ID, zugehörige Anforderungs-ID, Voraussetzungen, Testdaten, Testschritte, Soll-Ergebnis, Ist-Ergebnis, Datum, Softwareversion, Status (bestanden / fehlgeschlagen / nicht ausgeführt), Fehlerbeschreibung und Nachweis. Keine nicht ausgeführten Tests als bestanden ausweisen. Reale AD-, SMTP- und Infrastrukturtests in der vorgesehenen Testumgebung durchführen; Simulationen getrennt kennzeichnen.

## 31. Entwicklungsphasen

1. **Technische Basis:** Eigenständiges Repository, Docker, Datenbank, Corporate Design, vollständige LDAP-/AD-Anbindung mit einer Zugangsgruppe, lokale Konten, interne Rollen und Organisationsstruktur. Abnahme der Authentifizierungs- und Berechtigungstests vor Abschluss.
2. **Bewerbungseingang:** Stellenmanagement, öffentliches Portal, Formular, Dokumentenupload, Eingangsbestätigung und manuelle Erfassung.
3. **Bewerbungsworkflow:** Digitale Akte, Fachbereichszuordnung, Einladung/Ablehnung/Vertagung, Statusverwaltung, Wiedervorlagen, Eskalationen und Dashboard.
4. **Kommunikation:** E-Mail-Vorlagen, Termine, Vorstellungsgespräche, Kommunikationshistorie, Zusagen und Absagen.
5. **Weitere Funktionen:** Bewerberpool, Statistiken, Beteiligungsverfahren und vollständiges Löschkonzept.
6. **Qualitätssicherung:** Automatisierte Tests, Sicherheitsprüfung, Belastungstests, Backup-/Restore-Prüfung, Dokumentation und fachliche Abnahme.

Datenschutz, Zugriffsschutz, Protokollierung und sichere Dateiverarbeitung sind von Anfang an in den jeweiligen Entwicklungsphasen umzusetzen und nicht erst nachträglich zu ergänzen.

## 32. Lieferumfang

- Vollständiger Quellcode im eigenständigen Repository, Docker-Compose-Konfiguration, Datenbankmigrationen und `.env.example`.
- `README.md`, `CHANGELOG.md`, `CLAUDE.md`.
- `INSTALLATION.md`, `ADMINISTRATION.md`, `BENUTZERHANDBUCH.md`.
- `DATENSCHUTZ.md`, `SICHERHEIT.md`, `BACKUP_RESTORE.md`, `UPDATE.md`.
- `TESTPLAN.md`, `TESTREPORT.md`, `ANFORDERUNGSMATRIX.md`.
- Architekturplan, Datenbankmodell, Rollen-/Rechtematrix und Workflow-/Statusübergangsmatrix.
- OpenAPI-Dokumentation, Unit-, Integrations-, API- und End-to-End-Tests, ausschließlich fiktive Testdaten.

## 33. Verbindlicher Entwicklungsauftrag an Claude Code

Analysiere zunächst dieses vollständige Pflichtenheft sowie die bei Auftragserteilung bereitgestellten Logo- und Designinformationen.

Erstelle vor Beginn der Implementierung:

1. Technischen Architekturplan und vollständige Projektstruktur.
2. Datenbankmodell und Datenflussbeschreibung.
3. Rollen- und Berechtigungskonzept mit genau einer AD-Zugangsgruppe und ausschließlich interner Rollenvergabe.
4. Workflow- und Statusübergangsmatrix einschließlich zulässiger Akteure, Vorbedingungen und Folgeaktionen.
5. Zuordnung sämtlicher Anforderungen zu Entwicklungsaufgaben und überprüfbaren Abnahmetests.
6. Entwicklungsplan nach den beschriebenen Phasen und Liste offener Entscheidungen.

Entwickle anschließend die Anwendung schrittweise. Nach jeder Phase relevante automatisierte Tests ausführen, Ergebnisse dokumentieren und Fehler beheben oder ausdrücklich als offene Abweichungen kennzeichnen. Keine funktionslosen Schaltflächen, vorgetäuschten Funktionen oder nicht implementierten Platzhalter als fertiggestellte Funktionen ausgeben. Frontend und Backend vollständig umsetzen. Sicherheitsrelevante Funktionen stets serverseitig absichern. Keine realen Bewerberdaten in Entwicklung, Test oder externe KI-Dienste einbringen.

**Definition of Done:** Alle MUSS-Anforderungen sind implementiert und in der Anforderungsmatrix nachgewiesen; die verpflichtenden Abnahmetests und ergänzenden Tests sind erfolgreich abgeschlossen; keine offenen kritischen oder hohen Sicherheitsmängel; Backup und Wiederherstellung geprüft; Dokumentation vollständig; fachliche und datenschutzrechtliche Produktivfreigabe durch den Auftraggeber erfolgt. Bis dahin den tatsächlichen Entwicklungs- und Teststatus transparent ausweisen und die Anwendung nicht als produktionsbereit bezeichnen.

## 34. Vor Produktivfreigabe abzustimmende Vorschlagswerte

- Tatsächlicher Name/DN der einzigen AD-Sicherheitsgruppe, LDAP-Verbindungsdaten, CA-Zertifikate und Prüfintervall (Vorschlag: fünf Minuten).
- SMTP-Verbindungsdaten und Absenderadressen; keine Zugangsdaten im Pflichtenheft oder Repository hinterlegen.
- Corporate-Design-Referenzen und Original-Logo (werden bei Auftragserteilung bereitgestellt).
- Technologie-Stack und Referenzumgebung für Leistungs- und Wiederherstellungstests.
- Bearbeitungs- und Eskalationsfristen sowie Berechtigungen für direkten Versand durch Fachbereiche.
- Datenschutzrechtliche Rechtsgrundlagen, Datenschutzhinweise, Aufbewahrungsfristen, Pool-Einwilligung, Backup-Fristen und Beteiligungsprozesse.

Diese Punkte sind keine Voraussetzung für den Entwicklungsbeginn mit fiktiven Daten und Testkonfigurationen, müssen jedoch vor Produktivfreigabe geklärt sein.
