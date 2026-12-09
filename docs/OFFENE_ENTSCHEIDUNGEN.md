# Offene Entscheidungen – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Stand | 09.12.2026 |
| Zweck | Liste aller Punkte, die vor der Produktivfreigabe (teilweise auch früher) durch den Auftraggeber zu entscheiden sind. Bis dahin arbeitet die Entwicklung mit dem genannten **Vorschlag**. |

Status: **offen** · **vorgeschlagen** (Vorschlag liegt vor, Bestätigung fehlt) · **entschieden**

Spalte „Spätestens“: bis zu welcher Phase eine Entscheidung benötigt wird, damit keine Nacharbeit entsteht.

| ID | Thema | Vorschlag / Annahme für die Entwicklung | Entscheidet | Spätestens | Status |
|---|---|---|---|---|---|
| OE-01 | Name/DN der einzigen AD-Zugangsgruppe, LDAP-Server, Port, LDAPS oder STARTTLS, Bind-Konto, CA-Zertifikate; verschachtelte Gruppen auswerten? | Gruppe `VAMIREO-recruiting`; LDAPS 636; verschachtelte Gruppen **aus** | IT | vor Produktivfreigabe (Test-AD bis Ende Phase 1) | offen |
| OE-02 | Prüfintervall für bestehende LDAP-Sitzungen | 5 Minuten | IT / Datenschutz | vor Produktivfreigabe | vorgeschlagen |
| OE-03 | SMTP-Verbindungsdaten, Absenderadresse und -name, Reply-To; ist ein unverschlüsseltes internes Relay zulässig? | STARTTLS Pflicht; unverschlüsselt nur nach ausdrücklicher Admin-Bestätigung (so in 0.2.0 umgesetzt: STARTTLS oder TLS mit Zertifikats- und Hostnamenprüfung; unverschlüsseltes Relay nur mit Bestätigung und ohne Anmeldung; Versand bis zur Einrichtung ausgeschaltet, E-Mails bleiben in der Warteschlange) | IT | vor Produktivfreigabe | offen |
| OE-04 | Corporate-Design-Referenzen von VAMIREO.erp/doku (Screenshots, Farbpalette, Schrift, Symbolsprache); Logo als Vektor (SVG) oder PNG mit Transparenz, Varianten für Dunkelmodus und Favicon; Verhältnis Dachmarke „VAMIREO“ zu Produktlogo „VAMIREO.recruiting“. Das Dachmarkenlogo „VAMIREO“ wurde am 09.12.2026 nur als Bildvorschau im Chat übermittelt; die Datei liegt noch nicht im Repository | Vorläufige Tokens laut `ARCHITEKTUR.md` §11; Systemschrift; bereitgestelltes Logo unverändert | Auftraggeber | Phase 2 (Portal) | offen |
| OE-05 | Bestätigung des Technologie-Stacks; Referenzumgebung (CPU, RAM, Datenträger) für Leistungs- und Wiederherstellungstests | Stack wie Pflichtenheft; Referenz 4 vCPU, 8 GB RAM, SSD | IT | Phase 6 | vorgeschlagen |
| OE-06 | Bearbeitungsfristen je Aufgabentyp; Eskalationsstufen; übergeordnete Stelle je Organisationseinheit | 3 / 5 / 10 Arbeitstage; Ziel aus Organisationsstruktur (0.2.0: Frist für neue Bewerbungen 3 Werktage, einstellbar; Feiertage werden erst ab Phase 3 berücksichtigt) | Personalabteilung | Phase 3 | vorgeschlagen |
| OE-07 | Welche Fachbereiche erhalten das Recht zum Direktversand von Einladungen/Absagen? | Niemand (Standard) | Personalabteilung / Geschäftsführung | Phase 3 | offen |
| OE-08 | Aufbewahrungsfristen je Abschlussart: Absage, Rückzug, Einstellung (Recruiting-Daten nach Übergabe in Personalakte), administrativer Abschluss, Initiativbewerbung ohne Verfahren; Aufbewahrung von Kommunikations-, Audit- und Backupdaten | Absage 6 Monate; Rückzug 6 Monate; Einstellung 3 Monate nach Eintritt; Audit-Log 24 Monate; Backups 30 Tage | Datenschutz / Personalabteilung | Phase 5 | offen |
| OE-09 | Texte der Datenschutzhinweise (Portal, manuelle Erfassung) und der Pool-Einwilligung; Rechtsgrundlagen | Platzhaltertexte, deutlich als „Entwurf – nicht freigegeben“ gekennzeichnet (0.2.0: Entwurfstexte für Portal und manuelle Erfassung; im Portal mit Warnhinweis; neue Fassungen über die Administration veröffentlichbar) | Datenschutz | Phase 2 bzw. 5 | offen |
| OE-10 | Beteiligungsprozesse: Welche Interessenvertretung(en) (Betriebsrat, ggf. weitere), wann ist die Schwerbehindertenvertretung zu beteiligen, wird eine Angabe zur Schwerbehinderung im Formular erhoben (freiwillig, besondere Kategorie Art. 9 DSGVO)? Freigabe durch Geschäftsführung bei welchen Vorgängen? | Generische, konfigurierbare Freigaberegeln; kein Feld zur Schwerbehinderung im Standardformular | Personalabteilung / Interessenvertretung / Datenschutz | Phase 5 | offen |
| OE-11 | MFA-Richtlinie: für wen verpflichtend? | Pflicht für Rollen mit `system.*`; optional für alle anderen (so in 0.1.0 umgesetzt, abschaltbar in den Einstellungen) | IT / Datenschutz | Phase 1 | vorgeschlagen |
| OE-12 | Spam-Schutz im Portal | Honeypot + Mindestausfüllzeit + Rate-Limits; optional selbst gehostetes Proof-of-Work (0.2.0: Honeypot, signiertes Formular-Token mit Mindestausfüllzeit von 5 s und 24 h Gültigkeit, Rate-Limits je IP für Uploads und Einsendungen; kein Proof-of-Work) | IT | Phase 2 | vorgeschlagen |
| OE-13 | Quelle der ClamAV-Signaturen (Internet über `freshclam` oder interner Spiegel) | Internet über Proxy; Spiegel konfigurierbar (0.2.0: `freshclam` im ClamAV-Container über ein eigenes Netz `clamav_update`; per `RECRUITING_CLAMAV_NO_FRESHCLAMD=true` abschaltbar, z. B. für einen internen Spiegel) | IT | Phase 2 | offen |
| OE-14 | Hostnamen und Veröffentlichung: eigener Host für das öffentliche Portal? Interne Anwendung nur aus dem Intranet? Darf das Portal per iframe in die Unternehmenswebsite eingebettet werden (welche Domains)? | Ein Hostname; Einbettung nur per Link/QR-Code; iframe nur für konfigurierte Domains (0.2.0: Portal unter `/karriere` auf demselben Host, `/` leitet dorthin; Einbettung per iframe derzeit **nicht** möglich) | IT / Öffentlichkeitsarbeit | Phase 2 | offen |
| OE-15 | Darf eine Absage ohne E-Mail (Post/Telefon) dokumentiert werden (Übergang T26)? Dürfen beendete Verfahren wiedereröffnet werden? | T26 aktivierbar, standardmäßig aus; keine Wiedereröffnung | Personalabteilung | Phase 3 | offen |
| OE-16 | Aggregationsregel bei mehreren zuständigen Fachbereichen | Regel laut `WORKFLOW_STATUSMATRIX.md` §5 | Personalabteilung | Phase 3 | vorgeschlagen |
| OE-17 | Format des Nummernkreises; jährlicher Neubeginn | `BW-{JJJJ}-{NNNNNN}`, Neubeginn je Eingangsjahr (so in 0.2.0 umgesetzt; Stellen: `ST-{JJJJ}-{NNNN}`) | Personalabteilung | Phase 2 | vorgeschlagen |
| OE-18 | Zuständigkeitsschnitt der Personalabteilung (zentral oder je Gesellschaft/Einrichtung); Vier-Augen-Prinzip bei Vergabe fachlicher Rollen; Meldestelle für Rollenvergaben | Scope je Organisationseinheit; Meldung an DSB; Vier-Augen optional | Personalabteilung / Datenschutz | Phase 1 | offen |
| OE-19 | Sitzungszeiten | 30 min Inaktivität, 10 h absolut (so in 0.1.0 umgesetzt, einstellbar) | IT | Phase 1 | vorgeschlagen |
| OE-20 | Selbstständiger Rückzug durch Bewerber über einen Link? | Nein, Rückzug wird durch HR erfasst | Personalabteilung | Phase 3 | vorgeschlagen |
| OE-21 | Backup-Ziel (lokal, NAS, extern), Aufbewahrung, Schlüsselverwaltung (`age`-Schlüssel) | Lokales Zielverzeichnis, 30 Tage, privater Schlüssel offline beim Auftraggeber | IT | Phase 6 | offen |
| OE-22 | E-Mail-Format | Text + einfaches HTML im Corporate Design | Personalabteilung | Phase 4 | vorgeschlagen |
| OE-23 | Erhalten interne Gesprächsteilnehmer ebenfalls eine ICS-Einladung? | Ja, als interne Nachricht ohne Unterlagen | Personalabteilung | Phase 4 | vorgeschlagen |
| OE-24 | Testumgebung für reale AD-, SMTP- und Infrastrukturtests (§30.1): Wer stellt sie bereit, wann ist sie verfügbar? | – | IT | Ende Phase 1 | offen |
| OE-25 | Darf der Löschnachweis die Bewerbungsnummer enthalten? | Ja (ohne weitere personenbezogene Daten) | Datenschutz | Phase 5 | offen |
| OE-26 | Mindestgruppengröße für Statistiken (Kleingruppenschutz) | k = 5 | Datenschutz | Phase 5 | vorgeschlagen |
| OE-27 | Bilddateien (JPG/PNG): Original speichern oder zur Entfernung von Metadaten neu kodieren? | Original speichern (Beweiswert), Anzeige über bereinigte Kopie (0.2.0: Original gespeichert; es gibt noch keine Vorschau, Dateien sind nur als Download nach der Virenprüfung abrufbar) | Datenschutz | Phase 2 | offen |
| OE-28 | Git-Ablauf: Default-Branch, Pull-Request-Pflicht, Review | Entwicklung auf Feature-Branches, Übernahme nach `main` per Pull Request | Auftraggeber | sofort | offen |
| OE-29 | Lizenz: Das Repository enthält eine GPL-3.0-Lizenzdatei. Ist das für eine individuell beauftragte Inhouse-Software gewollt? | unverändert lassen bis zur Entscheidung | Auftraggeber | vor Produktivfreigabe | offen |
| OE-30 | Bereitstellung der Container-Images: Bau auf dem Zielserver (benötigt Zugriff auf Docker Hub, PyPI, npm; ggf. Proxy-CA) oder Bezug aus einer internen Registry des Auftraggebers? Versionierung der Images nach Release (`0.1.0` …) | Bau auf dem Zielserver mit Versions-Tag; optional interne Registry | IT | Phase 6 (für Testumgebung: Ende Phase 1) | offen |
| OE-31 | Initiativbewerbungen: im Portal anbieten? Welche Organisationseinheit ist zuständig? | Standardmäßig ausgeschaltet; zuständige Einheit in den Einstellungen festlegen | Personalabteilung | Phase 2 | offen |
