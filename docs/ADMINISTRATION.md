# Administration – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.5.7 (Phasen 1 bis 5, Korrektur 7) |
| Stand | 17.12.2026 |
| Umfang | Benutzer, Rollen, Organisationsstruktur, LDAP/AD, Systemeinstellungen, Audit-Protokoll, Systeminformation; ab 0.2.0 E-Mail-Versand (SMTP), E-Mail-Vorlagen, Bewerbungsformular und Datenschutzhinweise; ab 0.3.0 Feiertage, Fristen und Eskalation sowie Einstellungen zum Bewerbungsablauf; ab 0.3.1 Impressum, Anschrift der Gesellschaft im Karriereportal, Software-Info, Handbuch und Update-Mitteilungen per E-Mail; ab 0.4.0 Vorlagen für Gespräche und Zusage, Vorlagenvorschau, Kalenderdateien und E-Mail bei neuer Zuständigkeit; ab 0.5.0 Aufbewahrung und Löschung, Beteiligungsregeln, Geltungsbereich „Beteiligung“, Datenschutz-Einstellungen, Audit-Export und Aufbewahrung des Audit-Protokolls; ab 0.5.1 Gestaltung des Karriereportals; ab 0.5.2 Abruf des Bewerbungspostfachs (E-Mail-Eingang, IMAP); ab 0.5.6 Vorlage „Hinweis auf die externe Stelle“ (Bundesfreiwilligendienst); ab 0.5.7 Rahmen des Karriereportals wie die Website (Verweise, Seitennavigation, Bild). |

Alle Verwaltungsbereiche liegen in der Oberfläche unter **Administration**. Sichtbar ist nur, wofür die angemeldete Person ein Systemrecht besitzt. Jede Änderung wird serverseitig geprüft und im Audit-Protokoll festgehalten.

## 0. Bereich „sys“

Alle Verwaltungs- und Konfigurationsseiten liegen im Bereich **sys** (Anwendungsumschalter oben in der Seitennavigation). Er ist in fünf aufklappbare Gruppen gegliedert:

| Gruppe | Seiten |
|---|---|
| Benutzer und Rechte | Benutzer, Rollen und Rechte, Organisation, LDAP / Active Directory |
| Bewerbungseingang | Formularfelder, Datenschutz und Impressum, E-Mail-Vorlagen, Fristen und Eskalation, E-Mail-Eingang (Postfach, seit 0.5.2) |
| Datenschutz | Aufbewahrung und Löschung, Beteiligung und Freigaben (seit 0.5.0) |
| System | Einstellungen, E-Mail-Versand, Feiertage, Audit-Protokoll, Systeminformationen |
| Info | Software-Info, Handbuch |

Jede Person sieht nur die Seiten, für die sie das Recht hat. Die Gruppe **Info** sehen alle angemeldeten Personen; wer keine Verwaltungs- oder Konfigurationsrechte hat, sieht in „sys“ nur diese Gruppe (seit 0.3.1). Die Rechte werden zusätzlich bei jedem Aufruf serverseitig geprüft.

## 1. Grundsätze

- **Administratoren haben keine fachlichen Rechte.** Die Rolle „Administrator“ erlaubt die technische Verwaltung, aber keinen Zugriff auf Bewerbungen. Wer Bewerbungen bearbeiten soll, braucht zusätzlich eine fachliche Rolle.
- **Neue Benutzer haben keine Rechte.** Das gilt für lokal angelegte Konten und für Konten, die bei der ersten LDAP-Anmeldung entstehen.
- **Keine Selbstvergabe.** Niemand kann sich selbst Rollen zuweisen oder eine Rolle ändern, die er selbst innehat.
- **Administration nur mit lokalen Konten (ab 0.5.5).** Rollen mit Systemrechten (alles im Bereich „sys“) lassen sich nur lokalen Konten zuweisen. So bleibt die Administration auch bei einem AD-Ausfall möglich. Hat ein Domänenkonto aus einer älteren Version noch eine solche Rolle, wirken deren Systemrechte nicht mehr; die Benutzerseite zeigt dann den Hinweis „Administrationsrechte wirken nicht: Domänenkonto“. Fachliche Rollen dürfen Domänenkonten weiterhin erhalten.
- **Zwei-Faktor-Anmeldung für Administration immer an (ab 0.5.5).** Wer Systemrechte hat, muss die Zwei-Faktor-Anmeldung einrichten und kann sie nicht abschalten. Eine Einstellung zum Abschalten gibt es nicht mehr.
- **Genau eine AD-Gruppe.** Die AD-Gruppe entscheidet nur, *ob* sich jemand anmelden darf. Rollen und Zuständigkeiten werden ausschließlich hier vergeben.
- **Interne Deaktivierung hat Vorrang** vor der AD-Gruppe und beendet laufende Sitzungen sofort.
- **Gleichzeitige Bearbeitung:** Haben zwei Personen denselben Datensatz geöffnet, wird die zweite Änderung abgewiesen („Der Datensatz wurde zwischenzeitlich geändert“). Die Seite neu laden und die Änderung erneut vornehmen.

## 2. Benutzer

**Administration → Benutzer**

| Aktion | Hinweise |
|---|---|
| Lokales Konto anlegen | Benutzername, Vorname, Nachname, optional E-Mail, Startpasswort. Bei der ersten Anmeldung muss das Passwort geändert werden. |
| LDAP-Konten | Entstehen automatisch bei der ersten Anmeldung eines Mitglieds der Zugangsgruppe. Vorname, Nachname, Benutzername und E-Mail werden bei jeder Anmeldung aus dem AD aktualisiert; Rollen und Zuordnungen bleiben unberührt. |
| Deaktivieren / Aktivieren | Deaktivierung beendet alle Sitzungen des Kontos sofort. |
| Passwort zurücksetzen (lokal) | Setzt ein neues Startpasswort; das Konto muss es bei der nächsten Anmeldung ändern. Laufende Sitzungen werden beendet. |
| Zwei-Faktor-Anmeldung zurücksetzen | Für Personen, die Gerät und Wiederherstellungscodes verloren haben. |
| Stellvertretungen | Zeitraum (von/bis). Die Vertretung sieht während des Zeitraums die Bewerbungen, die der vertretenen Person zugewiesen sind. |

**Passwortrichtlinie (lokale Konten):** mindestens 12 Zeichen, höchstens 256, mindestens 5 unterschiedliche Zeichen, nicht der Benutzername, keine verbreiteten Passwörter. Es gibt bewusst keine Pflicht zu Sonderzeichen (Empfehlung des BSI: Länge vor Komplexität).

**Sperre:** Nach mehreren Fehlversuchen wird ein lokales Konto vorübergehend gesperrt (Standard: 5 Versuche, 15 Minuten; einstellbar). Die Meldung bei der Anmeldung verrät nicht, ob ein Konto existiert.

**Letzter Administrator:** Es muss immer mindestens ein aktives, lokales Konto mit unbefristeter Benutzer- und Rollenverwaltung bestehen bleiben. Änderungen, die das verletzen würden (Rolle entziehen, Konto deaktivieren, Rechte aus der Rolle entfernen), werden abgewiesen. So bleibt die Anwendung auch bei einem AD-Ausfall verwaltbar.

## 3. Rollen und Zuständigkeiten

**Administration → Rollen** und **Benutzer → Rollen**

### 3.1 Standardrollen

| Rolle | Zweck |
|---|---|
| Administrator | Technische Verwaltung, kein Zugriff auf Bewerberdaten |
| Personalabteilung | Steuerung der Bewerbungsverfahren im Zuständigkeitsbereich |
| Fachbereichsleitung | Sichtung und Entscheidung zu ausdrücklich zugewiesenen Bewerbungen |
| Weitere Standardrollen | siehe `ROLLEN_RECHTE.md` |

Standardrollen können nicht gelöscht werden. Eigene Rollen lassen sich aus den Einzelrechten des Katalogs zusammenstellen. Die Oberfläche warnt, wenn eine Rolle technische (`system.*`) und fachliche Rechte mischt.

### 3.2 Geltungsbereich einer Zuweisung

Jede Rollenzuweisung hat einen Geltungsbereich:

| Geltungsbereich | Bedeutung |
|---|---|
| Global | Alle Bewerbungen |
| Organisationseinheit | Bewerbungen der gewählten Einheit und aller untergeordneten Einheiten |
| Zugewiesen | Nur Bewerbungen, die der Person, ihrer Organisationseinheit oder einer vertretenen Person ausdrücklich zugewiesen sind |
| Beteiligung (seit 0.5.0) | Nur Bewerbungen, zu denen eine **offene** Beteiligungsanfrage an eine der Rollen der Person besteht (siehe 19). Mit der Entscheidung oder dem Ende des Verfahrens entfällt der Zugriff. Gedacht für Interessenvertretung, Schwerbehindertenvertretung oder Geschäftsführung. |

Für Rollen mit Zugriff auf Bewerberdaten ist eine **Begründung** Pflicht. Optional kann ein Ablaufdatum gesetzt werden. Vergabe und Entzug wirken bei der nächsten Anfrage der betroffenen Person; ein erneutes Anmelden ist nicht nötig.

Die Zwei-Faktor-Anmeldung ist für alle Personen mit Systemrechten verpflichtend und nicht abschaltbar (OE-11, entschieden 0.5.5). Rollen mit Systemrechten können nur lokalen Konten zugewiesen werden; ändert man eine Rolle so, dass sie Systemrechte erhält, obwohl ein Domänenkonto sie innehat, wird die Änderung abgewiesen.

## 4. Organisationsstruktur

**Administration → Organisation**

- Baum aus Gesellschaften, Standorten, Einrichtungen, Fachbereichen und Abteilungen. Zirkelbezüge werden abgewiesen.
- Mitglieder mit Funktion: verantwortlich, Stellvertretung, zuständig, Mitarbeiter.
- Eskalationsziel je Einheit: Empfänger der dritten Eskalationsstufe. Fehlt es, wird die übergeordnete Einheit herangezogen, zuletzt die Personalabteilung.
- Mitglieder einer Einheit erhalten bei einer Weiterleitung an die Einheit die Aufgabe „Zur Sichtung“. Damit sie die Bewerbung öffnen und entscheiden können, brauchen sie zusätzlich eine Rolle mit Geltungsbereich „Nur zugewiesene Bewerbungen“ (z. B. Fachbereichsleitung).
- Einheiten ohne verantwortliche oder zuständige Person werden in der Übersicht markiert.
- **Anschrift und Kontakt** (seit 0.3.1): Straße, PLZ, Ort, Telefon, E-Mail und Internetseite (nur `http(s)://`). Bei Gesellschaften erscheinen diese Angaben im Kopf des Karriereportals (siehe 6, „Gesellschaft im Karriereportal“). Leere Felder werden nicht angezeigt.

### 4.1 Logos (ab 0.5.5)

Unter **sys → Organisation** stehen am Seitenende zwei Karten (Recht `system.settings.manage`; bis 0.5.4 lagen sie unter sys → Einstellungen):

- **Logo der Anwendung:** erscheint oben links in der Kopfzeile. PNG, JPEG oder WebP; der Dateiinhalt wird geprüft. **Entfernen** stellt das VAMIREO-Logo wieder her. Ohne eigenes Logo zeigt die Anwendung unverändert das Original-Logo. Das VAMIREO-Logo bleibt unabhängig davon in Software-Info, Handbuch und als App-Symbol sichtbar (Technische Anforderungen VAMIREO, TA-K01, TA-O02).
- **Logo des Karriereportals:** Ein dort hochgeladenes Bild (PNG, JPEG oder WebP, höchstens 1 MB, Inhalt wird geprüft) erscheint nur im Kopf des Karriereportals, z. B. das Logo der Gesellschaft. Ohne eigenes Portal-Logo zeigt das Portal das Logo der Anwendung. Hochladen und Entfernen werden im Audit-Protokoll festgehalten (`config.portal_logo.updated`, `config.portal_logo.reset`). Das Logo der Website bitte als Datei von der für die Website zuständigen Stelle beziehen; die Anwendung lädt keine Bilder von anderen Servern nach.
- **Bild der Seitennavigation im Karriereportal (ab 0.5.7):** optionales Bild über der linken Seitennavigation des Portals, z. B. das Symbol aus der Seitennavigation der Website (PNG, JPEG oder WebP, höchstens 1 MB, empfohlen etwa 120 × 120 Pixel). Es ist schmückend und wird Screenreadern nicht vorgelesen; auf dem Smartphone entfällt es. Audit: `config.portal_sidebar_image.updated`, `config.portal_sidebar_image.reset`.

## 5. LDAP/Active Directory

**Administration → LDAP/AD.** Änderungen wirken sofort, ohne Neustart.

| Feld | Hinweis |
|---|---|
| Aktiviert | Ohne Aktivierung ist nur die lokale Anmeldung möglich. |
| Modus | Active Directory (Kontostatus über `userAccountControl`) oder generisches LDAP |
| Server | Ein oder mehrere Domänencontroller. Der Name muss zum Serverzertifikat passen. |
| Port / Verschlüsselung | LDAPS (636) oder STARTTLS (389). Unverschlüsselt ist nicht möglich. |
| Base-DN, Bind-DN, Bind-Passwort | Das Bind-Passwort wird verschlüsselt gespeichert und nie wieder angezeigt („gesetzt“/„nicht gesetzt“). Leer lassen = unverändert. |
| Benutzerfilter | Platzhalter `{username}`, z. B. `(&(objectClass=user)(sAMAccountName={username}))` |
| Zugangsgruppe (DN) | Die **eine** Gruppe, deren Mitglieder sich anmelden dürfen |
| Verschachtelte Gruppen | Standard aus (OE-01). Im AD-Modus über `LDAP_MATCHING_RULE_IN_CHAIN`. |
| Attribute | Benutzername, stabile Verzeichnis-ID (AD: `objectGUID`), Vorname, Nachname, E-Mail |
| CA-Zertifikate | PEM, ein oder mehrere Zertifikate. Ungültige Eingaben werden abgewiesen. Eine Option zum Abschalten der Prüfung gibt es nicht. |
| Prüfintervall | Wie oft laufende LDAP-Sitzungen gegen das AD geprüft werden (Standard 300 s, 60–3600 s) |
| Zeitlimit | Verbindungs- und Antwortzeit je Anfrage (1–30 s) |

**Prüffunktionen** auf derselben Seite:

1. *Verbindung testen* – TLS-Aufbau, Zertifikat und Bind.
2. *Benutzer testen* – Sucht ein Konto und meldet Kontostatus und Gruppenmitgliedschaft; mit Passwort zusätzlich die Anmeldung.

**Verhalten im Betrieb:**

- Konto im AD deaktiviert oder aus der Gruppe entfernt → keine neue Anmeldung; bestehende Sitzungen enden spätestens nach dem Prüfintervall.
- AD nicht erreichbar → keine neue LDAP-Anmeldung; bestehende LDAP-Sitzungen werden nach Ablauf des Prüfintervalls gesperrt, bis das AD wieder antwortet. Lokale Konten (insbesondere der Administrator) funktionieren weiter.
- Es gibt keinen automatischen Rückfall von LDAP auf lokale Anmeldung. Die Kontoart wird auf der Anmeldeseite ausdrücklich gewählt.
- AD-Passwörter werden weder gespeichert noch protokolliert.

### 5.1 Windows-Anmeldung (Single Sign-on, ab 0.5.5)

Auf den **Terminalservern** und auf PCs der Domäne meldet der Browser die Person mit ihrer Windows-Anmeldung an (Kerberos über „Negotiate“). Eine erneute Passworteingabe entfällt. Dafür braucht es keinen zusätzlichen Anmeldedienst; die Anwendung prüft das Kerberos-Ticket selbst.

**Was geprüft wird:** wie bei der Passwortanmeldung per LDAP – Konto aktiv und nicht abgelaufen, Mitglied der Zugangsgruppe, intern nicht deaktiviert. Neue Personen erhalten keine Rechte. Sitzungen aus der Windows-Anmeldung werden im selben Intervall gegen das AD nachgeprüft. **Voraussetzung ist deshalb eine funktionierende LDAP-Anbindung (Abschnitt 5).**

**Was nicht geht (bewusst):**
- Administration per Windows-Anmeldung: Systemrechte haben nur lokale Konten (Abschnitt 1).
- NTLM: Wird abgewiesen. Funktioniert Kerberos nicht (z. B. Aufruf über die IP-Adresse statt über den Namen), erscheint die normale Anmeldeseite.
- Jedes Ticket gilt nur einmal (Schutz vor Wiedereinspielen).

**Einrichtung durch die IT (einmalig):**

1. **DNS-Name festlegen**, unter dem alle die Anwendung aufrufen, z. B. `recruiting.firma.local`. Kerberos funktioniert nur über diesen Namen, nicht über die IP-Adresse und nicht über einen CNAME, der auf einen anderen Namen zeigt (dann den Ziel-A-Eintrag verwenden).
2. **Dienstkonto im AD anlegen**, z. B. `svc-recruiting-http`: ohne Anmelderechte an Rechnern, Passwort läuft nicht ab. Unter *Konto* „Dieses Konto unterstützt Kerberos AES 256-Bit-Verschlüsselung“ aktivieren.
3. **SPN eintragen** (auf einem DC, als Domänen-Administrator):
   `setspn -S HTTP/recruiting.firma.local FIRMA\svc-recruiting-http`
4. **Keytab erzeugen** (nur AES, kein RC4):
   `ktpass /princ HTTP/recruiting.firma.local@FIRMA.LOCAL /mapuser FIRMA\svc-recruiting-http /crypto AES256-SHA1 /ptype KRB5_NT_PRINCIPAL /pass * /out recruiting.keytab`
   `ktpass` setzt dabei das Passwort des Dienstkontos neu. Die Keytab ist ein Schlüssel: nur verschlüsselt übertragen und nicht aufbewahren, wo andere sie lesen können.
5. **Keytab auf dem Server ablegen** als `secrets/kerberos.keytab` (Rechte wie die übrigen Secrets) und das Backend neu starten: `docker compose up -d backend`.
6. **sys → LDAP/AD → Windows-Anmeldung:** Realm eintragen (z. B. `FIRMA.LOCAL`), „Windows-Anmeldung einschalten“, speichern. Die Seite zeigt die Prinzipale und die Verschlüsselung der Keytab und nennt fehlende Voraussetzungen. Die Schlüssel selbst werden nie angezeigt.
7. **Browser auf den Terminalservern freigeben** (Gruppenrichtlinie), damit sie das Ticket senden:
   - **Edge und Chrome:** Richtlinie `AuthServerAllowlist` = `recruiting.firma.local` (Edge: *Microsoft Edge → HTTP-Authentifizierung*; Chrome: *Google Chrome → HTTP-Authentifizierung*). Alternativ die Adresse in die Zone „Lokales Intranet“ aufnehmen (*Internetsteuerung → Sicherheit → Site-zu-Zonen-Zuweisungsliste*, Wert 1).
   - **Firefox:** Richtlinie `Authentication → SPNEGO` = `recruiting.firma.local` (entspricht `network.negotiate-auth.trusted-uris`).

**Einstellungen:**

| Feld | Hinweis |
|---|---|
| Windows-Anmeldung einschalten | Aus = die Schaltfläche erscheint nicht, der Anmeldeendpunkt antwortet nicht. |
| Kerberos-Realm | Die Domäne in Großbuchstaben. Tickets aus anderen Realms werden abgewiesen. |
| Automatisch anmelden | An: Die Anmeldeseite versucht die Windows-Anmeldung sofort und leitet bei Erfolg direkt weiter. Aus: nur über die Schaltfläche „Mit Windows-Anmeldung anmelden“. Nach dem Abmelden wird im selben Browserfenster nicht automatisch neu angemeldet. |

Optional lässt sich in der `.env` mit `RECRUITING_KERBEROS_SERVICE_PRINCIPAL=HTTP/recruiting.firma.local@FIRMA.LOCAL` festlegen, dass nur genau dieser Prinzipal der Keytab angenommen wird.

**Fehlersuche:**
- *„Dieser Rechner hat kein Windows-Anmeldeticket gesendet“*: Browser-Richtlinie aus Schritt 7 fehlt, Aufruf nicht über den eingetragenen Namen, oder der Rechner ist nicht in der Domäne. Auf dem Terminalserver mit `klist` prüfen, ob ein Ticket für `HTTP/recruiting.firma.local` geholt wurde.
- *Windows-Anmeldung fehlgeschlagen*: Im Audit-Protokoll steht bei „Anmeldung fehlgeschlagen“ der Grund, z. B. `invalid_ticket` (Keytab passt nicht zum SPN oder die Schlüsselversion ist veraltet – nach erneutem `ktpass` die neue Keytab ablegen), `not_in_group`, `account_disabled`, `foreign_realm`, `ntlm_not_allowed`.
- Die Uhrzeit von Server und Domänencontrollern darf höchstens 5 Minuten abweichen (NTP).

## 6. Einstellungen

**Administration → Einstellungen**

| Einstellung | Standard | Bereich |
|---|---|---|
| Inaktivitäts-Zeitlimit der Sitzung | 30 min | 5–480 min |
| Maximale Sitzungsdauer | 10 h | 1–24 h |
| Zwei-Faktor-Pflicht für Systemrechte | immer an (nicht abschaltbar) | – |
| Fehlversuche bis zur Sperre (lokal) | 5 | 3–20 |
| Sperrdauer | 15 min | 1–1440 min |
| Fehlgeschlagene Anmeldungen je IP-Adresse in 15 Minuten | 20 | 5–1000 |
| Primärfarbe | `#0069b4` | `#RRGGBB` |
| Öffentliche Adresse der Anwendung | leer | z. B. `https://bewerbung.example.invalid`; Grundlage für Links in E-Mails, öffentliche Stellenlinks und QR-Codes. **Vor dem ersten Veröffentlichen eintragen.** Ohne diese Adresse werden interne E-Mails mit Link nicht versendet (Weiterleitung an Fachbereiche, neue Zuständigkeit, Erinnerungen); es erscheint nur der Hinweis in der Anwendung. Die Seite zeigt dann eine Warnung. |
| Name des Unternehmens | Lebenshilfe Harzkreis-Quedlinburg gGmbH | erscheint mittig in der Kopfzeile; Platzhalter `{{unternehmen}}`, wenn der Stelle keine Gesellschaft zugeordnet ist |
| Adressen von VAMIREO.doku, VAMIREO.erp, VAMIREO.project | leer | Einträge im Anwendungsumschalter der Seitennavigation; leer = ausgeblendet. Nur `http(s)://`-Adressen. VAMIREO.recruiting funktioniert ohne die anderen Anwendungen. |
| Maximale Größe je Datei | 20 MB | 1–50 MB |
| Maximale Gesamtgröße je Bewerbung | 50 MB | 1–200 MB (der Proxy begrenzt eine einzelne Anfrage auf 52 MB) |
| Maximale Anzahl Dateien | 10 | 1–30 |
| Mindestausfüllzeit des Formulars | 5 s | 0–120 s; schneller abgesendete Formulare gelten als automatisiert und werden abgewiesen |
| Gesellschaft im Karriereportal | automatisch | Gesellschaft, deren Name, Anschrift und Kontakt im Kopf des Karriereportals stehen (Daten aus 4). Ohne Auswahl die erste aktive Gesellschaft in alphabetischer Reihenfolge. Nur Einheiten vom Typ „Gesellschaft“ sind wählbar. |
| Überschrift der Stellenübersicht | Unsere Stellenangebote | 1–120 Zeichen; erste Überschrift im Karriereportal (seit 0.5.1) |
| Einleitung der Stellenübersicht | leer | formatierter Text mit dem Editor (siehe 15), z. B. Begrüßung, Vorstellung der Gesellschaft, Ermutigung von Menschen mit Beeinträchtigung zur Bewerbung. Leer = kurzer Standardsatz |
| Name, Anschrift und Kontakt im Kopf des Portals | ein | Aus = im Kopf steht nur das Logo, wie auf der Website (sinnvoll, wenn das Logo den Namen enthält) (seit 0.5.7) |
| Verweis „Startseite“, Verweise im Band, Seitennavigation (Überschrift, Verweise, Kästen), Verweise in der Fußzeile | leer | siehe 6.1 (seit 0.5.7) |
| Farbe der Stellenleisten | `#1a73ab` | `#RRGGBB`; auch Farbe der Überschriften und Schaltflächen im Portal. Weiße Schrift muss mindestens 4,5 : 1 Kontrast erreichen, sonst wird die Farbe mit Hinweis abgelehnt. Das Blau der bisherigen Website (`#1f82c0`) erreicht nur 4,19 : 1; `#1a73ab` ist die nächstliegende ausreichend dunkle Variante |
| Initiativbewerbungen | aus | Nur möglich, wenn eine zuständige Organisationseinheit gewählt ist (OE-31) |
| Bearbeitungsfrist für neue Bewerbungen | 3 Werktage | 1–30; Wochenenden und hinterlegte Feiertage zählen nicht |
| Absage anderweitig mitgeteilt | aus | Erlaubt den Abschluss als „Abgelehnt“ ohne E-Mail, wenn die Absage per Post, Telefon oder persönlich mitgeteilt wurde (T26) |
| Bewertungskriterien | Fachliche Qualifikation, Berufserfahrung, Persönlicher Eindruck (Vorschlag OE-34) | 1–10 eindeutige Kriterien, je höchstens 80 Zeichen; Skala 1–5 in der Akte, keine Gesamtpunktzahl |
| Mindestgruppengröße in Auswertungen | 5 | 2–50; kleinere Werte erscheinen als „< k“, Durchschnitte erst ab k Fällen (OE-26) |
| Aufbewahrung des Audit-Protokolls | 24 Monate | 6–120 Monate; Grundlage für `purge-audit-log` (siehe 7) |
| Update-Mitteilungen | ein | Alle Mitarbeitenden bei einer neuen Version per E-Mail informieren (siehe 17). Darunter steht, welche Version zuletzt wann an wie viele Personen gemeldet wurde. |

Die beiden Logos (Anwendung und Karriereportal) werden seit 0.5.5 unter **sys → Organisation** hochgeladen (siehe 4.1).

### 6.1 Karriereportal wie die Website (ab 0.5.7)

Damit das Portal die Stellenseite der Website ersetzen kann, tragen Sie unter **sys → Einstellungen → Karriereportal → Rahmen wie auf Ihrer Website** die Verweise der Website ein. Eine Zeile je Verweis im Format `Bezeichnung | Adresse`, in der Fußzeile optional mit Symbol: `Bezeichnung | Adresse | Symbol`.

| Bereich | Höchstens | Darstellung |
|---|---|---|
| Verweis „Startseite“ | 1 Adresse | links im hellblauen Band, mit Punkten davor |
| Verweise im Band | 6 | rechts im Band vor dem Suchkasten. Leer = „Stellenangebote“ und „Initiativbewerbung“ |
| Überschrift der Seitennavigation | 60 Zeichen | über den Verweisen der linken Spalte; zugleich Name der Navigation für Screenreader |
| Verweise der Seitennavigation | 15 | linke Spalte, rechtsbündig |
| Hervorgehobene Kästen | 3 | unter der Seitennavigation, mit Linien darüber und darunter (z. B. „Ansprechpartner“) |
| Verweise in der Fußzeile | 10 | braunes Band; Symbole: `frage`, `telefon`, `auto`, `fahne`, `dokument`, `info`, `paragraf`, `brief`, `haus`. Impressum und Datenschutz des Portals werden immer angehängt |

- **Zulässige Adressen:** `https://…`, `http://…`, ein Pfad auf diesem Server (`/…`) oder `mailto:…`. Andere Angaben (z. B. `javascript:`) werden abgelehnt. Formatfehler meldet die Seite mit Zeilennummer, bevor gespeichert wird.
- **Aktuelle Seite:** Ein Verweis auf das Portal selbst (Adresse dieses Servers mit `/karriere/`, z. B. `https://bewerbung.example.de/karriere/`) öffnet das Portal und ist als aktuelle Seite markiert, wie „Unsere Stellenangebote“ auf der Website.
- **Leere Bereiche** werden nicht angezeigt. Ohne Seitennavigation beginnt der Inhalt links bündig unter dem Logo.
- **Impressum und Datenschutz:** In der Fußzeile nicht noch einmal eintragen; das Portal hängt seine eigenen Seiten an (siehe 12).
- **Bild der Seitennavigation:** unter sys → Organisation (siehe 4.1).
- **Website verlinken:** Auf der Website verweisen Sie anschließend statt auf `stellenangebote.html` auf `https://<Adresse>/karriere/`. Das Portal lädt nichts von der Website nach; Schriften und Bilder liegen in der Anwendung.

Beispiel (fiktive Adressen):

```text
Aktuelles | https://www.example.org/aktuelles.html
Veranstaltungen | https://www.example.org/veranstaltungen.html
```

```text
Kontakt | https://www.example.org/kontakt.html | telefon
Anfahrt | https://www.example.org/anfahrt.html | auto
```

## 7. Audit-Protokoll

**Administration → Protokoll** (Recht `audit.read`)

- Erfasst u. a. Anmeldungen und Fehlversuche, Rollenvergaben und -entzüge, Benutzer-, Organisations-, LDAP- und Einstellungsänderungen sowie jeden Abruf einer Bewerbung.
- Einträge enthalten Akteur, Zeitpunkt, Aktion und Objektverweis, aber keine Passwörter und keine Bewerberinhalte.
- Einträge sind durch eine Hash-Kette verknüpft. Die Datenbankrolle der Anwendung darf Einträge nur anlegen, nicht ändern oder löschen. Die Schaltfläche „Integrität prüfen“ prüft die Kette. Auf der Kommandozeile geht das mit `recruiting-cli verify-audit`.
- **Filter** (seit 0.5.0): Aktion, Objekt-ID und Zeitraum (von/bis, Ortszeit Deutschland).
- **Export CSV** (Rechte `audit.read` und `audit.export`, ab Werk nur Datenschutzbeauftragte): exportiert die gefilterten Einträge, ohne Zeitraum die letzten 90 Tage, höchstens 100 000 Zeilen. Der Export selbst wird als `audit.exported` protokolliert.
- **Aufbewahrung** (SI-02): Einträge älter als die eingestellte Frist (Standard 24 Monate, siehe 6) entfernt der Befehl

  ```bash
  docker compose run --rm migrate recruiting-cli purge-audit-log --dry-run
  docker compose run --rm migrate recruiting-cli purge-audit-log
  ```

  `--dry-run` zeigt nur die Anzahl. Der Befehl braucht die Eigentümerrolle der Datenbank und läuft deshalb im Migrationscontainer. Er hinterlässt den Eintrag `audit.purged`; die Integritätsprüfung beginnt danach beim ältesten verbliebenen Eintrag. Die Löschung erfolgt bewusst manuell (OE-49).

## 8. Systeminformation

**Administration → System** zeigt Version, Umgebung, Datenbankversion, Migrationsstand und die Erreichbarkeit von Redis, aber keine Zugangsdaten.

## 9. E-Mail-Versand (SMTP)

**Administration → E-Mail** (Recht `system.smtp.manage`, nur Administration)

| Feld | Hinweis |
|---|---|
| Server, Port | Mailserver des Auftraggebers (OE-03) |
| Verbindungssicherheit | `STARTTLS` (Standard, meist Port 587), `TLS` (Port 465) oder „ohne Verschlüsselung – nur internes Relay“. Die letzte Option muss ausdrücklich bestätigt werden und erlaubt keine Anmeldung mit Benutzername und Passwort. |
| CA-Zertifikat (PEM) | optional; nötig, wenn das Serverzertifikat von einer internen CA stammt. Die Zertifikatsprüfung ist nicht abschaltbar. |
| Benutzername, Passwort | Das Passwort wird verschlüsselt gespeichert und nie angezeigt. Leer lassen = unverändert; „Passwort löschen“ entfernt es. |
| Absenderadresse, Absendername, Antwortadresse | Absenderadresse ist Pflicht, sobald der Versand aktiv ist |
| Zustellversuche, Zeitlimit | Standard 6 Versuche; Abstände 1 min, 5 min, 15 min, 1 h, 4 h |

**Testversand:** Schickt eine Testnachricht an eine frei wählbare Adresse und meldet Erfolg oder den Fehler des Servers. Der Test wird protokolliert.

**Verhalten im Betrieb:** E-Mails werden zusammen mit dem fachlichen Vorgang gespeichert und anschließend vom Hintergrunddienst versendet. Fällt der Mailserver aus, bleibt die Bewerbung gespeichert und der Versand wird wiederholt. Nach dem letzten Versuch erscheint die Nachricht in der Bewerbung als „fehlgeschlagen“, und die zuständige Personalabteilung erhält eine Aufgabe. Dort kann sie die Nachricht mit „Erneut versuchen“ erneut einreihen.

**Kalenderdateien (ab 0.4.0):** Einladungen, Terminverschiebungen und Terminabsagen tragen eine Kalenderdatei `termin.ics` als Anhang (Typ `text/calendar`). Die **Absenderadresse** steht darin als Organisator; ohne Absenderadresse wird der Termin nur als Veröffentlichung ohne Organisator verschickt. Jeder Termin hat eine feste Kennung; jede Änderung erhöht die Versionsnummer, damit Kalenderprogramme den Termin aktualisieren. Anhänge an Bewerbende sind ausschließlich diese Kalenderdateien.

## 10. E-Mail-Vorlagen

**Administration → Vorlagen** (Recht `config.templates.manage`; Standardrolle Personalabteilung)

- Vorlagen an Bewerbende: Eingangsbestätigung, Eingangsbestätigung Initiativbewerbung, Unterlagenanforderung, Einladung, Terminverschiebung, Terminabsage, Absage, Zusage, Zwischenbescheid und (ab 0.5.6) „Bundesfreiwilligendienst: Hinweis auf die externe Stelle“. Interne Vorlagen: Eingangsbenachrichtigung, interne Weiterleitung, interne Zuweisung (neue Zuständigkeit), interner Gesprächstermin, Erinnerung und Eskalation.
- Zusätzliche Platzhalter ab 0.3.0: `termin`, `dauer`, `ort`, `angeforderte_unterlagen`, `rueckmeldefrist` sowie nur intern `aufgabe`, `frist`, `stufe`. Ab 0.4.0: `gespraechsdatum` (gleich `termin`), `gespraechsort` (gleich `ort`; enthält bei Videogesprächen auch den Link), `videolink`, `eintrittsdatum`.
- Vor dem Versand von Unterlagenanforderung, Einladung, Terminverschiebung, Terminabsage, Absage, Zusage und Zwischenbescheid sieht die bearbeitende Person eine Vorschau und kann Betreff und Text anpassen.
- **Vorschau mit Beispieldaten (ab 0.4.0):** Unter jeder Vorlage zeigt „Vorschau mit Beispieldaten“ den aktuell eingegebenen (noch nicht gespeicherten) Text mit fiktiven Werten, z. B. „Erika Musterfrau“. Dabei gelten dieselben Prüfungen wie beim Speichern (unbekannte Platzhalter, interne Platzhalter, fehlende Pflichtplatzhalter).
- Platzhalter in doppelten geschweiften Klammern, z. B. `{{vorname}}`. Verfügbar: `vorname`, `nachname`, `stellenbezeichnung`, `bewerbungsnummer`, `unternehmen`, `eingangsdatum`, `ansprechpartner`, `link` (nur interne Nachrichten). Unbekannte Platzhalter und interne Platzhalter in Vorlagen an Bewerbende werden beim Speichern abgewiesen. Pflichtplatzhalter einer Vorlage (z. B. `{{bewerbungsnummer}}` in der Eingangsbestätigung) dürfen nicht entfernt werden.
- Jede Änderung erhöht die Version. Versendete Nachrichten merken sich die verwendete Version.
- **Hinweis auf die externe Stelle (ab 0.5.6) – vor der ersten Nutzung vervollständigen:** Die Vorlage enthält den Platzhaltertext „‹Kontaktdaten der externen Stelle hier eintragen (sys → E-Mail-Vorlagen)›“. Ersetzen Sie ihn durch Name, Anschrift, Telefon, E-Mail und Internetseite der externen Stelle(n), mit der bzw. denen ein Vertrag besteht; mehrere Stellen untereinander. Solange der Platzhalter im Text steht, wird die Nachricht nicht versendet. Die Verträge selbst werden in der Anwendung nicht gespeichert. Die Vorlage steht in der Akte nur bei Bewerbungen mit der Rubrik „Bundesfreiwilligendienst“ zur Auswahl (Benutzerhandbuch 5.16).
- Nachrichten an Bewerbende enthalten nie interne Links und keine Anhänge außer der Kalenderdatei eines Gesprächstermins.
- Die internen Terminmails an Teilnehmende nennen nur Bewerbungsnummer, Zeit und Ort – nie den Namen der Bewerberin bzw. des Bewerbers.

## 11. Bewerbungsformular

**Administration → Formularfelder** (Recht `config.form.manage`; Standardrolle Personalabteilung)

- Fest vorgegeben sind Name, E-Mail-Adresse, Telefon, Anschrift, frühester Eintritt, gewünschte Wochenstunden, Anschreiben und Unterlagen.
- Zusätzliche Felder: Typ Text, mehrzeiliger Text, Datum, Zahl, Auswahl oder Kontrollkästchen; wahlweise Pflichtfeld, mit Hilfetext und Reihenfolge. Der technische Schlüssel ist nach dem Anlegen nicht mehr änderbar. Felder werden deaktiviert statt gelöscht, damit vorhandene Angaben lesbar bleiben.
- Ob ein Lebenslauf Pflicht ist, wird je Stelle festgelegt.
- Zulässige Dateitypen: PDF, DOCX, JPEG und PNG. Der Typ wird am Dateiinhalt geprüft, nicht an der Endung. Jede Datei wird von ClamAV geprüft; befallene Dateien landen in Quarantäne und sind nicht abrufbar. Nicht abgesendete Uploads werden nach 6 Stunden gelöscht.

## 12. Datenschutz und Impressum

**sys → Bewerbungseingang → Datenschutz und Impressum** (Recht `config.privacy_notices.manage`; Standardrolle Datenschutzbeauftragter. Administratoren und Personalabteilung haben das Recht standardmäßig nicht; es kann einer Rolle unter „Rollen und Rechte“ hinzugefügt werden.)

- Drei getrennte Texte: **Datenschutzhinweise im Karriereportal**, **Datenschutzhinweise bei schriftlichen und persönlichen Bewerbungen** (manuelle Erfassung) und **Impressum des Karriereportals**.
- Bearbeitet wird im Editor (siehe 15). Mindestens 50 Zeichen.
- Jede Veröffentlichung ist eine neue, unveränderliche Fassung. Frühere Fassungen lassen sich unter „Frühere Fassungen“ aufklappen und lesen. Jede Bewerbung speichert, welche Datenschutzfassung angezeigt wurde.
- Ein Text kann als „Entwurf – nicht freigegeben“ gekennzeichnet werden. Das Portal zeigt den Hinweis dann sichtbar an. Bis der Auftraggeber den endgültigen Datenschutztext liefert (OE-09), ist nur ein solcher Entwurf hinterlegt.
- **Karriereportal:** Die Fußzeile jeder Portalseite verlinkt „Impressum“ (`/karriere/impressum`) und „Datenschutz“ (`/karriere/datenschutz`, aktuelle Portalfassung). Solange kein Impressum veröffentlicht ist, fehlt der Link „Impressum“; die Seite weist darauf hin. **Vor dem Produktivbetrieb ein Impressum veröffentlichen.**
- Fassungen von vor 0.3.1 waren reiner Text. Sie bleiben unverändert gespeichert und werden bei der Anzeige in Absätze umgewandelt.

## 13. Feiertage

**sys → System → Feiertage** (Recht `system.holidays.manage`)

- Feiertage zählen bei allen Fristen in Werktagen nicht mit: Bearbeitungsfrist, Rückmeldefrist der Weiterleitung, Aufgabenfristen, Eskalationsstufen.
- Vorbelegt sind die gesetzlichen Feiertage in Sachsen-Anhalt für 2025 bis 2035 (einschließlich Heilige Drei Könige und Reformationstag). Betriebliche freie Tage, etwa Heiligabend, können ergänzt werden. Jede Änderung wird protokolliert.
- Ab 2036 müssen die Feiertage nachgetragen werden.

## 14. Fristen und Eskalation

**sys → Bewerbungseingang → Fristen und Eskalation** (Recht `config.escalation.manage`)

Je Aufgabenart (z. B. Eingang prüfen, Zur Sichtung, Einladung freigeben, Wiedervorlage; ab 0.4.0 auch „Abschließende Entscheidung nach dem Gespräch“):

| Feld | Standard | Bedeutung |
|---|---|---|
| Frist | 3 Werktage | Fälligkeit neuer Aufgaben dieser Art, sofern keine eigene Frist angegeben ist |
| Stufe 1 | 3 Werktage | Erinnerung an die zuständige Person bzw. die Mitglieder der Einheit |
| Stufe 2 | 5 Werktage | Erinnerung zusätzlich an die Personalabteilung |
| Stufe 3 | 10 Werktage | Eskalation an das Eskalationsziel der Organisationseinheit (siehe 4) |
| Eskalation aktiv | an | aus = keine Erinnerungen für diese Aufgabenart |

- Die Stufen zählen ab Anlage der Aufgabe und müssen aufsteigend sein.
- Ein stündlicher Hintergrundjob prüft offene Aufgaben und fällige Wiedervorlagen. Jede Stufe wird je Aufgabe genau einmal ausgelöst, auch wenn der Job wiederholt läuft. Erledigte Aufgaben und beendete Verfahren lösen nichts mehr aus.
- Erinnerungen erscheinen als Benachrichtigung und, wenn SMTP eingerichtet und die öffentliche Adresse gesetzt ist, als interne E-Mail mit Link.

## 15. Editor für formatierten Text

Seit 0.3.1 gibt es für längere Texte einen Editor mit Werkzeugleiste: Stellentexte (Aufgaben und Beschreibung, Anforderungen), die persönliche Nachricht bei der manuellen Erfassung, Datenschutzhinweise und Impressum.

- Formate: Überschrift, Zwischenüberschrift, fett, kursiv, unterstrichen, Aufzählung, nummerierte Liste, Zitat, Link (`https://`, `http://`, `mailto:`), Rückgängig/Wiederholen. Tastenkürzel wie Strg+B (fett) und Strg+I (kursiv) funktionieren.
- **Serverseitige Bereinigung:** Gespeichert wird nur, was die Positivliste erlaubt (Bibliothek `nh3`). Skripte, Ereignisattribute, Stile, Farben, Bilder, Tabellen und eingebettete Inhalte werden entfernt, auch wenn sie per Kopieren und Einfügen oder direkt über die Schnittstelle kommen. Links erhalten `rel="noopener noreferrer nofollow"`.
- Bewerbende geben ihre Nachricht im Portal weiterhin als reinen Text ein; sie wird maskiert gespeichert und kann kein HTML enthalten.
- E-Mail-Vorlagen bleiben reiner Text, weil E-Mails als Text versendet werden.

## 16. Software-Info und Handbuch

**sys → Info** (für alle angemeldeten Personen)

- **Software-Info:** installierte Version, Projektstatus und die Änderungen je Version. Quelle sind `VERSION`, `docs/ENTWICKLUNGSPLAN.md` und `CHANGELOG.md` im Repository; die Inhalte werden beim Bau des Images übernommen und passen damit immer zur installierten Version.
- **Handbuch:** Benutzerhandbuch und dieses Administrationshandbuch mit Inhaltsverzeichnis, ebenfalls beim Bau aus `docs/` übernommen. Verweise auf weitere Projektdateien erscheinen dort als Text. Seit 0.5.5 mit **Suche** über beide Handbücher und **Druckansicht** (Schaltfläche „Drucken“, auch „Als PDF speichern“). Die Suche läuft vollständig im Browser; es werden keine Suchbegriffe an den Server gesendet oder protokolliert.
- Die technische Seite **Systeminformationen** (Recht `system.info.read`) bleibt davon getrennt.

## 17. Update-Mitteilungen per E-Mail

Seit 0.3.1 informiert VAMIREO.recruiting alle Mitarbeitenden per E-Mail, sobald eine neue Version läuft.

- **Empfänger:** alle aktiven Benutzerkonten mit E-Mail-Adresse, lokal und aus dem AD, unabhängig von Rollen. Deaktivierte Konten und Konten ohne E-Mail-Adresse erhalten nichts.
- **Inhalt:** Betreff „VAMIREO.recruiting ‹Version›: Neuerungen“, persönliche Anrede und die Änderungen der Version aus dem Changelog – derselbe Text wie unter sys → Info → Software-Info, als reiner Text. Wurden beim Update Versionen übersprungen, enthält die Mitteilung alle Versionen seit der zuletzt gemeldeten. Ist die Basisadresse gesetzt (6), steht ein Link auf die Software-Info darunter. Die Mitteilung enthält keine Bewerberdaten.
- **Zeitpunkt:** Der Hintergrunddienst prüft beim Start und danach alle 5 Minuten. Jede Version wird **genau einmal** gemeldet, jede Person erhält sie höchstens einmal – auch nach Neustarts. Nach einem Rückgriff auf eine ältere Version wird nichts versendet.
- **Voraussetzung:** Der E-Mail-Versand (9) ist eingerichtet und aktiv. Solange er aus ist, wird gewartet; sobald er eingeschaltet wird, geht die Mitteilung für die laufende Version hinaus.
- **Abschalten:** sys → Einstellungen → „Update-Mitteilungen“. Wird die Option später wieder eingeschaltet, geht die Mitteilung für die laufende Version hinaus, falls diese noch nicht gemeldet wurde.
- **Nachweis:** Die Nachrichten laufen wie alle E-Mails über die Versandwarteschlange mit Wiederholungen (9). Der Versand der Mitteilung wird im Audit-Protokoll als `release.notified` mit Version und Anzahl der Empfänger festgehalten.
- **Erstes Update auf 0.3.1:** Da die Funktion mit 0.3.1 neu ist, erhalten alle Mitarbeitenden nach dem Einspielen von 0.3.1 die Mitteilung zu 0.3.1. Wer das nicht möchte, schaltet die Option **vor** dem Start der Hintergrunddienste ab – oder gleich nach dem Update, solange der Versand noch nicht aktiv ist.

## 18. Aufbewahrung und Löschung

**sys → Datenschutz → Aufbewahrung und Löschung** (Recht `config.retention.manage`, ab Werk Datenschutzbeauftragte)

| Regel | Standard | Beginn der Frist |
|---|---|---|
| Nach Absage | 6 Monate | Absage (vom Auftraggeber am 10.12.2026 bestätigt, OE-08) |
| Nach Rückzug | 6 Monate | Rückzug |
| Nach administrativem Abschluss | 6 Monate | Abschluss |
| Nach Einstellung | 3 Monate | Eintrittsdatum; die Unterlagen gehen außerhalb des Systems in die Personalakte |
| Bewerberpool | 12 Monate | Erteilung der Einwilligung (Gültigkeit) |

- Fristen 1–120 Monate, mit Beschreibung. Eine Änderung gilt für Verfahren, die **danach** abgeschlossen werden; bereits berechnete Löschdaten bleiben (OE-50). Jede Änderung steht im Audit-Protokoll.
- **Tägliche Löschroutine** um 02:17 Uhr (Hintergrunddienst `beat` und `worker`): lässt abgelaufene Pool-Einwilligungen enden, legt fällige Löschsperren zur Prüfung vor (Aufgabe und Benachrichtigung) und löscht jede Bewerbung, deren Löschdatum erreicht ist, sofern keine Löschsperre und keine gültige Pool-Einwilligung besteht. Bewerbungen mit ausstehendem Versand werden übersprungen.
- **Gelöscht werden** die Bewerbung mit Unterlagen (Dateien im Volume `documents`), Notizen, Bewertungen, Nachrichten, Terminen, Aufgaben, Einwilligungen und Pool-Eintrag. Erhalten bleiben ein **Löschnachweis** (Bewerbungsnummer, Zeitpunkt, Art, Regel, Anzahl gelöschter Elemente; OE-25) und anonymisierte Kennzahlen für die Auswertungen (Monat, Stelle, Einheit, Herkunft, Status, Dauer – ohne Namen oder Kontaktdaten).
- **Löschjournal:** Jede Löschung wird zusätzlich in das Volume `deletion_journal` geschrieben (nur Kennung, Art, Zeitpunkt). Das Volume gehört **nicht** in dasselbe Backup wie die Datenbank. Nach einer Wiederherstellung aus einem Backup werden damit alle seither erfolgten Löschungen erneut angewendet (AT-31):

  ```bash
  docker compose exec backend recruiting-cli reapply-deletions
  docker compose exec backend recruiting-cli run-retention
  ```

  `run-retention` führt die tägliche Routine sofort aus. Die vollständigen Backup- und Restore-Skripte folgen in Phase 6.
- **Löschübersicht** (Menü recruiting, Recht `retention.read`): anstehende Löschungen und Löschnachweise, siehe Benutzerhandbuch 5.15.
- **Update auf 0.5.0:** Die Migration setzt auch für bereits beendete Verfahren ein Löschdatum. Liegt es in der Vergangenheit, löscht die nächste Routine diese Bewerbungen. Vor dem Update bzw. vor 02:17 Uhr in der Löschübersicht (Zeitraum 30 Tage) prüfen und bei Bedarf eine Löschsperre anlegen.

## 19. Beteiligung und Freigaben

**sys → Datenschutz → Beteiligung und Freigaben** (Recht `config.approvals.manage`, ab Werk Personalabteilung)

Eine Regel legt fest, welche Rolle vor der Zusage zu beteiligen ist (BET-01, OE-10):

| Feld | Bedeutung |
|---|---|
| Bezeichnung | z. B. „Anhörung Betriebsrat“ |
| Beteiligte Rolle | Nur Rollen mit dem Recht „Freigaben entscheiden“ (`approval.decide`), ab Werk Geschäftsführung und Interessenvertretung |
| Gilt für | Gesamte Organisation oder eine Einheit einschließlich untergeordneter Einheiten (maßgeblich ist die Einheit der Bewerbung) |
| Erforderlich | Die Zusage ist erst nach erteilter Freigabe möglich. Ohne Haken ist die Beteiligung nur Information. |
| Aktiv | Inaktive Regeln erzeugen keine neuen Anfragen |

- Die Anfragen entstehen beim Schritt **Entscheidungsfindung beginnen** (T19). Alle Personen der Rolle erhalten eine Benachrichtigung; entschieden wird von einer Person.
- Damit Beteiligte die Bewerbung sehen, brauchen sie die Rolle mit dem Geltungsbereich **Beteiligung** (3.2) – oder einen weiteren Geltungsbereich, falls sie ohnehin Zugriff haben sollen.
- Eine Regel, zu der schon Anfragen bestehen, lässt sich nicht löschen, nur deaktivieren.
- Änderungen gelten für künftige Anfragen; bereits erzeugte Anfragen bleiben unverändert.

## 20. E-Mail-Eingang (Bewerbungspostfach, IMAP)

Seit 0.5.2 holt die Anwendung E-Mails aus einem Bewerbungspostfach (z. B. `bewerbung@meine-lebenshilfe.de`) ab. Die Personalabteilung sichtet sie unter **Arbeitsbereich → E-Mail-Eingang** und übernimmt sie per Klick als Bewerbung, ordnet sie einer bestehenden Bewerbung zu oder verwirft sie (Benutzerhandbuch 4.5). Es wird **nichts automatisch** als Bewerbung angelegt, bewertet oder beantwortet.

**sys → Bewerbungseingang → E-Mail-Eingang (Postfach)** (Recht `system.mail_intake.manage`, ab Werk Administrator). Die Administration richtet nur die Verbindung ein; Nachrichten sieht sie nicht.

| Feld | Hinweis |
|---|---|
| Server, Port | Interner Mailserver. Bei **Kopano** ist das der IMAP-Dienst `kopano-gateway`: IMAPS meist Port 993, IMAP mit STARTTLS meist Port 143. Der Server muss vom Backend-Container aus erreichbar sein. |
| Verbindungssicherheit | `IMAPS` (TLS ab Verbindungsbeginn, Standard) oder `STARTTLS`. Unverschlüsselte Verbindungen werden nicht angeboten; die Zertifikatsprüfung (Name und Kette, TLS ab 1.2) ist nicht abschaltbar. |
| Eigene Zertifizierungsstelle (PEM) | nötig, wenn das Serverzertifikat von einer internen CA stammt; sonst gilt der Zertifikatsspeicher des Containers. |
| Benutzername, Passwort | Zugang zum Bewerbungspostfach. Das Passwort wird verschlüsselt gespeichert und nie angezeigt; leer lassen = unverändert. Empfehlung: ein eigenes Konto bzw. Delegationsrecht nur für dieses Postfach. |
| Eingangsordner | Standard `INBOX` |
| Nach dem Abruf | **Verschieben** in einen Ordner (Standard `VAMIREO-uebernommen`, wird bei Bedarf angelegt) oder **Löschen** im Postfach. Beim Verschieben bleibt die E-Mail im Postfach erhalten und unterliegt dort Ihren Regeln für das Postfach – die Löschfristen der Anwendung greifen dort nicht. Beim Löschen liegt die E-Mail danach nur noch in der Anwendung. |
| Zeitlimit | Sekunden je Serveranfrage (Standard 30) |
| Bewerbungspostfach abrufen | schaltet den Abruf ein oder aus |

**Hinweis zu Kopano:** Bietet `kopano-gateway` kein Zertifikat an (Dateien aus `ssl_certificate_file`/`ssl_private_key_file` fehlen), ist nur unverschlüsseltes IMAP möglich; VAMIREO meldet sich dann nicht an. Manche Gateway-Versionen nehmen STARTTLS an, nennen es aber nicht in ihrer Fähigkeitenliste – VAMIREO meldet dann „Der Server bietet kein STARTTLS an“. In diesem Fall IMAPS einschalten (`imaps_listen = *%eth0:993` in `/etc/kopano/gateway.cfg`, Gateway neu starten) und in VAMIREO „IMAPS (Port 993)“ wählen. IMAP muss für das Konto freigeschaltet sein (`kopano-admin --details <konto>` zeigt `imap` unter `PR_EC_ENABLED_FEATURES`; bei Konten aus dem AD über das Attribut `kopanoEnabledFeatures`).

**Verbindung testen** meldet sich an, öffnet den Eingangsordner und meldet die Anzahl der Nachrichten – ohne etwas abzuholen. **Jetzt abrufen** stößt einen Abruf sofort an; die Statuskarte zeigt Zeitpunkt und Ergebnis des letzten Abrufs und die Zahl der offenen Nachrichten.

**Verhalten im Betrieb**

- Der Hintergrunddienst ruft alle **2 Minuten** bis zu 50 Nachrichten ab. Jede Nachricht wird erst gespeichert und danach im Postfach verschoben bzw. gelöscht; bricht die Verbindung dazwischen ab, verhindert ein Abgleich über die Message-ID, dass sie doppelt erscheint.
- Anhänge unterliegen denselben Regeln wie Uploads im Portal (Dateitypen, Anzahl und Größe aus sys → Einstellungen) und werden auf Viren geprüft. Nicht zulässige Anhänge werden nicht gespeichert, sondern nur mit Dateiname und Grund vermerkt. Nachrichten, die größer sind als die zulässige Gesamtgröße der Uploads (zuzüglich Puffer für die Kodierung), werden nur mit Absender und Betreff übernommen; im Modus „Löschen“ bleiben sie im Postfach liegen und werden nicht erneut abgeholt.
- Fehler (Anmeldung, Zertifikat, Ordner) erscheinen in der Statuskarte. Die Meldungen enthalten keine Zugangsdaten und keine Inhalte.
- Das Audit-Protokoll vermerkt jede abgeholte Nachricht (Anzahl der übernommenen und abgelehnten Anhänge), Änderungen der Postfach-Einstellungen sowie das Öffnen, Übernehmen, Zuordnen, Verwerfen und Zurückholen von Nachrichten – ohne Absender oder Betreff.
- **Löschung:** Verworfene Nachrichten werden 30 Tage nach dem Verwerfen gelöscht. Nach dem Übernehmen oder Zuordnen werden Text und nicht gewählte Anhänge sofort gelöscht; der verbleibende Vermerk ohne Inhalt nach 30 Tagen. Die tägliche Bereinigung läuft um 02:47 Uhr. Offene, unbearbeitete Nachrichten bleiben bis zur Bearbeitung (OE-52).

**Rechte:** Die Sichtung erfordert das Recht `application.mail_intake` (ab Werk Personalabteilung; mit Version 0.5.2 auch der bestehenden Rolle zugewiesen). Der E-Mail-Eingang ist für alle Inhaber dieses Rechts gemeinsam und **nicht** nach Zuständigkeitsbereichen getrennt, weil eine E-Mail vor dem Übernehmen noch keiner Stelle oder Einheit zugeordnet ist. Geben Sie das Recht daher nur Personen, die alle Eingänge des Postfachs sehen dürfen. Übernehmen erfordert zusätzlich `application.create_manual`, Zuordnen `application.documents.upload` für die jeweilige Bewerbung.

**Test:** Der Abruf ist automatisiert nur gegen einen simulierten IMAP-Server (Teststack, Dienst `test-imap`) geprüft. Ein Test mit dem Kopano-Postfach ist Teil der Abnahme beim Auftraggeber: Test-E-Mail mit fiktiven Angaben an das Postfach senden, „Verbindung testen“, „Jetzt abrufen“, im E-Mail-Eingang prüfen und verwerfen.
