# Workflow- und Statusübergangsmatrix – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Dokumentstatus | Entwurf zur Abstimmung (Planungsphase gemäß Pflichtenheft §33) |
| Bezug | WF-01 bis WF-06, VG-01, EM-01, BET-01, DS-01 |
| Stand | 09.12.2026 |

> Diese Matrix ist die fachliche Vorlage für `backend/app/workflow/transitions.py`. Im Code wird sie als Daten abgebildet; API, Kanban-Ansicht und automatisierte Tests leiten sich davon ab. Nicht aufgeführte Übergänge sind **unzulässig** und werden serverseitig abgewiesen (AT-27).

## 1. Status

| Schlüssel | Anzeige | Kategorie | Bedeutung |
|---|---|---|---|
| `neu_eingegangen` | Neu eingegangen | aktiv | Bewerbung erfasst |
| `in_pruefung` | In Prüfung | aktiv | Personalabteilung prüft |
| `unterlagen_angefordert` | Unterlagen angefordert | aktiv | Rückmeldung der Bewerberin bzw. des Bewerbers steht aus |
| `im_fachbereich` | Im Fachbereich | aktiv | Mindestens eine aktive Zuweisung |
| `einladung_vorgeschlagen` | Einladung vorgeschlagen | aktiv | Positive Fachbereichsentscheidung, wartet auf Freigabe |
| `ablehnung_vorgeschlagen` | Ablehnung vorgeschlagen | aktiv | Negative Fachbereichsentscheidung, wartet auf Freigabe |
| `zurueckgestellt` | Zurückgestellt | aktiv | Wiedervorlage festgelegt |
| `eingeladen` | Eingeladen | aktiv | Einladung an SMTP übergeben |
| `gespraech_durchgefuehrt` | Gespräch durchgeführt | aktiv | Vorstellungsgespräch erfolgt |
| `in_entscheidungsfindung` | In Entscheidungsfindung | aktiv | Abschließende Prüfung |
| `zusage_erteilt` | Zusage erteilt | aktiv | Zusage an SMTP übergeben |
| `eingestellt` | Eingestellt | beendet | Verfahren erfolgreich beendet |
| `abgelehnt` | Abgelehnt | beendet | Absage an SMTP übergeben (bzw. dokumentiert anderweitig mitgeteilt, siehe §4) |
| `zurueckgezogen` | Zurückgezogen | beendet | Bewerbung von der Bewerberin bzw. dem Bewerber zurückgezogen |
| `abgeschlossen` | Abgeschlossen | beendet | Verfahren administrativ beendet |

Bei Eintritt in einen **beendeten** Status geschieht automatisch:

- Offene Aufgaben, Wiedervorlagen und Eskalationen der Bewerbung werden `aufgehoben`. Es folgen keine weiteren Erinnerungen (AT-45).
- Aktive Zuweisungen werden `beendet`.
- `retention_until` wird nach der passenden Aufbewahrungsregel berechnet (AT-17).
- `application_facts` wird geschrieben bzw. aktualisiert.

## 2. Übergangsmatrix

Legende:

- **Recht** = erforderliches Recht aus `ROLLEN_RECHTE.md`, immer im Geltungsbereich der Bewerbung.
- **V** = versandgekoppelt: Der Zielstatus wird erst gesetzt, wenn die zugehörige E-Mail **an SMTP übergeben** wurde (§3).
- **SYS** = Übergang durch das System.

| ID | Von | Nach | Auslöser / Recht | Vorbedingungen | Pflichtangaben | Folgeaktionen |
|---|---|---|---|---|---|---|
| T01 | – | `neu_eingegangen` | Onlinebewerbung (öffentlich) oder `application.create_manual` | Online: Stelle annahmefähig oder Initiativbewerbung; Pflichtfelder gültig; `submission_key` neu | Pflichtfelder des Formulars; manuell zusätzlich Herkunft und Eingangsdatum | Nummer vergeben; Eingangszeitpunkt; Aufgabe `eingang_pruefen` an zuständige Personalabteilung; Nachricht Eingangsbestätigung (online immer, manuell wählbar); interne Benachrichtigung HR; Audit |
| T02 | `neu_eingegangen` | `in_pruefung` | `application.transition` | – | – | Verantwortliche Person = handelnde Person, falls leer; Audit |
| T03 | `neu_eingegangen`, `in_pruefung` | `unterlagen_angefordert` | `application.transition` | E-Mail-Adresse vorhanden | Liste angeforderter Unterlagen; Rückmeldefrist | E-Mail `unterlagenanforderung` (Status wird sofort gesetzt; Versandstatus separat sichtbar); Aufgabe mit Frist |
| T04 | `unterlagen_angefordert` | `in_pruefung` | `application.transition` oder SYS (Dokument nachgereicht durch HR) | – | – | Aufgabe erledigt |
| T05 | `neu_eingegangen`, `in_pruefung`, `unterlagen_angefordert` | `im_fachbereich` | `application.assign` | Stelle oder Fachbereich zugeordnet; mindestens eine Zuweisung (Fachbereich und/oder Person) | Zuweisungsziel(e); optional Frist | Zuweisungen anlegen; Aufgabe `fachbereich_sichten` je Zuweisung; interne E-Mail `interne_weiterleitung` mit authentifizierungspflichtigem Link, **ohne Anhänge**; Audit |
| T06 | `im_fachbereich`, `zurueckgestellt` | `einladung_vorgeschlagen` | `application.decide` (Scope `assigned`) | Eigene aktive Zuweisung; Aggregationsregel §5 ergibt „einheitlich Einladung“ | – (optional: Begründung, Terminvorschläge, Ort, Teilnehmer, Bemerkung) | Entscheidung speichern; Aufgabe `freigabe_einladung` an HR; Benachrichtigung HR |
| T07 | `im_fachbereich`, `zurueckgestellt` | `ablehnung_vorgeschlagen` | `application.decide` | wie T06, Ergebnis „einheitlich Ablehnung“ | – (optional: interner Ablehnungsgrund, Bemerkung) | Entscheidung speichern; Aufgabe `freigabe_absage` an HR; Benachrichtigung HR; **keine externe Nachricht** (AT-12) |
| T08 | `im_fachbereich`, `zurueckgestellt` | `zurueckgestellt` | `application.decide` | wie T06, Ergebnis „Vertagung“ (§5) | Wiedervorlagedatum > heute, Grund, verantwortliche Person (AT-13) | Wiedervorlage anlegen (ersetzt vorherige offene); optional Zwischenbescheid (nur mit Freigabe/Direktversand-Recht); Benachrichtigung HR |
| T09 | `in_pruefung`, `unterlagen_angefordert` | `zurueckgestellt` | `application.transition` | – | wie T08 | Wiedervorlage; optional Zwischenbescheid |
| T10 | `zurueckgestellt` | `in_pruefung` | `application.transition` | – | – | Offene Wiedervorlage `erledigt` |
| T11 | `zurueckgestellt` | `im_fachbereich` | `application.assign` | mindestens eine aktive Zuweisung | – | wie T05 |
| T12 | `einladung_vorgeschlagen`, `in_pruefung`, `im_fachbereich` | `eingeladen` **V** | `application.release` (HR) **oder** `application.decide` + `application.send_direct` (Fachbereich, nur aus `im_fachbereich`/`zurueckgestellt`) | Gesprächstermin angelegt oder Terminvorschlag im Text; Vorlage vollständig auflösbar; Freigaberegeln (BET-01) erfüllt | Termin (Datum, Uhrzeit, Dauer, Ort/Link, Ansprechpartner) | E-Mail `einladung` mit optionaler ICS-Datei; nach SMTP-Übergabe Status setzen; Aufgabe erledigt; Audit (AT-16, AT-39) |
| T13 | `einladung_vorgeschlagen` | `in_pruefung` / `im_fachbereich` | `application.transition` | – | Begründung (intern) | Vorschlag `superseded`; ggf. neue Zuweisung |
| T14 | `ablehnung_vorgeschlagen`, `in_pruefung`, `unterlagen_angefordert`, `zurueckgestellt`, `gespraech_durchgefuehrt`, `in_entscheidungsfindung` | `abgelehnt` **V** | `application.release` | Vorlage `absage` auflösbar; interne Gründe werden nicht übernommen (§6) | – | E-Mail `absage`; nach Übergabe Status setzen; Löschdatum berechnen; Abschlussaktionen §1 (AT-17) |
| T15 | `im_fachbereich`, `zurueckgestellt` | `abgelehnt` **V** | `application.decide` + `application.send_direct` | wie T14 | – | wie T14 |
| T16 | `ablehnung_vorgeschlagen` | `in_pruefung` / `im_fachbereich` | `application.transition` | – | Begründung (intern) | Vorschlag `superseded` |
| T17 | `eingeladen` | `gespraech_durchgefuehrt` | `interview.record` | Ein Termin mit `starts_at ≤ jetzt` | Gesprächsergebnis (positiv/negativ/offen) | Termin `durchgefuehrt`; Notizen; Aufgabe „Abschließende Entscheidung“ an HR |
| T18 | `eingeladen` | `in_pruefung` | `application.transition` | Termin abgesagt | Begründung | E-Mail `terminabsage` (wenn gewünscht); Termin `abgesagt` |
| T19 | `gespraech_durchgefuehrt` | `in_entscheidungsfindung` | `application.transition` | – | – | Freigabeanfragen anlegen, falls Regeln für T21 bestehen |
| T20 | `gespraech_durchgefuehrt`, `in_entscheidungsfindung` | `eingeladen` **V** | `application.release` | weiterer Termin | Termin | Zweitgespräch: E-Mail `einladung` |
| T21 | `in_entscheidungsfindung` | `zusage_erteilt` **V** | `application.release` | Alle erforderlichen Freigaben (BET-01) `erteilt` | Eintrittsdatum (optional) | E-Mail `zusage`; nach Übergabe Status setzen |
| T22 | `zusage_erteilt` | `eingestellt` | `application.transition` | – | Eintrittsdatum | Abschlussaktionen §1; Hinweis auf Übergabe in die Personalakte außerhalb des Systems |
| T23 | alle aktiven Status | `zurueckgezogen` | `application.close` | – | Datum und Kanal der Rücknahme | Abschlussaktionen §1; laufende Termine absagen (optional E-Mail) |
| T24 | `eingestellt`, `abgelehnt`, `zurueckgezogen` | `abgeschlossen` | `application.close` | – | – | Verfahren administrativ geschlossen; Löschdatum bleibt bzw. wird nach Regel neu berechnet |
| T25 | alle aktiven Status | `abgeschlossen` | `application.close` | – | Begründung (z. B. „Stelle entfallen“); Angabe, ob und wie die Bewerberin bzw. der Bewerber informiert wurde | Abschlussaktionen §1 |
| T26 | `ablehnung_vorgeschlagen` und Status aus T14 | `abgelehnt` | `application.release` | Option „Absage anderweitig mitgeteilt“ ist in der Konfiguration aktiviert (OE-15) | Kanal (Post/Telefon/persönlich), Datum, Bemerkung | wie T14, aber ohne E-Mail; Kommunikationseintrag „manuell dokumentiert“ |
| T27 | `im_fachbereich` | `in_pruefung` | `application.transition` | – (Vorschlag OE-33, z. B. nach Entzug aller Zuweisungen) | Begründung (intern) | Aktive Zuweisungen werden entzogen, offene Sichtungsaufgaben aufgehoben; Entscheidungen bleiben in der Akte |

**Umsetzungsstand 0.4.0:** T01–T27 sind umgesetzt (`backend/app/workflow/transitions.py`, Abgleich mit dieser Tabelle durch `tests/api/test_workflow.py::test_matrix_document_matches_code`). Termine werden bei T12/T20 als Gesprächstermin (Tabelle `interviews`) mit Kalenderdatei angelegt; der Termin gilt erst nach Übergabe der Einladung als versendet. T17 ist erst ab Terminbeginn möglich und dokumentiert den zuletzt versendeten geplanten Termin. Bei T18 ist die E-Mail `terminabsage` abwählbar. Bei T23 und T25 werden geplante Termine abgesagt und interne Teilnehmende informiert; eine Terminabsage an die Bewerberin bzw. den Bewerber wird dabei nicht automatisch versendet (T23: Rückzug geht von ihr bzw. ihm aus; T25: die Information wird im Übergang dokumentiert). **Seit 0.5.0:** T19 legt Beteiligungsanfragen nach den aktiven Regeln an; T21 wird abgewiesen, solange eine erforderliche Freigabe nicht erteilt ist. Beim Eintritt in einen beendeten Status (T14, T15, T22, T23, T24, T25, T26) wird das Löschdatum nach der Aufbewahrungsregel berechnet und offene Beteiligungsanfragen werden zurückgezogen. Ist die Verarbeitung eingeschränkt (DS-02), sind alle Übergänge gesperrt.

**Nicht vorgesehen (abgewiesen):** Wiedereröffnung beendeter Verfahren (stattdessen neue Bewerbung, siehe OE-15). Rücksprung aus `zusage_erteilt` außer über T23/T25. Jede Statusänderung durch Personen ohne passendes Recht, auch über die Kanban-Ansicht oder einen direkten API-Aufruf.

## 3. Versandgekoppelte Übergänge (V)

Für T12, T14, T15, T20 und T21 gilt das Pflichtenheft-Verständnis: Eingeladen, Abgelehnt und Zusage erteilt bedeuten „an SMTP übergeben“.

1. Die Freigabe prüft Recht, Vorbedingungen und Version. Dann schreibt sie in **einer** Transaktion:
   - `email_messages` (Status `ausstehend`, `linked_transition = {id, from, to, initiated_by}`)
   - `applications.pending_transition` (Zielstatus, Nachrichten-ID)
   - Audit
2. In der Oberfläche erscheint die Bewerbung mit dem alten Status und dem Hinweis „Versand ausstehend → *Zielstatus*“.
3. Nach erfolgreicher SMTP-Übergabe vollzieht der Worker den Übergang als `actor_type = system` mit `initiated_by_user_id`. Vorher prüft er, dass sich Status und `pending_transition` zwischenzeitlich nicht geändert haben.
4. Schlägt der Versand endgültig fehl, bleibt der alte Status bestehen und `pending_transition` behält die Fehlermarke. Die Personalabteilung erhält eine Aufgabe `versand_fehlgeschlagen` und kann erneut senden, die Adresse korrigieren, den Vorgang abbrechen oder (bei Absagen, falls aktiviert) T26 wählen. Fehlgeschlagene Nachrichten werden nie als versendet dargestellt (AT-16).
5. Solange ein Übergang aussteht, sind weitere Statusübergänge gesperrt. Ausgenommen sind „Versand abbrechen“ und T23.
6. „Versand abbrechen“ (Personalabteilung mit `application.release` oder die auslösende Person) setzt eine noch nicht übergebene Nachricht auf `abgebrochen`; der Status bleibt unverändert. Eine Nachricht, die gerade übergeben wird, kann nicht abgebrochen werden.

## 4. Fachbereichsentscheidungen (WF-04)

| Entscheidung | Pflicht | Optional | Ergebnis ohne `send_direct` | Ergebnis mit `send_direct` |
|---|---|---|---|---|
| Einladung | – | Begründung, Terminvorschlag, Ort, Teilnehmer, Bemerkung | Vorschlag; HR wird benachrichtigt (AT-11) | Wahlweise Vorschlag **oder** direkter Versand (T12) |
| Ablehnung | – | interner Ablehnungsgrund, Bemerkung | Vorschlag; HR benachrichtigt; keine externe Nachricht (AT-12) | Wahlweise Vorschlag **oder** direkter Versand (T15) |
| Auf später vertagen | Wiedervorlagedatum (> heute), Grund, verantwortliche Person | Zwischenbescheid | Status `zurueckgestellt`; Wiedervorlage; HR benachrichtigt. Der Zwischenbescheid wird als Vorschlag an HR übergeben | Zwischenbescheid kann direkt versendet werden |

Die Oberfläche zeigt die drei Möglichkeiten als deutlich getrennte, gleichrangige Schaltflächen. Bei direktem Versand folgt immer eine Vorschau mit ausdrücklicher Bestätigung.

## 5. Mehrere zuständige Fachbereiche

- Jede Zuweisung hat ihre eigene Entscheidung (`decisions.assignment_id`). Alle Einzelentscheidungen bleiben in der Akte sichtbar und unveränderlich gespeichert. Eine neue Entscheidung derselben Zuweisung ersetzt die alte (`superseded_at`), löscht sie aber nicht.
- **Aggregationsregel** (Vorschlag, OE-16), ausgewertet nach jeder Entscheidung:

| Lage der aktiven Zuweisungen | Status der Bewerbung | Zusätzlich |
|---|---|---|
| noch nicht alle entschieden, bisher einheitlich | bleibt `im_fachbereich` | HR erhält Hinweis über Teilentscheidung |
| alle entschieden: nur Einladung | `einladung_vorgeschlagen` | Aufgabe `freigabe_einladung` |
| alle entschieden: nur Ablehnung | `ablehnung_vorgeschlagen` | Aufgabe `freigabe_absage` |
| alle entschieden: nur Vertagung | `zurueckgestellt` | frühestes Wiedervorlagedatum ist maßgeblich |
| widersprüchlich (z. B. Einladung + Ablehnung) | bleibt `im_fachbereich` | Aufgabe `widerspruch_klaeren` an HR. **Keine automatische Ablehnung.** HR entscheidet über T12, T14, T13/T16 oder neue Zuweisung |

- Direktversand ist bei mehreren aktiven Zuweisungen nur möglich, wenn alle anderen Zuweisungen bereits einheitlich entschieden haben. Andernfalls wird er abgewiesen, und die Person kann nur einen Vorschlag abgeben.

## 6. Schutz interner Informationen in externen Nachrichten

- Externe Vorlagen (`audience = extern`) können nur auf eine Allowlist von Platzhaltern zugreifen: Name, Stelle, Nummer, Termin, Ort, Ansprechpartner, Unternehmen, Fristen. Interne Felder (Ablehnungsgrund, Notizen, Bewertungen, Entscheidungsbemerkungen) stehen im Vorlagenkontext **nicht** zur Verfügung. Ein Platzhalter wie `{{ablehnungsgrund}}` führt deshalb schon beim Speichern der Vorlage zu einem Fehler.
- Vor manuellem Versand zeigt die Oberfläche eine Vorschau; der Text ist editierbar. Ein Hinweis erscheint, wenn Teile einer internen Bemerkung im Text vorkommen (einfacher Textabgleich).

## 7. Optimistische Sperre und gleichzeitige Bearbeitung

- Jede Workflow-Aktion sendet `expected_version`. Das Backend führt `UPDATE … WHERE id = :id AND version = :expected` aus. Betrifft das keine Zeile, antwortet es mit `409 Conflict` samt aktuellem Stand (AT-26).
- Die Oberfläche zeigt dann: „Die Bewerbung wurde zwischenzeitlich von *Name* geändert (neuer Status: …). Bitte prüfen Sie den aktuellen Stand.“ Es gibt keine automatische Wiederholung.
- Entscheidungen verschiedener Zuweisungen sperren nur ihre eigene Zuweisung. Die Aggregation (§5) läuft unter einer Zeilensperre der Bewerbung, sodass zwei gleichzeitige Entscheidungen konsistent zusammengeführt werden.

## 8. Kanban-Ansicht (DB-01)

- Spalten entsprechen den aktiven Status (beendete Status sind optional einblendbar).
- Beim Ziehen fragt die Oberfläche die zulässigen Zielstatus für Benutzer und Objekt ab (`GET /applications/{id}/transitions`). Nur diese Spalten sind als Ziel aktiv.
- Übergänge mit Pflichtangaben oder Versand öffnen den passenden Dialog. Der Drop allein ändert nichts.
- Tastaturbedienung: Karte fokussieren → Leertaste → Pfeiltasten → Leertaste. Alternativ gibt es auf jeder Karte ein Menü „Status ändern“.
- Für Kanban und Bewerberakte gelten dieselben Endpunkte und dieselbe Prüfung. Es gibt keinen eigenen Kanban-Endpunkt.

## 9. Wiedervorlagen (WF-05)

| Schritt | Regel |
|---|---|
| Anlage | Datum > heute (Europe/Berlin), Grund nicht leer, verantwortliche Person aktiv und mit Zugriff auf die Bewerbung. Sonst wird die Speicherung abgewiesen (AT-13) |
| Fälligkeit | Stündlicher Job: `status = offen AND due_date ≤ heute` → in **einer** Transaktion `status = faellig`, Aufgabe `wiedervorlage`, Benachrichtigung der verantwortlichen Person. Die Zeilensperre (`FOR UPDATE SKIP LOCKED`) und der Statuswechsel verhindern Doppelbenachrichtigung bei Jobwiederholung (AT-14) |
| Anzeige | Dashboard „Fällige Wiedervorlagen“, Aufgabenliste, Kalender |
| Erneute Entscheidung | Aus `zurueckgestellt` über T06/T07/T08/T10/T11. Die Wiedervorlage wird dabei `erledigt` |
| Abschluss | Beendete Verfahren heben Wiedervorlagen auf |
| Aufbewahrung | Eine Vertagung verlängert keine Löschfrist. Ist die Bewerbung inzwischen löschfällig (z. B. nach Rückzug), hat die Löschregel Vorrang |

## 10. Aufgaben und Eskalation (DB-02)

- Aufgaben entstehen durch T01, T05, T06–T08, Wiedervorlagen, Versandfehler, Beteiligungen und Löschsperrprüfungen. Jede Aufgabe hat eine Bearbeitungsfrist (konfigurierbar je Aufgabentyp).
- Eskalationsstufen werden ab `created_at` in **Arbeitstagen** gezählt (Mo–Fr ohne Feiertage aus `holidays`):

| Stufe | Standard | Empfänger |
|---|---|---|
| 1 | nach 3 Arbeitstagen | verantwortliche Person / Zuweisung |
| 2 | nach 5 Arbeitstagen | verantwortliche Person und Personalabteilung |
| 3 | nach 10 Arbeitstagen | Eskalationsziel der Organisationseinheit (`org_units.escalation_target_user_id`, sonst die nächsthöhere Einheit) |

- Ein stündlicher Job erzeugt je erreichter Stufe genau ein `escalation_events` (eindeutiger Schlüssel `(task_id, level)`) und die zugehörigen Nachrichten in derselben Transaktion (AT-15).
- Erledigte oder aufgehobene Aufgaben lösen nichts mehr aus (AT-45).

## 11. Übersicht: E-Mail-Auslöser

| Vorlage | Auslöser | Empfänger | Automatisch? |
|---|---|---|---|
| `eingangsbestaetigung` / `_initiativ` | T01 | Bewerber | online ja; manuell wählbar |
| interne Benachrichtigung (Eingang) | T01 | zuständige HR | ja |
| `unterlagenanforderung` | T03 | Bewerber | ja, mit Vorschau |
| `interne_weiterleitung` | T05, T11 | Zugewiesene | ja |
| `zwischenbescheid` | T08/T09 optional | Bewerber | nach Freigabe oder Direktversand |
| `einladung` | T12, T20 | Bewerber (+ ICS) | nach Freigabe/Direktversand, mit Vorschau |
| `terminverschiebung` | Termin geändert | Bewerber (+ ICS-Update) | mit Vorschau |
| `terminabsage` | Termin abgesagt (T18, T23) | Bewerber (+ ICS-Cancel) | mit Vorschau |
| `absage` | T14, T15 | Bewerber | nach Freigabe/Direktversand, mit Vorschau |
| `zusage` | T21 | Bewerber | nach Freigabe, mit Vorschau |
| `pool_einwilligung` | Pool-Anfrage | Bewerber | manuell |
| `erinnerung` | Wiedervorlage fällig, Eskalation Stufe 1/2 | intern | ja |
| `eskalation` | Eskalation Stufe 3 | intern | ja |

Interne Nachrichten enthalten nur Nummer, Stelle, Aufgabe und einen Link zur Anwendung. Sie enthalten keine Bewerbungsunterlagen und keine Inhalte der Akte (WF-03).
