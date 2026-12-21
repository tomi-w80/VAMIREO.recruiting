# Benutzerhandbuch – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.5.7 (Phasen 1 bis 5, Korrektur 7) |
| Stand | 17.12.2026 |
| Zielgruppe | Personalabteilung und weitere berechtigte Mitarbeitende; Abschnitt 2 beschreibt das Portal aus Sicht der Bewerbenden |
| Umfang | Anmeldung, Bewerberportal, Stellen, Bewerbungseingang, manuelle Erfassung, Bewerberakte und Bewerbungsablauf (Prüfung, Weiterleitung, Entscheidung, Freigabe, Wiedervorlage), Übersicht, Tafel und Kalender, Aufgaben und Benachrichtigungen, Editor für formatierten Text, Software-Info und Handbuch, Vorstellungsgespräche mit Kalenderdatei, Zusage und Einstellung, Kommunikationsverlauf; ab 0.5.0 Beteiligung und Freigaben, Bewerberpool mit Einwilligung, Datenschutz in der Akte (Löschdatum, Löschsperre, Einschränkung, Datenauskunft, vorzeitige Löschung), Auswertungen und Löschübersicht; ab 0.5.2 E-Mail-Eingang (Bewerbungen aus dem Bewerbungspostfach übernehmen); ab 0.5.6 Rubrik Bundesfreiwilligendienst und Signaturen der Ansprechpartner. |

Administrative Einstellungen (Benutzer, Rollen, LDAP, E-Mail, Vorlagen, Formular, Datenschutz und Impressum, Feiertage, Fristen und Eskalation, Aufbewahrungsfristen, Beteiligungsregeln) beschreibt `ADMINISTRATION.md` (Administrationshandbuch). Beide Handbücher sind in der Anwendung unter **sys → Info → Handbuch** abrufbar und werden mit jeder neuen Version fortgeschrieben.

## 1. Anmeldung und Startseite

- Die interne Oberfläche ist unter `https://<Adresse>/app/` erreichbar. Auf der Anmeldeseite wählen Sie **Unternehmenskonto** (Ihr Windows-/Active-Directory-Konto) oder **Lokales Konto** (nur für ausdrücklich eingerichtete Konten, z. B. Notfall-Administration).
- **Windows-Anmeldung (ab 0.5.5, wenn eingerichtet):** Auf dem Terminalserver und auf PCs der Domäne werden Sie ohne Passworteingabe angemeldet – entweder sofort beim Öffnen der Seite oder über die Schaltfläche **„Mit Windows-Anmeldung anmelden“**. Klappt das nicht (z. B. auf einem privaten Gerät), melden Sie sich wie gewohnt mit Benutzername und Passwort an. Nach dem Abmelden bleiben Sie im selben Browserfenster abgemeldet, bis Sie die Schaltfläche wieder nutzen.
- **Administrationskonten** sind immer lokale Konten und melden sich immer mit Zwei-Faktor-Anmeldung an.
- Was Sie sehen, hängt von Ihren Rollen und deren Geltungsbereich ab. Ein neues Konto hat zunächst keine Rechte; die Rollen vergibt die Administration.
- Die **Startseite** (Übersicht) zeigt Ihre offenen Aufgaben und Benachrichtigungen. Sie aktualisiert sich jede Minute. Überfällige Aufgaben sind markiert. „Als erledigt markieren“ schließt eine Aufgabe; „Alle als gelesen markieren“ leert die Benachrichtigungen.
- Nach 30 Minuten ohne Aktivität werden Sie automatisch abgemeldet (Standardwert).

### 1.1 Aufbau der Oberfläche

Die Oberfläche folgt dem Design der übrigen VAMIREO-Anwendungen.

**Kopfzeile**

- links das Logo (führt zur Übersicht), in der Mitte der Name des Unternehmens,
- **Glocke:** Benachrichtigungen; eine rote Zahl zeigt ungelesene Einträge. Ein Klick öffnet die letzten Benachrichtigungen mit Link zur jeweiligen Bewerbung.
- **Zahnrad:** Benutzereinstellungen (siehe 1.2),
- **Profilbild und Name:** Benutzermenü mit Benutzereinstellungen, Wechsel zwischen hellem und dunklem Design und Abmelden.

Menüs der Kopfzeile schließen mit der Escape-Taste oder einem Klick daneben.

**Seitennavigation**

- Oben der **Anwendungsumschalter**: „recruiting“ ist der fachliche Bereich, „sys“ die Verwaltung. In „sys“ sehen alle die Gruppe **Info** mit Software-Info und Handbuch (siehe 1.3); Verwaltungsseiten nur mit dem jeweiligen Recht. Hat die Administration die Adressen von VAMIREO.doku, VAMIREO.erp oder VAMIREO.project hinterlegt, erscheinen diese Anwendungen ebenfalls.
- Darunter die Menüpunkte. Je nach Recht erscheinen seit 0.5.0 zusätzlich **Bewerberpool** (in der Gruppe Bewerbungen), **Auswertungen** und **Löschübersicht**. **Bewerbungen** und **Stellen** sind Gruppen, die sich per Klick auf- und zuklappen lassen; die Gruppe der aktuellen Seite ist aufgeklappt. Der aktuelle Eintrag ist farbig hinterlegt und links markiert.
- Auf schmalen Bildschirmen (Smartphone) ist die Navigation eingeklappt und öffnet sich über die Schaltfläche „Navigation“ links in der Kopfzeile.

### 1.2 Benutzereinstellungen

Über das Zahnrad oder das Benutzermenü erreichbar:

- **Profil:** Name, Benutzername, E-Mail-Adresse und Kontotyp. Bei Unternehmenskonten kommen Name und E-Mail-Adresse aus dem Active Directory.
- **Profilbild:** freiwillig, PNG, JPG oder WEBP bis 1 MB. Es erscheint in Ihrer Kopfzeile und ist für andere Mitarbeitende sichtbar, etwa in der Akte, wenn Ihnen oder Ihrem Fachbereich eine Bewerbung weitergeleitet wurde, bei Entscheidungen, Notizen und Wiedervorlagen (Entscheidung OE-32). Ohne Bild werden Ihre Initialen angezeigt. „Bild entfernen“ löscht es vollständig.
- **Darstellung:** helles oder dunkles Design. Die Einstellung gilt für diesen Browser. Kopfzeile und Seitennavigation bleiben immer im VAMIREO-Design.
- **Passwort ändern** (nur lokale Konten) und **Zwei-Faktor-Anmeldung**.

### 1.3 Software-Info und Handbuch

Unter **sys → Info**, für alle angemeldeten Personen:

- **Software-Info:** installierte Version, aktueller Entwicklungsstand und was sich in jeder Version geändert hat (neueste Version aufgeklappt).
- **Handbuch:** dieses Benutzerhandbuch und das Administrationshandbuch, jeweils mit Inhaltsverzeichnis zum Springen. Das Handbuch passt immer zur installierten Version.
  - **Suchen (ab 0.5.5):** Das Feld „Im Handbuch suchen“ durchsucht beide Handbücher gleichzeitig. Mehrere Wörter müssen alle im selben Abschnitt vorkommen; Groß- und Kleinschreibung spielt keine Rolle. Die Trefferliste zeigt Abschnitt, Handbuch und einen Ausschnitt mit hervorgehobenem Suchwort; ein Klick springt zum Abschnitt, auch in das andere Handbuch.
  - **Drucken (ab 0.5.5):** Die Schaltfläche **Drucken** öffnet den Druckdialog des Browsers. Gedruckt wird nur der Text des gewählten Handbuchs, ohne Navigation, Suche und Inhaltsverzeichnis, mit der Versionsnummer oben. Über „Als PDF speichern“ im Druckdialog entsteht eine PDF-Datei.
- **Update-Mitteilung per E-Mail:** Nach jedem Update erhalten Sie einmal eine E-Mail „VAMIREO.recruiting ‹Version›: Neuerungen“ mit denselben Änderungen wie in der Software-Info – sofern für Ihr Konto eine E-Mail-Adresse hinterlegt ist. Die Administration kann diese Mitteilungen abschalten.

### 1.4 Texte formatieren (Editor)

Längere Texte – Stellenausschreibungen, die persönliche Nachricht bei der manuellen Erfassung sowie Datenschutzhinweise und Impressum – bearbeiten Sie in einem Editor mit Werkzeugleiste:

| Schaltfläche | Wirkung |
|---|---|
| F, K, U | fett, kursiv, unterstrichen (auch Strg+B, Strg+I, Strg+U) |
| große und kleine Überschrift | Überschrift bzw. Zwischenüberschrift |
| Aufzählung, nummerierte Liste | Listen; Tab rückt einen Listenpunkt ein, Umschalt+Tab aus |
| „“ | Zitat |
| Link | Adresse eingeben (`https://…` oder `mailto:…`) und „Übernehmen“; „Link ×“ entfernt ihn |
| ↶ ↷ | Rückgängig, Wiederholen |

Mit der Tab-Taste gelangen Sie aus der Werkzeugleiste in das Textfeld. Text aus Word oder E-Mails kann eingefügt werden; Farben, Schriftarten, Bilder und Tabellen werden dabei bewusst entfernt, damit alle Texte einheitlich und sicher dargestellt werden.

### 1.5 Als App installieren (ab 0.5.5)

VAMIREO.recruiting lässt sich wie eine App auf dem Computer, Smartphone oder Tablet installieren. Sie startet dann in einem eigenen Fenster mit eigenem Symbol. Inhalt, Rechte und Anmeldung sind dieselben wie im Browser.

| Gerät | So geht es |
|---|---|
| Windows (Edge, Chrome) | Benutzermenü (Profilbild oben rechts) → **„Als App installieren“**. Alternativ im Browsermenü „Apps“ → „Diese Website als App installieren“. Die App erscheint im Startmenü. |
| Android (Chrome) | Benutzermenü → **„Als App installieren“** oder Browsermenü (⋮) → „App installieren“. |
| iPhone und iPad (Safari) | Teilen-Symbol → **„Zum Home-Bildschirm“**. Apple bietet dafür keine Schaltfläche in der Anwendung an. |

**Gut zu wissen:**
- Die App braucht eine Verbindung zum Server (im Firmennetz bzw. über VPN). Ohne Verbindung erscheint die Seite „Keine Verbindung“. Bewerbungsdaten werden aus Datenschutzgründen nie auf dem Gerät gespeichert.
- Nach einem Update erscheint oben im Inhalt der Hinweis **„Version … ist verfügbar“**. „Jetzt neu laden“ übernimmt die neue Version.
- Deinstallieren wie jede andere App (Windows: Einstellungen → Apps; Smartphone: Symbol lange drücken).

## 2. Bewerberportal (Sicht der Bewerbenden)

Das Portal ist ohne Anmeldung unter `https://<Adresse>/karriere/` erreichbar und auf Smartphones bedienbar.

Das Portal sieht aus wie die Stellenseite der Website der Gesellschaft (seit 0.5.1, angeglichen in 0.5.7) und kann diese Seite ersetzen:

- **Kopf:** Logo der Gesellschaft; je nach Einstellung daneben Name, Anschrift und Kontakt (gepflegt unter sys → Organisation).
- **Hellblaues Band:** links „Startseite“, rechts die Verweise auf die Website (z. B. Aktuelles, Veranstaltungen), ganz rechts der grüne Kasten **Suche**. Sind keine Verweise eingetragen, stehen dort **Stellenangebote** und, falls eingeschaltet, **Initiativbewerbung**.
- **Linke Seitennavigation** (wenn eingetragen): Bild, Überschrift (z. B. „Das sind wir“), Verweise auf die Website und hervorgehobene Kästen (z. B. „Ansprechpartner“). Der Eintrag für das Portal selbst ist grau mit ▸ als aktuelle Seite markiert. Auf dem Smartphone steht die Seitennavigation kompakt über dem Inhalt, ohne Bild.
- **Fußzeile:** Verweise auf die Website mit Symbolen, danach immer **Impressum** und **Datenschutz** des Portals, darunter © und der Name der Gesellschaft.

Alle Verweise pflegt die Administration (Administrationshandbuch §6.1).

1. **Stellenangebote:** Überschrift (Standard „Unsere Stellenangebote“) und Einleitungstext, beides frei gepflegt unter sys → Einstellungen → Karriereportal. Die Einleitung nutzt die ganze Breite des Inhalts. Darunter steht jede veröffentlichte Stelle als blaue Leiste mit ihrem Titel.
   - Ein Klick auf die Leiste (oder Tab und dann Enter bzw. Leertaste) klappt die Stelle auf: Eckdaten, Aufgaben, Profil, Ansprechpartner, die Schaltfläche **Jetzt bewerben** und der Link **Stellenanzeige als eigene Seite**. Ein zweiter Klick klappt sie wieder zu.
   - **Suche (ab 0.5.7):** Was Sie im grünen Kasten „Suche“ oben rechts eingeben, filtert die Leisten sofort nach Titel, Gesellschaft, Einrichtung und Arbeitsort. Über der Liste steht, wie viele Stellen passen, mit **Suche zurücksetzen**. Auf anderen Portalseiten führt Enter zur gefilterten Übersicht. Die Adresse (`/karriere/?q=…`) lässt sich weitergeben.
   - Die letzte Leiste **„Hinweise zum Datenschutz in Bezug auf Ihre Bewerbungsunterlagen“** zeigt den veröffentlichten Datenschutzhinweis.
   - Ist die Initiativbewerbung eingeschaltet, steht darunter „Nichts Passendes dabei?“ mit **Initiativ bewerben**.
2. **Stellenseite:** Aufgaben, Anforderungen, Eckdaten (Ort, Umfang, Vertragsart, Beginn, Bewerbungsfrist) und Ansprechpartner. Jede Stelle hat eine feste Adresse, die auch im QR-Code steckt; aus der Übersicht erreichen Sie sie über „Stellenanzeige als eigene Seite“.
3. **Bewerbung:** Persönliche Angaben (Pflichtfelder mit *), Unterlagen, gegebenenfalls Zusatzfragen, Kenntnisnahme der Datenschutzhinweise.
   - Unterlagen: PDF, DOCX, JPEG oder PNG; Grenzen für Größe und Anzahl stehen im Formular. Zu jeder Datei wählen Sie die Art (z. B. Lebenslauf). Ob ein Lebenslauf Pflicht ist, legt die Stelle fest.
   - Fehlen Angaben, erscheint oben eine Fehlerübersicht mit Links zu den betroffenen Feldern.
4. **Bestätigung:** Nach dem Absenden zeigt das Portal die Bewerbungsnummer (z. B. `BW-2026-000123`). Eine Eingangsbestätigung kommt per E-Mail. Doppeltes Absenden (z. B. durch erneutes Klicken) erzeugt keine zweite Bewerbung.

Auf eine Stelle, deren Frist abgelaufen ist oder die nicht mehr veröffentlicht ist, kann man sich nicht bewerben; das Portal zeigt dann einen Hinweis.

**Einwilligung in den Bewerberpool (seit 0.5.0).** Bittet die Personalabteilung um die Aufnahme in den Bewerberpool (5.12), erhält die Bewerberin bzw. der Bewerber eine E-Mail mit persönlichem Link (`/karriere/einwilligung/…`, 30 Tage gültig). Die Seite zeigt den Einwilligungstext und die Gültigkeitsdauer. Die Einwilligung wird erst nach Ankreuzen von „Ich habe den Text gelesen und willige ein“ mit **Einwilligen** erteilt; **Nicht einwilligen** lehnt ab. Über denselben Link lässt sich eine erteilte Einwilligung jederzeit **widerrufen**. Andere Bewerberdaten zeigt die Seite nicht.

## 3. Stellen

**Arbeitsbereich → Stellen** (Recht `job.read`; Anlegen und Ändern mit `job.manage`)

### 3.1 Anlegen und bearbeiten

- **Neue Stelle:** Stellenbezeichnung, Zuordnung (Gesellschaft, Einrichtung, Fachbereich), Arbeitsort, Beschäftigungsumfang, Vertragsart, Eintrittstermin (als Datum oder Text wie „nach Vereinbarung“), Bewerbungsfrist, Ansprechpartner, Text der Ausschreibung und ob ein Lebenslauf Pflicht ist.
- „Aufgaben und Beschreibung“ und „Anforderungen“ formatieren Sie im Editor (siehe 1.4), z. B. mit Zwischenüberschriften und Aufzählungen. Das Portal zeigt die Formatierung genauso an.
- **Duplizieren** legt eine Kopie als Entwurf an, z. B. für eine ähnliche Stelle an einem anderen Standort.
- **Ansprechpartner und Signatur (ab 0.5.6):** Wählen Sie unter „Ansprechpartner (intern)“ eine Person, setzt die Anwendung deren Signatur in „Öffentlich angezeigter Kontakt“ ein. Der Text bleibt änderbar und erscheint so auf der Stellenseite (bis zu 1.000 Zeichen, Zeilenumbrüche bleiben erhalten). Haben Sie den Text schon von Hand geändert, wird er nicht überschrieben; dann erscheint die Schaltfläche „Signatur von … übernehmen“. Hat die Person keine Signatur, bleibt das Feld unverändert.

### 3.1.1 Signaturen der Ansprechpartner (ab 0.5.6)

**Stellen → Signaturen** (Recht `job.contact_signatures`; Standardrolle Personalabteilung)

- Die Liste zeigt alle aktiven Personen mit ihrer Signatur. Mit **Bearbeiten** tragen Sie die Signatur ein, z. B. Name, Funktion, Telefon und E-Mail, jeweils in einer eigenen Zeile.
- Leer speichern entfernt die Signatur.
- Die Signatur ist öffentlich, sobald sie bei einer Stelle übernommen wird. Bitte nur dienstliche Kontaktdaten eintragen.
- Eine geänderte Signatur wirkt nur auf neue Auswahl. Bereits gespeicherte Stellen behalten ihren Text, bis Sie ihn dort ändern.
- Die Personen pflegen ihre Signatur nicht selbst, und Administratoren haben ohne fachliche Rolle keinen Zugriff.

### 3.2 Status und Veröffentlichung

| Status | Bedeutung | Bewerbung möglich |
|---|---|---|
| Entwurf | in Bearbeitung, nicht öffentlich | nein |
| Geplant | wird zum eingestellten Zeitpunkt automatisch veröffentlicht | nein |
| Veröffentlicht | im Portal sichtbar | ja, bis zum Ende der Bewerbungsfrist |
| Deaktiviert | aus dem Portal genommen, von Hand oder automatisch zum „Ende der Veröffentlichung“ | nein |
| Abgelaufen | Bewerbungsfrist überschritten (automatisch) | nein |
| Archiviert | abgeschlossen | nein |

- **Veröffentlichen** stellt die Stelle sofort online, **Veröffentlichung planen** zu einem gewählten Zeitpunkt. Eine Stelle mit bereits abgelaufener Bewerbungsfrist lässt sich nicht veröffentlichen.
- Der Zeitplan wird alle fünf Minuten geprüft. Geplante Stellen erscheinen also bis zu fünf Minuten nach dem eingestellten Zeitpunkt.
- Nach Ablauf der Bewerbungsfrist (Tagesende) wird die Stelle automatisch „Abgelaufen“, zum „Ende der Veröffentlichung“ automatisch „Deaktiviert“. Beide lassen sich mit neuer Frist erneut veröffentlichen.

### 3.3 Link und QR-Code

Die Stellenseite im Arbeitsbereich zeigt den öffentlichen Link und einen QR-Code (SVG, zum Herunterladen, z. B. für Aushänge). Voraussetzung ist, dass die Administration die öffentliche Adresse der Anwendung eingetragen hat.

## 4. Bewerbungseingang

### 4.1 Was beim Eingang passiert

Mit jeder neuen Bewerbung, online oder manuell erfasst:

- erhält die Bewerbung eine fortlaufende Nummer und den Status **Neu eingegangen**,
- erhält die zuständige Personalabteilung die Aufgabe **Eingang prüfen** mit Frist (Standard: 3 Werktage) sowie eine Benachrichtigung in der Anwendung und per E-Mail,
- wird eine Eingangsbestätigung an die Bewerberin bzw. den Bewerber versendet (online immer, manuell wählbar),
- werden alle Unterlagen auf Viren geprüft.

### 4.2 Bewerbungsliste

**Arbeitsbereich → Bewerbungen** (Recht `application.list_summary`) zeigt die Bewerbungen in Ihrem Zuständigkeitsbereich mit Nummer, Name, Stelle, Status, zuständiger Person, Eingang, Herkunft und Bearbeitungsfrist. Überfällige Bewerbungen und laufende Versände sind markiert.

- **Suche** nach Bewerbungsnummer, Stellenbezeichnung und – nur bei Bewerbungen, die Sie öffnen dürfen – Name.
- **Filter:** Status, Organisationseinheit, „Nur meine“ (Sie sind in der Personalabteilung zuständig, oder die Bewerbung ist Ihnen, einer von Ihnen vertretenen Person oder Ihrer Organisationseinheit zugewiesen), „Nur überfällige“.
- **Gespeicherte Filter:** Namen eingeben und „Speichern“; der Filter erscheint als Schaltfläche über der Liste. Gespeicherte Filter sind nur für Sie sichtbar.
- **Ansicht Liste oder Tafel** (siehe 5.4).

### 4.3 Bewerbungsdetail

Die Detailansicht (Recht `application.read`) zeigt:

- **Kontakt** und **Angaben** (frühester Eintritt, Wochenarbeitszeit, persönliche Nachricht, Zusatzfragen),
- **Verfahren:** Stelle oder Initiativbewerbung, Rubrik (z. B. Bundesfreiwilligendienst, ab 0.5.6), Herkunft, Eingang, Bearbeitungsfrist, zuständige Person, angezeigte Version der Datenschutzhinweise,
- **Unterlagen** mit Prüfstatus: „Wird geprüft“, „Geprüft“ (herunterladbar), „Gesperrt (Schadsoftware)“ oder „Prüfung fehlgeschlagen“. Nur geprüfte Dateien lassen sich öffnen. Jeder Abruf wird protokolliert.
- **E-Mails** an die Bewerberin bzw. den Bewerber mit Versandstatus. Eine fehlgeschlagene Nachricht kann mit „Erneut senden“ wieder eingereiht werden.
- **Statusverlauf** mit Begründungen.

Ab Version 0.3.0 ist die Detailansicht die Bewerberakte mit allen Bearbeitungsschritten (Abschnitt 5). Jeder Aufruf einer Bewerbung wird im Audit-Protokoll vermerkt.

### 4.4 Manuelle Erfassung

**Arbeitsbereich → Bewerbung erfassen** (Recht `application.create_manual`) für Bewerbungen per Post, E-Mail oder persönlicher Abgabe:

1. Stelle wählen oder „Initiativbewerbung“ ankreuzen und die zuständige Organisationseinheit wählen.
2. Herkunft (E-Mail, Post, persönliche Übergabe, Personalvermittlung, externes Jobportal, Sonstige; optional mit Erläuterung) und Eingangsdatum angeben. Das Eingangsdatum ist mit dem aktuellen Zeitpunkt vorbelegt und darf nicht in der Zukunft liegen.
3. Persönliche Angaben erfassen. Die E-Mail-Adresse ist optional. Ein Anschreiben oder die Nachricht aus der E-Mail können Sie unter „Anschreiben / persönliche Nachricht“ einfügen; Absätze und Aufzählungen bleiben dabei erhalten (Editor, siehe 1.4).
4. Unterlagen hochladen (gescannt oder aus der E-Mail gespeichert).
5. Bestätigen, dass die Datenschutzhinweise ausgehändigt bzw. übermittelt wurden.
6. Optional „Eingangsbestätigung senden“ (nur mit E-Mail-Adresse).
7. Optional eine **Rubrik** wählen, z. B. „Bundesfreiwilligendienst“ (ab 0.5.6, siehe 5.16).

Nach dem Speichern öffnet sich die neue Bewerbung.

### 4.5 E-Mail-Eingang (ab 0.5.2)

Bewerbungen, die an das Bewerbungspostfach (z. B. `bewerbung@meine-lebenshilfe.de`) geschickt werden, holt die Anwendung alle zwei Minuten selbst ab – sofern die Administration den Abruf eingerichtet hat (Administrationshandbuch, Abschnitt 20). Sie müssen die E-Mail nicht mehr abschreiben, entscheiden aber weiterhin selbst, was eine Bewerbung ist. Die Anwendung legt **keine** Bewerbung automatisch an, bewertet keine Inhalte und verschickt bei abgeholten E-Mails nichts von sich aus.

**Arbeitsbereich → E-Mail-Eingang** (Recht `application.mail_intake`, ab Werk Personalabteilung). Liegen unbearbeitete Nachrichten vor, weist auch die Startseite darauf hin.

- **Offen:** alle abgeholten, noch nicht bearbeiteten Nachrichten mit Absender, Betreff, Eingang und Anzahl der Anhänge.
- **Verworfen:** Nachrichten, die als „keine Bewerbung“ markiert wurden; sie lassen sich 30 Tage lang zurückholen.

Ein Klick auf den Betreff öffnet die Nachricht mit Text und Anhängen. Anhänge werden wie alle Unterlagen auf Viren geprüft; öffnen lassen sich nur geprüfte Dateien. Nicht zulässige Anhänge (z. B. ZIP-Archive oder zu große Dateien) werden gar nicht erst übernommen und unter **„Nicht übernommen“** mit Grund aufgeführt – bitten Sie die Person in diesem Fall um die Unterlagen in einem zulässigen Format. Jeder Aufruf einer Nachricht wird protokolliert.

Für jede Nachricht gibt es drei Möglichkeiten:

1. **Als neue Bewerbung übernehmen** (zusätzlich Recht `application.create_manual`): öffnet die manuelle Erfassung (4.4), vorbelegt mit Herkunft „E-Mail“, Eingangszeitpunkt, Name und E-Mail-Adresse aus dem Absender, dem Text der E-Mail als persönliche Nachricht und – wenn der Betreff oder Text genau eine veröffentlichte Stelle nennt – dieser Stelle. **Prüfen und ergänzen Sie alle Angaben**, wählen Sie unter „Anhänge übernehmen“ die Unterlagen aus und ordnen Sie jeder eine Art zu (Lebenslauf, Anschreiben, Zeugnis …). Mit dem Speichern entsteht die Bewerbung wie bei jeder manuellen Erfassung, einschließlich Aufgabe „Eingang prüfen“ und – wenn angekreuzt – Eingangsbestätigung. Wer per E-Mail schickt, hat die Datenschutzhinweise im Portal nicht gesehen. Wie bei jeder manuellen Erfassung bestätigen Sie deshalb, dass sie übermittelt wurden – etwa durch einen Hinweis auf die Seite „Datenschutz“ des Karriereportals in der Eingangsbestätigung (Vorlage „Eingangsbestätigung“, siehe OE-52).
2. **Einer bestehenden Bewerbung zuordnen** (zusätzlich Recht, Unterlagen zur Bewerbung hochzuladen): für nachgereichte Unterlagen. Die Anwendung schlägt offene Bewerbungen mit derselben Absenderadresse oder mit einer im Betreff genannten Bewerbungsnummer vor; andere finden Sie über die Suche. Die gewählten Anhänge erscheinen danach in der Akte unter „Unterlagen“. Der Status der Bewerbung ändert sich dadurch nicht (OE-36).
3. **Verwerfen:** für Werbung, Spam, Rückfragen oder doppelte Zusendungen. Wählen Sie einen Grund („Keine Bewerbung“, „Spam oder Werbung“, „Doppelt“). Verworfene Nachrichten werden nach 30 Tagen endgültig gelöscht und lassen sich bis dahin unter „Verworfen“ mit **Zurückholen** wieder in „Offen“ stellen.

Gut zu wissen:

- Nach dem Übernehmen oder Zuordnen werden Text und nicht ausgewählte Anhänge der Nachricht gelöscht; die gewählten Anhänge gehören dann zur Bewerbung und unterliegen deren Löschfrist. In der Anwendung bleibt nur ein Vermerk ohne Inhalt, damit dieselbe E-Mail nicht doppelt abgeholt wird.
- Im Postfach selbst wird die E-Mail nach dem Abholen in den Ordner „VAMIREO-uebernommen“ verschoben (oder – je nach Einrichtung – gelöscht). Antworten an die Person schreiben Sie wie gewohnt aus der Akte (5.10).
- Unterlagen mit Schadsoftware lassen sich weder übernehmen noch zuordnen; die Nachricht kann nur verworfen werden.
- Der Eingang ist für alle Personen mit dem Recht gemeinsam: Eine Nachricht, die eine Kollegin übernimmt, verschwindet für alle anderen aus „Offen“.

## 5. Bewerbungen bearbeiten

### 5.1 Übersicht auf der Startseite

Mit dem Recht `application.list_summary` zeigt die Startseite Kennzahlen Ihres Zuständigkeitsbereichs: aktive Bewerbungen, veröffentlichte Stellen, neue Bewerbungen der letzten 7 Tage, Ihre offenen Zuweisungen, Gespräche in den nächsten 7 Tagen, offene und überfällige Aufgaben, fällige Wiedervorlagen und fehlgeschlagene E-Mails sowie die aktiven Bewerbungen je Status. Ein Klick auf eine Kennzahl öffnet die passende Liste. Die Kennzahlen zählen nur; sie bewerten keine Personen.

Darunter stehen Ihre **offenen Aufgaben** (z. B. „Eingang prüfen“, „Zur Sichtung“, „Einladung freigeben“, „Widerspruch klären“, „Wiedervorlage“) und **Benachrichtigungen**.

### 5.2 Die Akte

Oben stehen Name, Bewerbungsnummer, Stelle und Status, rechts „Angaben korrigieren“. Darunter:

- **Hinweise:** ein laufender Versand (siehe 5.6) und ein möglicher Doppeleingang (weitere Bewerbungen mit derselben E-Mail-Adresse). Doppeleingänge werden nie automatisch zusammengeführt.
- **Aktionen:** nur die Schritte, die im aktuellen Status zulässig sind und für die Sie berechtigt sind. Abschließende Aktionen (Rückzug, administrativer Abschluss, Absage anderweitig mitgeteilt) sind gestrichelt umrandet.
- **Verfahren:** zuständige Organisationseinheit und zuständige Person der Personalabteilung mit Profilbild.
- **Weiterleitungen und Entscheidungen** mit den Personen der Fachbereiche und ihren Profilbildern.
- **Gespräche** (siehe 5.9), **Wiedervorlagen**, **Angaben**, **Unterlagen** (mit „Unterlage nachreichen“), **E-Mails** (siehe 5.10), **Interne Notizen**, **Bewertungen** und **Statusverlauf**.

**Angaben korrigieren** (Recht `application.edit`): Kontaktdaten, zuständige Person der Personalabteilung und Bearbeitungsfrist. Ein Grund ist Pflicht; das Protokoll vermerkt, welche Felder geändert wurden, nicht deren Inhalte. Wird eine andere Person der Personalabteilung zuständig, erhält sie einen Hinweis in der Anwendung und eine E-Mail mit Link zur Akte (ohne Bewerberdaten; nur wenn unter sys → Einstellungen die öffentliche Adresse eingetragen ist).

**Gleichzeitige Bearbeitung:** Hat eine andere Person die Bewerbung inzwischen geändert, wird Ihre Aktion abgewiesen und der neue Status genannt. Laden Sie die Akte neu und prüfen Sie die Änderung.

### 5.3 Prüfung durch die Personalabteilung

| Aktion | Wirkung |
|---|---|
| Prüfung beginnen | Status „In Prüfung“; Sie werden zuständig, die Aufgabe „Eingang prüfen“ ist erledigt. |
| Unterlagen anfordern | Angeforderte Unterlagen und Rückmeldefrist eintragen, Nachricht in der Vorschau prüfen und senden. Status „Unterlagen angefordert“, Aufgabe zur Frist. |
| Unterlagen eingegangen | Zurück nach „In Prüfung“. Nachgereichte Unterlagen laden Sie in der Akte hoch; der Statuswechsel erfolgt bewusst nicht automatisch. |
| Zurückstellen | Wiedervorlage mit Datum, Grund und verantwortlicher Person ist Pflicht. |
| Wieder aufnehmen | Aus „Zurückgestellt“ nach „In Prüfung“. |
| An Fachbereich weiterleiten | Siehe 5.4. |
| Absage versenden | Siehe 5.6. |
| Rückzug erfassen, administrativ abschließen | Beendet das Verfahren; offene Aufgaben, Wiedervorlagen und Zuweisungen werden beendet. Der Rückzug ist auch während eines laufenden Versands möglich. |
| Absage anderweitig mitgeteilt | Nur wenn in den Einstellungen freigeschaltet: Absage per Post, Telefon oder persönlich, ohne E-Mail. |

### 5.4 Weiterleitung an Fachbereiche und Tafel

„An Fachbereich weiterleiten“ öffnet eine Auswahl von Organisationseinheiten und Personen (mit Profilbild). Mehrfachauswahl ist möglich. Optional legen Sie eine Rückmeldefrist und einen internen Hinweis fest. Alle Mitglieder der gewählten Einheit erhalten eine Aufgabe „Zur Sichtung“, eine Benachrichtigung und – wenn die Basisadresse eingestellt ist – eine E-Mail mit Link, nie mit Anhängen.

Im Bereich „Weiterleitungen und Entscheidungen“ können Sie eine Zuweisung **entziehen**. Der Zugriff erlischt sofort. Sind alle Zuweisungen entzogen, holen Sie die Bewerbung mit „Aus dem Fachbereich zurückholen“ (Begründung) in die Prüfung zurück.

**Tafel:** Unter „Bewerbungen → Tafel“ stehen die aktiven Bewerbungen in Spalten je Status. Den Status ändern Sie, indem Sie eine Karte in eine andere Spalte ziehen, oder – auch per Tastatur – mit „Status ändern“ auf der Karte. Angeboten werden nur zulässige Schritte; es öffnet sich derselbe Dialog wie in der Akte. Entscheidungen des Fachbereichs werden in der Akte abgegeben.

### 5.5 Entscheidung im Fachbereich

Personen mit Zuweisung sehen in der Akte „Entscheidung abgeben“. Die drei Möglichkeiten **Einladung**, **Ablehnung** und **Vertagen** sind gleichrangig dargestellt, ohne Vorauswahl. Begründung und Bemerkung sind intern und werden nie an Bewerbende gesendet.

- **Einladung:** optional Terminvorschläge, Ort und Teilnehmende.
- **Ablehnung:** wird als Vorschlag gespeichert; ohne gesondertes Recht geht keine Nachricht an die Bewerberin bzw. den Bewerber.
- **Vertagen:** Wiedervorlage mit zukünftigem Datum, Grund und verantwortlicher Person ist Pflicht.

Sie können Ihre Entscheidung ändern, solange das Verfahren im Fachbereich ist. Bei mehreren Fachbereichen gilt: Erst wenn alle gleich entschieden haben, wechselt der Status („Einladung vorgeschlagen“, „Ablehnung vorgeschlagen“ oder „Zurückgestellt“). Weichen die Entscheidungen voneinander ab, erhält die Personalabteilung die Aufgabe „Widerspruch klären“. Es gibt keine automatische Ablehnung.

**Direktversand:** Mit dem Recht `application.send_direct` können Sie eine Einladung oder Absage direkt senden – nur wenn kein anderer Fachbereich abweichend entschieden hat. Es gelten Vorschau und Versandkopplung wie in 5.6.

### 5.6 Freigabe und Versand durch die Personalabteilung

Nach einem Vorschlag erhält die Personalabteilung die Aufgabe „Einladung freigeben“ bzw. „Absage freigeben“. In der Akte stehen dann „Einladung versenden“, „Absage versenden“ sowie „Einladungsvorschlag zurückweisen“ bzw. „Ablehnungsvorschlag zurückweisen“ (mit Begründung, zurück in die Prüfung oder an den Fachbereich).

Beim Versand:

1. Pflichtangaben ausfüllen (bei der Einladung: Beginn, Dauer, Ort; optional Ansprechperson, Link zur Videokonferenz und interne Teilnehmende, siehe 5.9).
2. „Vorschau erzeugen“: Die Nachricht wird aus der Vorlage erzeugt. Betreff und Text können Sie anpassen. Stehen Teile interner Notizen oder Begründungen im Text, erscheint ein Hinweis.
3. „Senden“. Ohne Vorschau ist kein Versand möglich.

Der neue Status („Eingeladen“ bzw. „Abgelehnt“) wird **erst gesetzt, wenn die E-Mail an den Mailserver übergeben ist**. Bis dahin zeigt die Akte „Die E-Mail … wird versendet“. Schlägt der Versand endgültig fehl, bleibt der bisherige Status, die Akte zeigt den Fehler, und die Personalabteilung erhält eine Aufgabe. Sie können dann „Erneut senden“ oder „Versand abbrechen“ wählen.

### 5.7 Wiedervorlagen, Fristen und Kalender

- Am Wiedervorlagedatum erhält die verantwortliche Person eine Aufgabe und eine Benachrichtigung – genau einmal, auch wenn die Prüfung mehrfach läuft (stündlich).
- Aufgaben haben Fristen in Werktagen (ohne Wochenenden und Feiertage). Bleibt eine Aufgabe offen, wird gestuft erinnert: Stufe 1 die zuständige Person, Stufe 2 zusätzlich die Personalabteilung, Stufe 3 die Eskalationsstelle der Organisationseinheit. Die Tage legt die Administration fest (Standard 3, 5 und 10 Werktage).
- Ist das Verfahren beendet, gibt es keine weiteren Erinnerungen.
- **Bewerbungen → Kalender** zeigt Wiedervorlagen, Aufgabenfristen und geplante Gespräche (mit Uhrzeit) eines Monats, nach Tagen geordnet. Gespräche sehen Personen mit Gesprächsrecht und die eingetragenen Teilnehmenden.

### 5.8 Notizen und Bewertungen

- **Interne Notizen** schreiben alle Beteiligten mit dem entsprechenden Recht. Die Personalabteilung kann eine Notiz auf „Nur Personalabteilung“ beschränken. Eigene Notizen lassen sich bearbeiten; die Bearbeitung wird angezeigt.
- **Bewertungen** sind freiwillig: je Kriterium eine Einschätzung von 1 bis 5 und ein Kommentar. Die Kriterien legt die Administration fest. Es wird keine Gesamtpunktzahl gebildet und nichts automatisch ausgewertet oder entschieden.

### 5.9 Vorstellungsgespräche, Zusage und Einstellung

**Einladung mit Termin.** Beim Versand der Einladung (5.6) legen Sie den Gesprächstermin an: Beginn (Ortszeit Deutschland), Dauer, Ort, optional Ansprechperson, ein Link zur Videokonferenz (nur Adressen mit `https://`) und **interne Teilnehmende**. Zur Auswahl stehen Personen, die die Bewerbung sehen dürfen; ihr Profilbild wird angezeigt.

**Kalenderdatei.** Die E-Mail an die Bewerberin bzw. den Bewerber enthält eine Kalenderdatei (`termin.ics`), die sich in Outlook und anderen Kalenderprogrammen übernehmen lässt. Interne Teilnehmende erhalten – sobald die Einladung an den Mailserver übergeben ist – einen Hinweis in der Anwendung und eine eigene E-Mail mit Kalenderdatei. Diese nennt nur Bewerbungsnummer, Zeit und Ort, nicht den Namen der Bewerberin bzw. des Bewerbers.

**Bereich „Gespräche“ in der Akte.** Hier stehen alle Termine mit Status (geplant, durchgeführt, abgesagt), Ort, Videolink, Teilnehmenden, Ergebnis und Gesprächsnotiz. Ergebnis und Notiz sehen nur Personen mit dem Recht „Gespräche einsehen“; Teilnehmende ohne dieses Recht sehen nur die Termine, an denen sie teilnehmen.

| Aktion | Wo | Wirkung |
|---|---|---|
| Termin verschieben | Gespräche → „Termin verschieben“ | Neue Zeit, neuer Ort oder andere Teilnehmende. Optional E-Mail an die Bewerberin bzw. den Bewerber mit Vorschau. Alle erhalten eine aktualisierte Kalenderdatei; der Kalender ersetzt den alten Termin. Wer nicht mehr teilnimmt, erhält eine Absage. Der Status bleibt „Eingeladen“. |
| Termin absagen | Aktionen | Begründung (intern) ist Pflicht. Optional E-Mail mit Absage der Kalenderdatei. Status zurück „In Prüfung“; Teilnehmende werden informiert. |
| Gespräch dokumentieren | Aktionen (erst ab Beginn des Termins) | Ergebnis **positiv**, **offen** oder **negativ** und eine interne Notiz. Status „Gespräch durchgeführt“. Die Personalabteilung erhält die Aufgabe „Abschließende Entscheidung nach dem Gespräch“. Das Ergebnis ist Ihre Einschätzung; das System wertet es nicht aus. |
| Gesprächsnotiz bearbeiten | Gespräche | Ergebnis und Notiz nachträglich ergänzen oder korrigieren. |
| Entscheidungsfindung beginnen | Aktionen | Status „In Entscheidungsfindung“. |
| Zu einem weiteren Gespräch einladen | Aktionen | Wie eine Einladung (neuer Termin, Vorschau, Versand). Status „Eingeladen“ erst nach Übergabe an den Mailserver. |
| Zusage versenden | Aktionen | Optional Eintrittsdatum (nicht in der Vergangenheit); ohne Datum steht in der Zusage „wird noch mit Ihnen abgestimmt“. Vorschau, Versand; Status „Zusage erteilt“ erst nach Übergabe an den Mailserver. |
| Einstellung erfassen | Aktionen | Eintrittsdatum ist Pflicht. Status „Eingestellt“. Danach „Verfahren abschließen“. |
| Absage versenden | Aktionen | Auch nach einem Gespräch möglich (5.6). Geplante Gespräche werden dabei abgesagt. |

Wird eine Bewerbung zurückgezogen oder abgeschlossen, werden geplante Gespräche automatisch abgesagt und die internen Teilnehmenden informiert.

### 5.10 E-Mails an Bewerbende (Kommunikationsverlauf)

Der Bereich **„E-Mails an die Bewerberin bzw. den Bewerber“** zeigt jede E-Mail mit Betreff, Versandstatus, Empfänger, Zeitpunkt der Erstellung, wer sie ausgelöst hat (Person oder „System“), Zeitpunkt der Übergabe an den Mailserver und – falls vorhanden – dem Hinweis „mit Kalenderdatei“. Mit **„Text anzeigen“** klappen Sie den versendeten Text auf.

- **Erneut versuchen** (bei „Fehlgeschlagen“): startet eine neue Versuchsreihe für dieselbe E-Mail.
- **Erneut senden** (bei „An Mailserver übergeben“): sendet eine Kopie, z. B. wenn die Bewerberin bzw. der Bewerber die E-Mail nicht erhalten hat. Die Kopie erscheint mit dem Hinweis „erneut gesendet“; der Status der Bewerbung ändert sich nicht.
- **Nachricht senden:** Einzelnachricht ohne Statuswechsel: der **Zwischenbescheid** und – nur bei Bewerbungen mit der Rubrik „Bundesfreiwilligendienst“ – der **Hinweis auf die externe Stelle** (siehe 5.16). Erst „Vorschau erzeugen“, dann Betreff und Text bei Bedarf anpassen und „Senden“. Bei beendeten Verfahren oder ohne E-Mail-Adresse ist das nicht möglich.

Diese Aktionen setzen das Recht „E-Mails an Bewerbende senden“ voraus.

### 5.11 Beteiligung und Freigaben

Hat die Personalabteilung unter sys → Beteiligung und Freigaben Regeln angelegt (z. B. „Anhörung Betriebsrat“), entstehen beim Schritt **Entscheidungsfindung beginnen** Beteiligungsanfragen an die festgelegte Rolle. Der Bereich **„Beteiligung und Freigaben“** in der Akte zeigt jede Anfrage mit Status (offen, erteilt, verweigert, zurückgezogen), Entscheidung, Kommentar und Zeitpunkt.

- **Entscheiden:** Personen der beteiligten Rolle sehen bei offenen Anfragen **Erteilen** und **Verweigern**; ein Kommentar ist möglich, bei Verweigerung Pflicht. Die Entscheidung ist danach nicht mehr änderbar.
- **Zugriff der Beteiligten:** Wer die Rolle mit dem Geltungsbereich „Beteiligung“ hat, sieht die Bewerbung nur, solange eine Anfrage offen ist, soweit es ihre Rechte erlauben (Standardrolle Interessenvertretung: Akte und Unterlagen).
- **Wirkung auf die Zusage:** Ist eine Regel als *erforderlich* markiert, lässt sich **Zusage versenden** erst ausführen, wenn diese Freigabe erteilt ist. Nicht erforderliche Beteiligungen sind Information; sie halten nichts auf.
- Endet das Verfahren (Einstellung, Absage, Rückzug, Abschluss), werden offene Anfragen zurückgezogen.

### 5.12 Bewerberpool

Abgesagte, zurückgezogene und abgeschlossene Bewerbungen können mit **gesonderter, freiwilliger Einwilligung** in den Bewerberpool aufgenommen werden, um die Person bei künftigen Stellen anzusprechen. Ohne gültige Einwilligung wird die Bewerbung zum Löschdatum gelöscht.

| Aktion | Wirkung |
|---|---|
| Einwilligung per Link anfordern | E-Mail mit persönlichem Link (30 Tage gültig, siehe 2). Status „Angefordert“. Erfordert die öffentliche Adresse unter sys → Einstellungen. |
| Erteilte Einwilligung erfassen | Wenn die Einwilligung auf anderem Weg vorliegt (Brief, E-Mail, persönlich): Form, Datum und optional ein Nachweis (z. B. Aktenzeichen). |
| In den Pool aufnehmen | Nur mit gültiger Einwilligung. Schlagworte (durch Komma getrennt, z. B. „Pflege, Nachtdienst“) und optional eine Bemerkung. |
| Schlagworte bearbeiten, Stelle zuordnen | Pflege des Eintrags; „Stelle zuordnen“ vermerkt eine veröffentlichte Stelle, für die die Person in Frage kommt. Die Kontaktaufnahme erfolgt durch Sie, nicht automatisch. |
| Aus dem Pool nehmen | Beendet den Eintrag; die Einwilligung bleibt bestehen. |
| Widerruf bzw. Ablehnung erfassen | Wenn die Person auf anderem Weg widerruft oder ablehnt. Der Pool-Eintrag endet sofort. |

Die Einwilligung gilt standardmäßig 12 Monate. Läuft sie ab oder wird sie widerrufen, endet der Pool-Eintrag, und die Bewerbung wird – sofern das Löschdatum erreicht ist – bei der nächsten täglichen Löschung entfernt.

Die Seite **Bewerberpool** listet alle aktiven Einträge mit Suche nach Name, Nummer, Stelle, Schlagwort oder Bemerkung und Filter nach Schlagwort. Sie setzt das Recht „Bewerberpool einsehen“ voraus.

### 5.13 Datenschutz in der Akte

Der Bereich **„Datenschutz und Löschung“** zeigt das **Löschdatum**. Es wird beim Abschluss des Verfahrens aus der Aufbewahrungsregel berechnet (z. B. sechs Monate nach der Absage, bei Einstellung drei Monate nach dem Eintritt) und steht bis dahin als „wird beim Abschluss festgelegt“. Darunter steht, was eine Löschung gerade aufschiebt (Löschsperre, gültige Pool-Einwilligung).

| Aktion | Recht | Wirkung |
|---|---|---|
| Löschsperre anlegen | Löschsperren verwalten | Grund und Prüfdatum sind Pflicht, z. B. bei einem laufenden Rechtsstreit. Solange die Sperre besteht, wird nicht gelöscht. Am Prüfdatum entsteht eine Aufgabe „Löschsperre überprüfen“. **Prüfdatum ändern** und **Sperre aufheben** (mit Grund) ebenda. |
| Verarbeitung einschränken | Verarbeitung einschränken | Grund ist Pflicht. Danach sind Statuswechsel, Notizen, Bewertungen, Uploads und E-Mail-Versand gesperrt; die Akte zeigt einen Hinweis. Berichtigungen der Stammdaten bleiben möglich. **Einschränkung aufheben** gibt die Bearbeitung wieder frei. |
| Datenauskunft herunterladen | Betroffenenrechte bearbeiten | ZIP-Datei mit allen gespeicherten Angaben als `data.json` und den geprüften Unterlagen. Interne Notizen sind enthalten – vor der Herausgabe prüfen, ob Angaben Dritter zu schwärzen sind. Der Abruf wird protokolliert. |
| Vorzeitig löschen | Bewerbungen löschen | Für ein Löschverlangen der betroffenen Person. Grund ist Pflicht; zur Bestätigung ist die Bewerbungsnummer einzutippen. Gelöscht werden Akte, Unterlagen, Notizen, Nachrichten und Termine **endgültig**. Zurück bleibt ein Löschnachweis mit Bewerbungsnummer, Zeitpunkt, Art und Regel, ohne Personendaten. Bei aktiver Löschsperre oder ausstehendem Versand ist das nicht möglich; die Sperre muss zuerst aufgehoben werden. |

Berichtigungen (Auskunftsrecht auf Korrektur) nehmen Sie wie gewohnt über **Stammdaten bearbeiten** vor.

### 5.14 Auswertungen

Die Seite **Auswertungen** (Recht „Statistiken einsehen“) zeigt Kennzahlen, durchschnittliche Bearbeitungsdauern und die Verteilung nach Monat, Einrichtung, Fachbereich, Stelle, Herkunft und Status. Filter: Zeitraum (Eingangsdatum), Organisationseinheit und Stelle.

- Es zählen nur Bewerbungen in Ihrem Geltungsbereich. Gelöschte Bewerbungen fließen über anonymisierte Kennzahlen weiter ein, sofern Sie global oder für die Einheit berechtigt sind.
- **Schutz kleiner Gruppen:** Werte unter der Mindestgruppengröße (Standard 5) erscheinen als „< 5“, Durchschnitte erst ab 5 Fällen. So lassen sich keine Rückschlüsse auf einzelne Personen ziehen.
- Jedes Diagramm hat eine Tabelle mit denselben Werten.
- **Export:** „Export CSV“ bzw. „Export Excel“ (Recht „Statistiken exportieren“) mit denselben Filtern. Der Export enthält nur die Kennzahlen, keine Personendaten, und wird protokolliert.

### 5.15 Löschübersicht

Die **Löschübersicht** (Recht „Löschfristen einsehen“) zeigt die in einem wählbaren Zeitraum (30 Tage bis 1 Jahr) anstehenden Löschungen mit Löschdatum, Regel und gegebenenfalls dem Grund des Aufschubs. **Öffnen** zeigt den Bereich „Datenschutz und Löschung“ der Bewerbung, auch für Personen ohne Zugriff auf die Akte (z. B. Datenschutzbeauftragte).

Darunter stehen die **Löschnachweise** (nur bei globaler Berechtigung): Bewerbungsnummer, Zeitpunkt, Art (Fristablauf oder vorzeitig) und Regel.

Die automatische Löschung läuft täglich um 02:17 Uhr. Sie löscht jede abgeschlossene Bewerbung, deren Löschdatum erreicht ist und für die weder eine Löschsperre noch eine gültige Pool-Einwilligung besteht.

### 5.16 Bundesfreiwilligendienst (ab 0.5.6)

Bewerbungen für den Bundesfreiwilligendienst (BFD) kommen über das normale Portal, die manuelle Erfassung oder den E-Mail-Eingang. Eine eigene Rubrik im Karriereportal gibt es nicht; die Zuordnung übernimmt die zuständige Person.

- **Rubrik setzen:** In der Akte über **„Angaben korrigieren“** → **Rubrik** → „Bundesfreiwilligendienst“, oder schon bei der manuellen Erfassung. Die Rubrik erscheint als Kennzeichen neben dem Status, in der Bewerbungsliste und im Filter **Rubrik** (auch „Ohne Rubrik“; als gespeicherter Filter möglich). Die Änderung wird im Protokoll vermerkt.
- **Bewerbende, deren Platz wir nicht selbst vergeben können** (z. B. aus dem Ausland): Ob das zutrifft, entscheidet die bearbeitende Person anhand der Bewerbung. Die Anwendung fragt dazu nichts ab und entscheidet nichts automatisch.
- **Hinweis auf die externe Stelle senden:** In der Akte unter „E-Mails an die Bewerberin bzw. den Bewerber“ → **Nachricht senden** → Vorlage „Bundesfreiwilligendienst: Hinweis auf die externe Stelle“ → **Vorschau erzeugen**, Text prüfen, **Senden**. Die Nachricht nennt die Kontaktdaten der externen Stelle(n), an die sich die Person selbst wenden muss. Eine Weiterleitung der Bewerbung findet nicht statt. Der Status der Bewerbung ändert sich nicht; das Verfahren schließen Sie wie gewohnt ab (z. B. Absage oder Rückzug).
- **Mehrere externe Stellen:** Welche Stellen genannt werden, steht in der E-Mail-Vorlage (Administrationshandbuch §10). Passt im Einzelfall nur eine davon, kürzen Sie den Text in der Vorschau vor dem Senden.
- Solange die Vorlage noch den Platzhalter „‹Kontaktdaten der externen Stelle hier eintragen …›“ enthält, zeigt die Vorschau einen Hinweis, und die Nachricht wird nicht versendet.

## 6. Hinweise zum Datenschutz

- Bewerbungsunterlagen nicht lokal speichern oder per E-Mail weiterleiten. Die Anwendung versendet nie Anhänge; interne Benachrichtigungen enthalten nur einen Link, der eine Anmeldung erfordert.
- Sie sehen nur Bewerbungen in Ihrem Geltungsbereich. Eine fremde Bewerbung ist auch über ihre Adresse nicht abrufbar.
- Die Anwendung trifft keine automatischen Entscheidungen über Bewerbende.
- Abgeschlossene Bewerbungen werden nach Ablauf der Aufbewahrungsfrist automatisch gelöscht (5.13, 5.15). Wer Unterlagen länger braucht, etwa wegen eines Rechtsstreits, legt rechtzeitig eine Löschsperre an.
- Auswertungen zeigen nur zusammengefasste Zahlen und schützen kleine Gruppen (5.14).
