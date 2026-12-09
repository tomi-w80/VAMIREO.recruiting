# Administration – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.1.0 (Phase 1) |
| Stand | 09.12.2026 |
| Umfang | Benutzer, Rollen, Organisationsstruktur, LDAP/AD, Systemeinstellungen, Audit-Protokoll, Systeminformation. Weitere Bereiche (SMTP, Vorlagen, Formulare, Löschregeln) folgen mit den jeweiligen Phasen. |

Alle Verwaltungsbereiche liegen in der Oberfläche unter **Administration**. Sichtbar ist nur, wofür die angemeldete Person ein Systemrecht besitzt. Jede Änderung wird serverseitig geprüft und im Audit-Protokoll festgehalten.

## 1. Grundsätze

- **Administratoren haben keine fachlichen Rechte.** Die Rolle „Administrator“ erlaubt die technische Verwaltung, aber keinen Zugriff auf Bewerbungen. Wer Bewerbungen bearbeiten soll, braucht zusätzlich eine fachliche Rolle.
- **Neue Benutzer haben keine Rechte.** Das gilt für lokal angelegte Konten und für Konten, die bei der ersten LDAP-Anmeldung entstehen.
- **Keine Selbstvergabe.** Niemand kann sich selbst Rollen zuweisen oder eine Rolle ändern, die er selbst innehat.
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
| Beteiligung | Wird mit den Beteiligungsprozessen in Phase 5 freigeschaltet und ist bis dahin nicht auswählbar |

Für Rollen mit Zugriff auf Bewerberdaten ist eine **Begründung** Pflicht. Optional kann ein Ablaufdatum gesetzt werden. Vergabe und Entzug wirken bei der nächsten Anfrage der betroffenen Person; ein erneutes Anmelden ist nicht nötig.

Die Zwei-Faktor-Anmeldung ist für alle Personen mit Systemrechten verpflichtend (abschaltbar in den Einstellungen, nicht empfohlen; OE-11).

## 4. Organisationsstruktur

**Administration → Organisation**

- Baum aus Gesellschaften, Standorten, Einrichtungen, Fachbereichen und Abteilungen. Zirkelbezüge werden abgewiesen.
- Mitglieder mit Funktion: verantwortlich, Stellvertretung, zuständig, Mitarbeiter.
- Eskalationsziel je Einheit (wird ab Phase 3 für Fristüberschreitungen genutzt).
- Einheiten ohne verantwortliche oder zuständige Person werden in der Übersicht markiert.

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

## 6. Einstellungen

**Administration → Einstellungen**

| Einstellung | Standard | Bereich |
|---|---|---|
| Inaktivitäts-Zeitlimit der Sitzung | 30 min | 5–480 min |
| Maximale Sitzungsdauer | 10 h | 1–24 h |
| Zwei-Faktor-Pflicht für Systemrechte | an | – |
| Fehlversuche bis zur Sperre (lokal) | 5 | 3–20 |
| Sperrdauer | 15 min | 1–1440 min |
| Fehlgeschlagene Anmeldungen je IP-Adresse in 15 Minuten | 20 | 5–1000 |
| Primärfarbe | `#0069b4` | `#RRGGBB` |
| Eigenes Logo | Original-Logo | PNG, JPEG oder WebP; der Dateiinhalt wird geprüft. Entfernen stellt das Original-Logo wieder her. |

Wird kein eigenes Logo hochgeladen, verwendet die Anwendung unverändert das bereitgestellte Original-Logo.

## 7. Audit-Protokoll

**Administration → Protokoll** (Recht `audit.read`)

- Erfasst u. a. Anmeldungen und Fehlversuche, Rollenvergaben und -entzüge, Benutzer-, Organisations-, LDAP- und Einstellungsänderungen sowie jeden Abruf einer Bewerbung.
- Einträge enthalten Akteur, Zeitpunkt, Aktion und Objektverweis, aber keine Passwörter und keine Bewerberinhalte.
- Einträge sind durch eine Hash-Kette verknüpft. Die Datenbankrolle der Anwendung darf Einträge nur anlegen, nicht ändern oder löschen. Die Schaltfläche „Integrität prüfen“ prüft die Kette. Auf der Kommandozeile geht das mit `recruiting-cli verify-audit`.

## 8. Systeminformation

**Administration → System** zeigt Version, Umgebung, Datenbankversion, Migrationsstand und die Erreichbarkeit von Redis, aber keine Zugangsdaten.
