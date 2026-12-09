# Benutzerhandbuch – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.2.0 (Phasen 1 und 2) |
| Stand | 09.12.2026 |
| Zielgruppe | Personalabteilung und weitere berechtigte Mitarbeitende; Abschnitt 2 beschreibt das Portal aus Sicht der Bewerbenden |
| Umfang | Anmeldung, Bewerberportal, Stellen, Bewerbungseingang, manuelle Erfassung, Aufgaben und Benachrichtigungen. Die weitere Bearbeitung von Bewerbungen (Status, Fachbereich, Termine, Entscheidungen) folgt mit Phase 3 und ist in dieser Version noch nicht enthalten. |

Administrative Einstellungen (Benutzer, Rollen, LDAP, E-Mail, Vorlagen, Formular, Datenschutzhinweise) beschreibt `ADMINISTRATION.md`.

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

- Oben der **Anwendungsumschalter**: „recruiting“ ist der fachliche Bereich, „sys“ die Verwaltung (nur sichtbar, wenn Sie Verwaltungs- oder Konfigurationsrechte haben). Hat die Administration die Adressen von VAMIREO.doku, VAMIREO.erp oder VAMIREO.project hinterlegt, erscheinen diese Anwendungen ebenfalls.
- Darunter die Menüpunkte. **Bewerbungen** und **Stellen** sind Gruppen, die sich per Klick auf- und zuklappen lassen; die Gruppe der aktuellen Seite ist aufgeklappt. Der aktuelle Eintrag ist farbig hinterlegt und links markiert.
- Auf schmalen Bildschirmen (Smartphone) ist die Navigation eingeklappt und öffnet sich über die Schaltfläche „Navigation“ links in der Kopfzeile.

### 1.2 Benutzereinstellungen

Über das Zahnrad oder das Benutzermenü erreichbar:

- **Profil:** Name, Benutzername, E-Mail-Adresse und Kontotyp. Bei Unternehmenskonten kommen Name und E-Mail-Adresse aus dem Active Directory.
- **Profilbild:** freiwillig, PNG, JPG oder WEBP bis 1 MB. Es erscheint derzeit in Ihrer Kopfzeile; künftig wird es auch anderen Mitarbeitenden angezeigt, etwa wenn Ihnen eine Bewerbung weitergegeben wird. Ohne Bild werden Ihre Initialen angezeigt. „Bild entfernen“ löscht es vollständig.
- **Darstellung:** helles oder dunkles Design. Die Einstellung gilt für diesen Browser. Kopfzeile und Seitennavigation bleiben immer im VAMIREO-Design.
- **Passwort ändern** (nur lokale Konten) und **Zwei-Faktor-Anmeldung**.

## 2. Bewerberportal (Sicht der Bewerbenden)

Das Portal ist ohne Anmeldung unter `https://<Adresse>/karriere/` erreichbar und auf Smartphones bedienbar.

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
- Der Ausschreibungstext ist reiner Text. Leerzeilen trennen Absätze; Formatierungen wie Fettdruck sind in dieser Version nicht möglich.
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

**Arbeitsbereich → Bewerbungen** (Recht `application.list_summary`) zeigt die Bewerbungen in Ihrem Zuständigkeitsbereich mit Nummer, Stelle, Status, Eingang, Herkunft und Bearbeitungsfrist. Die Suche findet Bewerbungsnummer und Stellenbezeichnung. Überfällige Bewerbungen sind markiert.

### 4.3 Bewerbungsdetail

Die Detailansicht (Recht `application.read`) zeigt:

- **Kontakt** und **Angaben** (frühester Eintritt, Wochenarbeitszeit, persönliche Nachricht, Zusatzfragen),
- **Verfahren:** Stelle oder Initiativbewerbung, Herkunft, Eingang, Bearbeitungsfrist, zuständige Person, angezeigte Version der Datenschutzhinweise,
- **Unterlagen** mit Prüfstatus: „Wird geprüft“, „Geprüft“ (herunterladbar), „Gesperrt (Schadsoftware)“ oder „Prüfung fehlgeschlagen“. Nur geprüfte Dateien lassen sich öffnen. Jeder Abruf wird protokolliert.
- **E-Mails** an die Bewerberin bzw. den Bewerber mit Versandstatus. Eine fehlgeschlagene Nachricht kann mit „Erneut senden“ wieder eingereiht werden.
- **Statusverlauf.**

Jeder Aufruf einer Bewerbung wird im Audit-Protokoll vermerkt.

### 4.4 Manuelle Erfassung

**Arbeitsbereich → Bewerbung erfassen** (Recht `application.create_manual`) für Bewerbungen per Post, E-Mail oder persönlicher Abgabe:

1. Stelle wählen oder „Initiativbewerbung“ ankreuzen und die zuständige Organisationseinheit wählen.
2. Herkunft (E-Mail, Post, persönliche Übergabe, Personalvermittlung, externes Jobportal, Sonstige; optional mit Erläuterung) und Eingangsdatum angeben. Das Eingangsdatum ist mit dem aktuellen Zeitpunkt vorbelegt und darf nicht in der Zukunft liegen.
3. Persönliche Angaben erfassen. Die E-Mail-Adresse ist optional.
4. Unterlagen hochladen (gescannt oder aus der E-Mail gespeichert).
5. Bestätigen, dass die Datenschutzhinweise ausgehändigt bzw. übermittelt wurden.
6. Optional „Eingangsbestätigung senden“ (nur mit E-Mail-Adresse).

Nach dem Speichern öffnet sich die neue Bewerbung.

## 5. Hinweise zum Datenschutz

- Bewerbungsunterlagen nicht lokal speichern oder per E-Mail weiterleiten. Die Anwendung versendet nie Anhänge; interne Benachrichtigungen enthalten nur einen Link, der eine Anmeldung erfordert.
- Sie sehen nur Bewerbungen in Ihrem Geltungsbereich. Eine fremde Bewerbung ist auch über ihre Adresse nicht abrufbar.
- Die Anwendung trifft keine automatischen Entscheidungen über Bewerbende.
