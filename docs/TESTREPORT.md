# Testreport – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.1.0 (Phase 1) |
| Testdatum | 09.12.2026 |
| Testplan | `TESTPLAN.md` |
| Gesamtbewertung | Alle ausgeführten automatisierten Tests bestanden. LDAP-Ergebnisse sind **Simulation** (Samba-Testcontainer). Reale Tests gegen das AD des Auftraggebers stehen aus (OE-24). **Die Anwendung ist nicht produktionsbereit.** |

## 1. Testumgebung

| Komponente | Version / Beschreibung |
|---|---|
| Ausführung | Entwicklungs-Container (Linux), Docker 29.9, Compose v5.7 |
| Backend-Tests | Python 3.13.18 (lokal); CI und Image verwenden Python 3.12 (Image: 3.12.16) |
| Datenbank (Tests) | PostgreSQL 17.12, Container `vr-test-db`; eigene Datenbank je Testlauf, Anwendungsrolle `recruiting_app` |
| Verzeichnisdienst | **Simulation:** Samba AD DC 4.19.5 (`deploy/test-ad`) mit Test-CA, LDAPS auf Port 636, fiktive Konten |
| E2E-Stack | `compose.yaml` mit selbst gebauten Images `vamireo-recruiting-backend:0.1.0` und `vamireo-recruiting-proxy:0.1.0` (nginx 1.30.8), PostgreSQL 17.12, Redis 7.4.12. Lokal wurde das Proxy-Image ohne den Paketupdate-Schritt gebaut, weil der Alpine-Spiegel aus der Testumgebung nicht erreichbar war. |
| Browser | Playwright 1.63.0, Chromium (headless) |
| Node | 22.23 |

## 2. Ergebnisse je Testart

| Testart | Befehl | Ergebnis |
|---|---|---|
| Backend: Unit, API, LDAP-Integration | `pytest -q` in `backend/` | **84 bestanden**, 0 fehlgeschlagen, 0 übersprungen |
| – davon Unit | `tests/unit` | 17 bestanden |
| – davon API | `tests/api` | 48 bestanden |
| – davon LDAP-Integration (Simulation) | `tests/ldap` | 19 bestanden |
| Backend: Lint / Format | `ruff check`, `ruff format --check` | ohne Befund |
| Backend: Typprüfung | `mypy app` | ohne Befund (65 Dateien) |
| Backend: Abhängigkeiten | `pip-audit --skip-editable` | keine bekannten Schwachstellen |
| Frontend: Lint / Format | `npm run lint` (ESLint, Prettier) | ohne Befund |
| Frontend: Typprüfung | `npm run typecheck` | ohne Befund |
| Frontend: Unit | `vitest run` | **3 bestanden** |
| Frontend: Abhängigkeiten | `npm audit --omit=dev` | 0 Schwachstellen |
| End-to-End | `npx playwright test` gegen den Compose-Stack | **5 bestanden** |
| Image-Scan (Trivy) | CI-Job `images` | Erster Lauf: **9 hohe Schwachstellen** im Backend-Image, alle in Debian-Paketen des Basis-Images (OpenSSL, glibc, zstd), alle mit verfügbarem Update. Behoben durch Paketupdate im Dockerfile; zweiter Lauf: Backend-Image **ohne Befund**. Proxy-Image (nginx 1.28.3): 14 Schwachstellen im nginx-Paket (5 kritisch, 9 hoch), weil die Linie 1.28 keine Korrekturen mehr erhält. Behoben durch Wechsel auf nginx 1.30 (stabile Linie). Dritter Lauf: **beide Images ohne kritische und hohe Befunde**. |
| CI-Workflow auf GitHub | `.github/workflows/ci.yml` | Letzter Lauf vollständig **bestanden**: `backend` (Lint, mypy, pytest mit Test-AD als Simulation, pip-audit), `frontend` (Lint, Typprüfung, Tests, Build, npm audit), `images` (Build, Trivy für beide Images) |

## 3. Abnahmetests Phase 1

Legende Status: **bestanden (S)** = automatisiert bestanden in simulierter Umgebung · **bestanden** = ohne Simulationsanteil · **teilweise** = Teil der Prüfkriterien nachgewiesen · **offen** = nicht ausgeführt.
Spalte „R ausstehend“: Der Test ist zusätzlich in der realen Testumgebung des Auftraggebers durchzuführen.

| AT | Prüfgegenstand | Ist-Ergebnis | Status | R ausstehend |
|---|---|---|---|---|
| AT-18 | Anmeldung mit Domänen-Zugangsdaten | LDAP-Anmeldung über LDAPS gegen Test-AD erfolgreich; Profil angelegt. Nur API-Ebene, nicht im Browser. | bestanden (S) | ja |
| AT-19 | Deaktiviertes AD-Konto | Anmeldung abgewiesen (401), kein Profil angelegt | bestanden (S) | ja |
| AT-38 | Lokale Konten | Anlage durch Admin, Erstanmeldung mit Pflicht-Passwortwechsel, gleiche Rechteprüfung wie LDAP (API und Browser) | bestanden | – |
| AT-42 | Admin ohne fachliche Rolle | Bewerbungsliste und -detail 403; Navigation ohne Bewerbungen; direkter API-Aufruf im Browser 403 | bestanden | – |
| AT-46 | Verbindung, Benutzer- und Gruppentest | Verbindungstest meldet TLS und erfolgreichen Bind; Benutzertest meldet Gruppenmitgliedschaft korrekt | bestanden (S) | ja |
| AT-47 | Gruppenmitglied meldet sich an | erfolgreich | bestanden (S) | ja |
| AT-48 | Kein Gruppenmitglied | abgewiesen (401), kein Profil angelegt | bestanden (S) | ja |
| AT-49 | Erstanmeldung | Profil mit Verzeichnis-ID angelegt, keine Rollen, keine fachlichen Rechte | bestanden (S) | ja |
| AT-50 | Rollen nur intern | Rolle intern vergeben und entzogen; AD-Gruppen vergeben keine Rollen | bestanden (S) | – |
| AT-51 | Entfernung aus Gruppe | Sitzung innerhalb des Intervalls gültig, nach (simuliertem) Ablauf beendet; Hintergrundjob beendet Sitzungen | bestanden (S) | ja |
| AT-52 | Deaktivierung im AD | keine neue Anmeldung; bestehende Sitzung nach Prüfung beendet | bestanden (S) | ja |
| AT-53 | AD nicht erreichbar | LDAP-Anmeldung 503; bestehende LDAP-Sitzung gesperrt (423); lokaler Admin funktioniert; nach Wiederherstellung freigegeben. Nichterreichbarkeit über falschen Port simuliert, Container nicht gestoppt. | bestanden (S) | ja |
| AT-54 | Konfiguration ohne Neustart | Änderung der Zugangsgruppe wirkt bei der nächsten Anmeldung im selben Prozess | bestanden (S) | – |
| AT-55 | Unabhängigkeit von ERP/Doku | Anmeldung ohne laufende andere VAMIREO-Anwendung erfolgreich (Teilnachweis) | teilweise | ja |
| AT-56 | Ungültige Zertifikate | fremde CA und falscher Hostname abgewiesen; keine Option zum Abschalten. **Abgelaufenes Zertifikat nicht getestet.** | teilweise (S) | ja |
| AT-57 | Mehrere Rollen, Einheiten, Vertretung | Rechte je Geltungsbereich kombiniert; Vertretung nur im Zeitraum; Zugriff über Mitgliedschaft | bestanden | – |
| AT-58 | Attributsync | Name und E-Mail aktualisiert, Rollen und Zuordnungen unverändert | bestanden (S) | – |
| AT-59 | Entzug sofort wirksam | nächste Anfrage 403 (API und Browser) | bestanden | – |
| AT-60 | Kein Zugriff ohne Recht | Konto ohne Rolle: Bewerbungsliste, Bewerbungsdetail und Verwaltungsendpunkte 403, keine Daten in der Antwort; jeder interne Endpunkt hat eine Policy (Abdeckungstest) | bestanden | – |
| AT-61 | Interne Deaktivierung | Sitzung sofort beendet; LDAP-Konto trotz Gruppe abgewiesen | bestanden (S) | – |
| AT-10 (Basis) | Fremde Bewerbung per URL | 404 ohne Hinweis auf Existenz; nur aktive Zuweisungen sichtbar | bestanden | – |
| AT-33 (vorab) | Installation in leerer Umgebung | Images gebaut, Stack aus leerem Zustand gestartet, Migrationen ausgeführt, alle Dienste `healthy`, Bereitschaftsprüfung `ok`. Manuell, noch nicht skriptgestützt. | teilweise | ja |
| AT-35 (vorab) | Parallelbetrieb | nicht ausgeführt | offen | ja |
| AT-36 (Teil) | Original-Logo unverändert | Ausgeliefertes Logo byte-identisch mit `assets/branding/…original.webp` (API und Browser). Optische Prüfung durch den Auftraggeber steht aus. | teilweise | – |

## 4. End-to-End-Tests (Playwright)

| Test | Ergebnis |
|---|---|
| Anmeldeseite zeigt das Original-Logo unverändert und lädt nichts Externes (UI-01, AT-36) | bestanden |
| Falsche Anmeldedaten: neutrale Meldung | bestanden |
| Administrator: Pflicht zur Zwei-Faktor-Anmeldung, danach Administration ohne Bewerberzugriff (AT-42) | bestanden |
| Benutzer anlegen, Rolle mit Begründung zuweisen, Erstanmeldung mit Passwortwechsel (AT-38, AT-50) | bestanden |
| Abmelden beendet die Sitzung; dunkles Design umschaltbar | bestanden |

## 5. Während der Phase gefundene und behobene Fehler

| Fehler | Behebung |
|---|---|
| Hintergrundjob zur LDAP-Revalidierung brach mit „FOR UPDATE cannot be applied to the nullable side of an outer join“ ab | Sperre auf `user_sessions` beschränkt (`of=UserSession`) |
| TOTP-Code innerhalb des Zeitfensters mehrfach verwendbar | letzter verwendeter Zeitschritt wird gespeichert; Wiederverwendung abgewiesen |
| Redis im Stack verweigerte Verbindungen (Protected Mode) | Redis mit Passwort aus Docker-Secret |
| Logo im Image nicht lesbar (Dateirechte) | Rechte im Dockerfile gesetzt |
| Weiterleitung `/` → `/app/` enthielt den internen Port | `absolute_redirect off` |
| Test-CA von Python 3.13 abgelehnt (fehlende Key-Usage) | Test-Zertifikate RFC-konform erzeugt |
| 21 Befunde der Typprüfung (u. a. fehlende `None`-Prüfungen) | behoben, mypy in CI aufgenommen |
| CI: Trivy-Action-Version nicht auflösbar | auf Commit von v0.36.0 gepinnt |
| Trivy: veraltete Systempakete im Basis-Image | Paketupdate beim Build; Build bricht ab, wenn der Paketspiegel nicht erreichbar ist |
| Trivy: nginx 1.28 mit kritischen Schwachstellen | Wechsel auf nginx 1.30; E2E-Tests und Rate-Limit danach erneut geprüft |

## 6. Offene Punkte für die Abnahme Phase 1

1. Reale Tests (Spalte „R ausstehend“) in der Testumgebung des Auftraggebers – Voraussetzung OE-24 und OE-01.
2. AT-56 um abgelaufenes Zertifikat ergänzen.
3. AT-35 (Parallelbetrieb) skriptgestützt nachweisen.
4. Fachliche Durchsicht von Oberfläche und Logo-Darstellung (AT-36/AT-37, OE-04).
