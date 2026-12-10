# CLAUDE.md – Arbeitsregeln für VAMIREO.recruiting

Verbindliche Grundlage ist `docs/PFLICHTENHEFT_VAMIREO_recruiting.md`. Vor Änderungen die passenden Planungsdokumente in `docs/` lesen.

## Projektstand

- Aktuelle Phase steht in `docs/ENTWICKLUNGSPLAN.md` (Kopfzeile „Aktueller Projektstatus“). Bei Phasenwechsel aktualisieren.
- Die Anwendung niemals als produktionsbereit bezeichnen, solange die Definition of Done (§33) nicht erfüllt und die Freigabe durch den Auftraggeber nicht erfolgt ist.

## Nicht verhandelbare Regeln

1. **Keine realen Bewerberdaten** in Code, Tests, Fixtures, Logs, Commits oder externen Diensten. Nur fiktive Daten.
2. **Keine externen KI-Dienste** für Bewerberdaten; keine automatisierte Bewertung, Auswahl oder Ablehnung.
3. **Jede fachliche Aktion serverseitig autorisieren** über `app/authz` (objektbezogen, Geltungsbereich). Neue Endpunkte ohne Policy-Prüfung lassen den Policy-Abdeckungstest fehlschlagen – nicht umgehen.
4. **Statusübergänge nur über `app/workflow`**; die Matrix in `docs/WORKFLOW_STATUSMATRIX.md` und der Code müssen übereinstimmen.
5. **Administratoren erhalten nie automatisch fachliche Rechte.** Neue Benutzer haben keine Rechte.
6. **Genau eine AD-Zugangsgruppe.** Rollen werden ausschließlich intern vergeben. LDAP-Zertifikatsprüfung ist nicht abschaltbar.
7. **Keine Geheimnisse** im Repository, in Logs oder API-Antworten. Keine Bewerberdaten in technischen Logs.
8. **Original-Logo** aus `assets/branding/` unverändert verwenden; kein Ersatzlogo erzeugen.
9. **Keine Platzhalter als fertig ausgeben.** Nicht implementierte Funktionen sind in der Oberfläche nicht sichtbar und in der Anforderungsmatrix nicht als umgesetzt markiert.
10. **Keine externen Laufzeitabhängigkeiten** (CDN, Webfonts, CAPTCHA-Dienste).

## Arbeitsweise

- Oberfläche, Fehlermeldungen und Dokumentation auf Deutsch; Code-Bezeichner auf Englisch, fachliche Statusschlüssel auf Deutsch (siehe Statusmatrix).
- Zeitpunkte als UTC speichern, fachlich in `Europe/Berlin` rechnen und anzeigen.
- Nach jeder Phase: Tests ausführen, `docs/TESTREPORT.md` und `docs/ANFORDERUNGSMATRIX.md` aktualisieren, `CHANGELOG.md` ergänzen. Nicht ausgeführte Tests nie als bestanden ausweisen; Simulationen (Test-AD, Mailpit) kennzeichnen.
- Entscheidungen mit Auswirkung auf den Auftraggeber in `docs/OFFENE_ENTSCHEIDUNGEN.md` eintragen statt stillschweigend festzulegen.
- **Handbuch fortschreiben:** Jede Änderung an Bedienung oder Administration ergänzt im selben Commit `docs/BENUTZERHANDBUCH.md` bzw. `docs/ADMINISTRATION.md` (Wunsch des Auftraggebers, 0.3.1). Beide erscheinen in der Anwendung unter sys → Info → Handbuch; `CHANGELOG.md` speist die Software-Info.
