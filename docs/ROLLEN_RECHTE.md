# Rollen- und Berechtigungskonzept – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Dokumentstatus | Entwurf zur Abstimmung (Planungsphase gemäß Pflichtenheft §33) |
| Bezug | AUTH-01, AUTH-02, ORG-01, SI-01 |
| Stand | 09.12.2026 |

## 1. Leitsatz

> **Das AD regelt, wer sich anmelden darf. VAMIREO.recruiting regelt, wer welche Funktionen und Bewerberdaten nutzen darf.**

| Ebene | Zuständig | Inhalt |
|---|---|---|
| Anmeldeberechtigung | Active Directory | Mitgliedschaft in **genau einer** Sicherheitsgruppe (Vorschlag `VAMIREO-recruiting`, Name/DN konfigurierbar) **und** aktives AD-Konto |
| Kontofreigabe | VAMIREO.recruiting | `users.is_active` (interne Deaktivierung hat Vorrang) |
| Fachliche Rechte | VAMIREO.recruiting | Rollen → Einzelrechte, jeweils mit Geltungsbereich |
| Objektzugriff | VAMIREO.recruiting | Geltungsbereich + Zuständigkeit (Organisationseinheit, Zuweisung, Stellvertretung, Beteiligung) |

Weitere AD-Gruppen werden weder ausgewertet noch benötigt. Die Gruppenmitgliedschaft allein verleiht keinerlei fachliche Rechte (AT-49, AT-50). Lokale Konten durchlaufen nach der Anmeldung exakt dieselbe Rechteprüfung (AT-38).

## 2. Zugangsentscheidung je Anfrage

Jede Anfrage an die interne API durchläuft serverseitig die folgenden Prüfungen. Schlägt eine fehl, wird der Zugriff verweigert.

```mermaid
flowchart TD
  A[Anfrage mit Sitzungs-Cookie] --> B{Sitzung gültig?<br/>nicht abgelaufen, state=active}
  B -- nein --> X1[401 – erneute Anmeldung]
  B -- ja --> C{Benutzer intern aktiv?}
  C -- nein --> X2[401 – Sitzung beendet]
  C -- ja --> D{LDAP-Sitzung?}
  D -- nein --> F
  D -- ja --> E{ldap_verified_at jünger als Prüfintervall?}
  E -- ja --> F
  E -- nein --> E2{Synchrone AD-Prüfung}
  E2 -- Zugang bestätigt --> F
  E2 -- Gruppe/Konto entzogen --> X3[401 – Sitzung widerrufen]
  E2 -- AD nicht erreichbar --> X4[423 – Sitzung gesperrt bis Prüfung möglich]
  F{MFA erforderlich und erfüllt?} -- nein --> X5[401 – MFA erforderlich]
  F -- ja --> G{Recht in einer gültigen Rollenzuweisung?}
  G -- nein --> X6[403 bzw. 404 bei Objektzugriff]
  G -- ja --> H{Geltungsbereich deckt Objekt ab?}
  H -- nein --> X6
  H -- ja --> I{Objektspezifische Zusatzbedingung?<br/>z. B. scan_status=clean, nicht eingeschränkt}
  I -- nein --> X6
  I -- ja --> OK[Aktion ausführen + ggf. Audit]
```

Die Rollenzuweisungen werden **bei jeder Anfrage** aus der Datenbank gelesen, nur innerhalb einer Anfrage zwischengespeichert. Ein Rechteentzug wirkt deshalb bei der nächsten serverseitigen Anfrage (AT-59).

## 3. Geltungsbereiche (Scopes)

Jede Rollenzuweisung (`user_role_assignments`) hat genau einen Geltungsbereich:

| Scope | Bedeutung | Typische Rollen |
|---|---|---|
| `global` | Alle Objekte. Für fachliche Rollen nur ausdrücklich und protokolliert vergebbar. | Administrator (nur System-Rechte), ggf. zentrale Personalabteilung, Geschäftsführung |
| `org_unit` | Objekte, deren maßgebliche Organisationseinheit im Teilbaum der angegebenen Einheit liegt | Personalabteilung einer Gesellschaft/Einrichtung |
| `assigned` | Nur Bewerbungen mit einer **aktiven Zuweisung** an die Person selbst, an eine Organisationseinheit, der die Person als Mitglied angehört, oder an eine Person, die sie aktuell vertritt | Fachbereichsleitung, Fachbereichsmitarbeiter |
| `participation` | Nur Bewerbungen mit einer offenen Beteiligungs-/Freigabeanfrage an diese Rolle bzw. Organisationseinheit | Interessenvertretung, Schwerbehindertenvertretung, Geschäftsführung (Freigaben) |

**Maßgebliche Organisationseinheit einer Bewerbung:** `applications.owning_org_unit_id`. Bei einer Stellenbewerbung ist das standardmäßig der zuständige Fachbereich der Stelle, bei einer Initiativbewerbung die konfigurierte Standardeinheit. Die Personalabteilung kann die Einheit ändern; die Änderung wird protokolliert.

**Für Stellen** gilt `job_postings.responsible_department_id` (mit den übergeordneten Einheiten).

**Wirkung eines Zuweisungsentzugs:** Mit `assignments.revoked_at` erlischt der `assigned`-Zugriff sofort. Das gilt auch für Dokumente und bereits geöffnete Ansichten bei der nächsten Anfrage (AT-40).

## 4. Berechtigungskatalog

Rechte der Art „System“ sind objektunabhängig. Rechte der Art „Objekt“ werden zusätzlich gegen den Geltungsbereich geprüft.

### 4.1 System und Konfiguration

| Recht | Art | Beschreibung |
|---|---|---|
| `system.users.manage` | System | Benutzer anlegen (lokal), freischalten, intern deaktivieren, MFA zurücksetzen |
| `system.roles.manage` | System | Rollen anlegen, Einzelrechte konfigurieren, Rollen zuweisen/entziehen |
| `system.ldap.manage` | System | LDAP-Konfiguration inkl. Verbindungs-, Benutzer- und Gruppentest |
| `system.smtp.manage` | System | SMTP-Konfiguration und Testversand |
| `system.mail_intake.manage` | System | Bewerbungspostfach (IMAP): Verbindung, Verbindungstest, sofortiger Abruf – ohne Einsicht in Nachrichten (seit 0.5.2) |
| `system.org.manage` | System | Organisationsstruktur, Verantwortliche, Stellvertreter |
| `system.settings.manage` | System | Upload-Grenzwerte, Nummernkreise, Sitzungs- und MFA-Richtlinie, Corporate Design, Logo |
| `system.holidays.manage` | System | Feiertage |
| `system.info.read` | System | System- und Versionsinformationen, Dienststatus |
| `system.logs.read` | System | Technische Systemprotokolle (ohne Bewerberdaten) |
| `system.api_docs.read` | System | Interne API-Dokumentation (falls aktiviert) |
| `config.templates.manage` | System | E-Mail-Vorlagen |
| `config.form.manage` | System | Formularfelder und Pflichtfelder des Bewerbungsformulars |
| `config.escalation.manage` | System | Bearbeitungsfristen und Eskalationsregeln |
| `config.retention.manage` | System | Aufbewahrungs- und Löschregeln |
| `config.privacy_notices.manage` | System | Datenschutzhinweise, Einwilligungstexte und Impressum versionieren (Impressum seit 0.3.1) |
| `config.approvals.manage` | System | Beteiligungs- und Freigaberegeln |

### 4.2 Stellen

| Recht | Art | Beschreibung |
|---|---|---|
| `job.read` | Objekt | Stellen intern einsehen (inkl. Entwürfe) |
| `job.manage` | Objekt | Stellen anlegen, bearbeiten, duplizieren, Vorschau |
| `job.publish` | Objekt | Veröffentlichen, zeitgesteuert planen, deaktivieren, wieder freigeben |
| `job.archive` | Objekt | Archivieren |
| `job.contact_signatures` | Objekt | Signaturen der Ansprechpartner pflegen (ab 0.5.6; vorbelegt „Öffentlich angezeigter Kontakt“ einer Stelle) |

### 4.3 Bewerbungen

| Recht | Art | Beschreibung |
|---|---|---|
| `application.list_summary` | Objekt | Übersicht mit eingeschränkten Feldern (Nummer, Stelle, Status, Eingangsdatum) ohne Kontaktdaten/Dokumente |
| `application.read` | Objekt | Bewerberakte lesen (Stammdaten, Zeitleiste) |
| `application.create_manual` | Objekt | Manuelle Erfassung (BW-04) |
| `application.mail_intake` | Objekt | E-Mail-Eingang: Nachrichten des Bewerbungspostfachs sichten, übernehmen, zuordnen, verwerfen (seit 0.5.2). Nicht nach Geltungsbereich getrennt, da eingehende E-Mails noch keiner Einheit zugeordnet sind (OE-52); Übernehmen erfordert zusätzlich `application.create_manual`, Zuordnen `application.documents.upload` für die Ziel-Bewerbung |
| `application.edit` | Objekt | Stammdaten ergänzen/korrigieren, Stelle/Einheit zuordnen, Fristen |
| `application.assign` | Objekt | Zuweisen an Fachbereiche/Personen, Zuweisung ändern oder entziehen |
| `application.transition` | Objekt | Statusübergänge der Personalabteilung (siehe Workflow-Matrix) |
| `application.release` | Objekt | Freigabe von Einladung/Absage/Zusage (versandgekoppelte Übergänge) |
| `application.decide` | Objekt | Fachbereichsentscheidung: Einladung, Ablehnung, Vertagen |
| `application.send_direct` | Objekt | Einladung/Absage **ohne** Freigabe der Personalabteilung direkt versenden (AT-39) |
| `application.followup.manage` | Objekt | Wiedervorlagen anlegen/erledigen (unabhängig von einer Entscheidung) |
| `application.notes.read` / `.write` | Objekt | Interne Bemerkungen |
| `application.ratings.write` | Objekt | Bewertungen abgeben |
| `application.documents.read` | Objekt | Dokumente anzeigen und herunterladen (nur geprüfte Dateien) |
| `application.documents.upload` | Objekt | Dokumente nachreichen |
| `application.documents.quarantine` | Objekt | Metadaten gesperrter Dateien sehen, Quarantäne bestätigen/entfernen (kein Download) |
| `application.communication.read` | Objekt | Kommunikationshistorie lesen |
| `application.communication.send` | Objekt | Manuelle E-Mails an Bewerber (mit Vorschau), fehlgeschlagene erneut senden |
| `application.close` | Objekt | Administrativer Abschluss, Rückzug erfassen |
| `application.restrict` | Objekt | Einschränkung der Verarbeitung setzen/aufheben |
| `application.delete` | Objekt | Vorzeitige Löschung (z. B. auf Antrag), nur ohne Löschsperre |
| `application.legal_hold.manage` | Objekt | Löschsperren setzen, verlängern, aufheben |
| `interview.read` | Objekt | Termine einsehen |
| `interview.manage` | Objekt | Termine anlegen, verschieben, absagen |
| `interview.record` | Objekt | Gesprächsnotizen und Ergebnis erfassen |
| `approval.decide` | Objekt | Beteiligungs-/Freigabeanfrage erteilen oder verweigern |

### 4.4 Pool, Auswertung, Datenschutz, Protokolle

| Recht | Art | Beschreibung |
|---|---|---|
| `pool.read` | Objekt | Pool durchsuchen |
| `pool.manage` | Objekt | Einwilligung anfordern, Aufnahme (nur mit Einwilligung), Zuordnung zu neuer Stelle, Widerruf erfassen |
| `stats.read` | Objekt | Auswertungen im Geltungsbereich |
| `stats.export` | Objekt | CSV-/Excel-Export im Geltungsbereich |
| `dsr.manage` | Objekt | Betroffenenanfragen bearbeiten, Datenauskunft/-export erzeugen |
| `retention.read` | Objekt | Löschfristen, anstehende Löschungen, Löschnachweise (ohne Bewerberinhalte) |
| `audit.read` | System | Audit-Log lesen (Referenzen, keine Inhalte) |
| `audit.export` | System | Audit-Log exportieren |

## 5. Standardrollen und Standardrechte

Legende: ● = enthalten, ○ = nicht enthalten (per Rollenkonfiguration zuschaltbar). Die Spalte „Scope“ nennt den empfohlenen Geltungsbereich bei der Zuweisung.

| Recht | Admin | Personal&shy;abteilung | FB-Leitung | FB-Mitarbeiter | Geschäfts&shy;führung | Interessen&shy;vertretung | DSB |
|---|---|---|---|---|---|---|---|
| **Empfohlener Scope** | global | org_unit | assigned | assigned | global / participation | participation | global |
| `system.*` | ● | ○ | ○ | ○ | ○ | ○ | ○ |
| `config.templates.manage`, `config.form.manage` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `config.escalation.manage` | ● | ● | ○ | ○ | ○ | ○ | ○ |
| `config.retention.manage`, `config.privacy_notices.manage` | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| `config.approvals.manage` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `job.read` | ○ | ● | ● | ● | ● | ○ | ○ |
| `job.manage`, `job.publish`, `job.archive`, `job.contact_signatures` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `application.list_summary` | ○ | ● | ● | ● | ● | ● | ● |
| `application.read` | ○ | ● | ● | ● | ○ | ● | ○ |
| `application.create_manual`, `.mail_intake`, `.edit`, `.assign`, `.transition`, `.release` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `application.decide` | ○ | ● | ● | ○ | ○ | ○ | ○ |
| `application.send_direct` | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `application.followup.manage` | ○ | ● | ● | ○ | ○ | ○ | ○ |
| `application.notes.read`, `.write` | ○ | ● | ● | ● | ○ | ○ | ○ |
| `application.ratings.write` | ○ | ● | ● | ● | ○ | ○ | ○ |
| `application.documents.read` | ○ | ● | ● | ● | ○ | ● | ○ |
| `application.documents.upload` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `application.documents.quarantine` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `application.communication.read` | ○ | ● | ● | ○ | ○ | ○ | ○ |
| `application.communication.send` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `application.close`, `.restrict` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `application.delete`, `.legal_hold.manage` | ○ | ● | ○ | ○ | ○ | ○ | ● |
| `interview.read` | ○ | ● | ● | ● | ○ | ○ | ○ |
| `interview.manage` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `interview.record` | ○ | ● | ● | ● | ○ | ○ | ○ |
| `approval.decide` | ○ | ○ | ○ | ○ | ● | ● | ○ |
| `pool.read`, `pool.manage` | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| `stats.read` | ○ | ● | ○ | ○ | ● | ○ | ○ |
| `stats.export` | ○ | ● | ○ | ○ | ● | ○ | ○ |
| `dsr.manage` | ○ | ● | ○ | ○ | ○ | ○ | ● |
| `retention.read` | ○ | ● | ○ | ○ | ○ | ○ | ● |
| `audit.read` | ● | ○ | ○ | ○ | ○ | ○ | ● |
| `audit.export` | ○ | ○ | ○ | ○ | ○ | ○ | ● |

Erläuterungen:

- **Administrator:** ausschließlich technische Rechte. Kein `application.*`, kein `job.*`, kein `dsr.manage`. Das Audit-Log zeigt nur Referenzen (UUID, Aktion, Akteur), keine Namen von Bewerbenden (AT-42).
- **Fachbereichsmitarbeiter:** standardmäßig lesend, mit Notizen und Bewertungen. `application.decide` kann je Rolle zugeschaltet werden („entsprechend erteilter Rechte“).
- **Direktversand (`application.send_direct`):** standardmäßig niemandem zugewiesen. Er wird über eine eigene Rolle (z. B. „Fachbereich mit Direktversand“) bewusst vergeben (OE-07).
- **Geschäftsführung:** Übersicht und Auswertung sowie Freigaben über Beteiligungsanfragen. Volle Akteneinsicht nur bei offener Freigabeanfrage (Scope `participation`) oder durch ausdrückliche Zusatzrolle.
- **Interessenvertretung:** Zugriff nur bei offener Beteiligungsanfrage und nur im konfigurierten Umfang.
- **Datenschutzbeauftragter:** Fristen, Löschsperren, Löschnachweise, Audit-Log und Betroffenenanfragen. Bewerberinhalte sieht diese Rolle nur im Rahmen einer konkreten Betroffenenanfrage (`dsr.manage` erzeugt den Export; der Zugriff wird protokolliert).

## 6. Mehrere Rollen, Stellvertretung, Organisationszuordnung

- **Kombination (AT-57):** Die effektiven Rechte sind die Vereinigung aller gültigen Rollenzuweisungen, **jeweils mit ihrem eigenen Geltungsbereich**. Beispiel: Personalabteilung mit Scope `org_unit = Einrichtung A` und Fachbereichsleitung mit Scope `assigned` → volle Personalabteilungsrechte nur in Einrichtung A; in Einrichtung B nur Lesen/Entscheiden bei ausdrücklich zugewiesenen Bewerbungen. Ein Recht aus einer Zuweisung wird nie auf den Geltungsbereich einer anderen übertragen.
- **Stellvertretung:** Während `valid_from ≤ heute ≤ valid_to` sieht die vertretende Person die Zuweisungen der vertretenen Person (Scope `assigned`) mit den Rechten ihrer **eigenen** Rollen. Rollen mit Scope `global` oder `org_unit` werden nicht vererbt. Jeder Zugriff wird mit dem Hinweis „in Vertretung für …“ protokolliert.
- **Organisationseinheiten:** Mitgliedschaften (`org_unit_members`) bestimmen, wer bei einer Zuweisung an einen Fachbereich Zugriff erhält und wer Benachrichtigungen bekommt. Sie verleihen selbst keine Rechte – es braucht immer zusätzlich eine Rolle mit Scope `assigned`.

## 7. Schutzregeln für die Rechteverwaltung

1. **Keine Selbstvergabe:** Niemand kann sich selbst Rollen zuweisen oder die Rechte einer Rolle ändern, die er selbst innehat.
2. **Vergabe fachlicher Rollen** durch Personen mit `system.roles.manage`: Bei Rollen mit `application.read` oder `application.documents.read` wird ein Begründungsfeld verlangt. Der Vorgang wird protokolliert und optional an eine konfigurierte Kontrollstelle gemeldet (z. B. DSB oder Leitung Personal). Ein Vier-Augen-Prinzip für diese Vergaben ist als Option vorgesehen (OE-18).
3. **Letzter Administrator:** Das letzte aktive lokale Administratorkonto kann weder deaktiviert noch seiner Administratorrolle beraubt werden (§5.5: mindestens ein lokales Administratorkonto).
4. **Protokollierung:** Rollenvergabe, -änderung, -entzug, Änderungen an Rollendefinitionen, Freischaltungen und Deaktivierungen landen im Audit-Log mit Akteur, Zeitpunkt, Ziel und Änderung (AUTH-02).
5. **Infrastrukturadministratoren** (Zugriff auf Server, Datenbank, Volumes) liegen außerhalb dieses Konzepts. Sie sind organisatorisch zu regeln; dokumentiert wird das in `SICHERHEIT.md` (§5.4).

## 8. Kontotypen

| Merkmal | LDAP-Konto | Lokales Konto |
|---|---|---|
| Anlage | automatisch bei erster erfolgreicher Anmeldung | ausdrücklich durch `system.users.manage` oder CLI (Bootstrap-Admin) |
| Passwort | nur im AD, nie gespeichert | Argon2id-Hash |
| Anmeldevoraussetzung | AD-Konto aktiv + Zugangsgruppe + intern aktiv | intern aktiv, nicht gesperrt |
| Wirkung bei AD-Ausfall | keine neue Anmeldung; bestehende Sitzungen werden nach dem Prüfintervall gesperrt | uneingeschränkt nutzbar (AT-53) |
| Profilfelder | aus AD synchronisiert (nicht manuell änderbar) | manuell gepflegt |
| Rollen | ausschließlich intern | ausschließlich intern |
| MFA | TOTP je Richtlinie | TOTP je Richtlinie (für Administratoren empfohlen verpflichtend) |
| Wechsel des Kontotyps | nicht möglich | nicht möglich |

## 9. Abdeckung durch Abnahmetests

| Test | Geprüfte Regel |
|---|---|
| AT-10, AT-44 | Objektzugriff ohne Scope → 404, keine Daten |
| AT-18, AT-38 | Anmeldung LDAP/lokal; nur interne Rechte wirksam |
| AT-19, AT-48, AT-52 | Gesperrtes/deaktiviertes Konto oder fehlende Gruppe → kein Zugang |
| AT-40 | Zuweisungsentzug → sofortiger Zugriffsentzug inkl. Dokumente |
| AT-42, AT-60 | Ohne fachliche Rolle kein Zugriff auf Bewerberdaten, auch per API |
| AT-49, AT-50 | Neue LDAP-Benutzer ohne Rechte; Rolle wirkt ohne weitere AD-Gruppe |
| AT-51 | Gruppenentzug → Zugriff spätestens nach Prüfintervall entzogen |
| AT-57 | Rollenkombination mit getrennten Geltungsbereichen |
| AT-58 | LDAP-Sync überschreibt keine internen Zuordnungen |
| AT-59 | Rollenentzug wirkt bei nächster Anfrage |
| AT-61 | Interne Deaktivierung schlägt AD-Mitgliedschaft |
| AT-12, AT-39 | Entscheidung ohne/mit `application.send_direct` |
