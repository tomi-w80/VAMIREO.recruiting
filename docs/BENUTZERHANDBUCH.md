# Benutzerhandbuch – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.4.0 (Phasen 1 bis 4) |
| Stand | 10.12.2026 |
| Zielgruppe | Personalabteilung und weitere berechtigte Mitarbeitende; Abschnitt 2 beschreibt das Portal aus Sicht der Bewerbenden |
| Umfang | Anmeldung, Bewerberportal, Stellen, Bewerbungseingang, manuelle Erfassung, Bewerberakte und Bewerbungsablauf (Prüfung, Weiterleitung, Entscheidung, Freigabe, Wiedervorlage), Übersicht, Tafel und Kalender, Aufgaben und Benachrichtigungen, Editor für formatierten Text, Software-Info und Handbuch, Vorstellungsgespräche mit Kalenderdatei, Zusage und Einstellung, Kommunikationsverlauf. Löschfristen, Talentpool und Statistik folgen mit Phase 5. |

Administrative Einstellungen (Benutzer, Rollen, LDAP, E-Mail, Vorlagen, Formular, Datenschutz und Impressum, Feiertage, Fristen und Eskalation) beschreibt `ADMINISTRATION.md` (Administrationshandbuch). Beide Handbücher sind in der Anwendung unter **sys → Info → Handbuch** abrufbar und werden mit jeder neuen Version fortgeschrieben.

## 1. Anmeldung und Startseite

- Die interne Oberfläche ist unter `https://<Adresse>/app/` erreichbar. Auf der Anmeldeseite wählen Sie **Unternehmenskonto** (Ihr Windows-/Active-Directory-Konto) oder **Lokales Konto** (nur für ausdrücklich eingerichtete Konten, z. B. Notfall-Administration).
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
- Darunter die Menüpunkte. **Bewerbungen** und **Stellen** sind Gruppen, die sich per Klick auf- und zuklappen lassen; die Gruppe der aktuellen Seite ist aufgeklappt. Der aktuelle Eintrag ist farbig hinterlegt und links markiert.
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

## 2. Bewerberportal (Sicht der Bewerbenden)

Das Portal ist ohne Anmeldung unter `https://<Adresse>/karriere/` erreichbar und auf Smartphones bedienbar.

Im Kopf jeder Seite stehen Name, Anschrift und Kontakt der Gesellschaft (gepflegt unter sys → Organisation). Die Fußzeile verlinkt **Impressum** und **Datenschutz**.

1. **Stellenangebote:** Liste aller veröffentlichten Stellen mit Suche und Filter nach Ort. Ist die Initiativbewerbung eingeschaltet, erscheint darunter „Initiativ bewerben“.
2. **Stellenseite:** Aufgaben, Anforderungen, Eckdaten (Ort, Umfang, Vertragsart, Beginn, Bewerbungsfrist) und Ansprechpartner. Jede Stelle hat eine feste Adresse, die auch im QR-Code steckt.
3. **Bewerbung:** Persönliche Angaben (Pflichtfelder mit *), Unterlagen, gegebenenfalls Zusatzfragen, Kenntnisnahme der Datenschutzhinweise.
   - Unterlagen: PDF, DOCX, JPEG oder PNG; Grenzen für Größe und Anzahl stehen im Formular. Zu jeder Datei wählen Sie die Art (z. B. Lebenslauf). Ob ein Lebenslauf Pflicht ist, legt die Stelle fest.
   - Fehlen Angaben, erscheint oben eine Fehlerübersicht mit Links zu den betroffenen Feldern.
4. **Bestätigung:** Nach dem Absenden zeigt das Portal die Bewerbungsnummer (z. B. `BW-2026-000123`). Eine Eingangsbestätigung kommt per E-Mail. Doppeltes Absenden (z. B. durch erneutes Klicken) erzeugt keine zweite Bewerbung.

Auf eine Stelle, deren Frist abgelaufen ist oder die nicht mehr veröffentlicht ist, kann man sich nicht bewerben; das Portal zeigt dann einen Hinweis.

## 3. Stellen

**Arbeitsbereich → Stellen** (Recht `job.read`; Anlegen und Ändern mit `job.manage`)

### 3.1 Anlegen und bearbeiten

- **Neue Stelle:** Stellenbezeichnung, Zuordnung (Gesellschaft, Einrichtung, Fachbereich), Arbeitsort, Beschäftigungsumfang, Vertragsart, Eintrittstermin (als Datum oder Text wie „nach Vereinbarung“), Bewerbungsfrist, Ansprechpartner, Text der Ausschreibung und ob ein Lebenslauf Pflicht ist.
- „Aufgaben und Beschreibung“ und „Anforderungen“ formatieren Sie im Editor (siehe 1.4), z. B. mit Zwischenüberschriften und Aufzählungen. Das Portal zeigt die Formatierung genauso an.
- **Duplizieren** legt eine Kopie als Entwurf an, z. B. für eine ähnliche Stelle an einem anderen Standort.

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
- **Verfahren:** Stelle oder Initiativbewerbung, Herkunft, Eingang, Bearbeitungsfrist, zuständige Person, angezeigte Version der Datenschutzhinweise,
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

Nach dem Speichern öffnet sich die neue Bewerbung.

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
- **Nachricht senden:** Einzelnachricht ohne Statuswechsel, derzeit der **Zwischenbescheid**. Erst „Vorschau erzeugen“, dann Betreff und Text bei Bedarf anpassen und „Senden“. Bei beendeten Verfahren oder ohne E-Mail-Adresse ist das nicht möglich.

Diese Aktionen setzen das Recht „E-Mails an Bewerbende senden“ voraus.

## 6. Hinweise zum Datenschutz

- Bewerbungsunterlagen nicht lokal speichern oder per E-Mail weiterleiten. Die Anwendung versendet nie Anhänge; interne Benachrichtigungen enthalten nur einen Link, der eine Anmeldung erfordert.
- Sie sehen nur Bewerbungen in Ihrem Geltungsbereich. Eine fremde Bewerbung ist auch über ihre Adresse nicht abrufbar.
- Die Anwendung trifft keine automatischen Entscheidungen über Bewerbende.
