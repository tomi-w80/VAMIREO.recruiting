"""Standarddaten, die nach jeder Migration vorhanden sein müssen (nur anlegen, nie überschreiben).

- Datenschutzhinweise als deutlich gekennzeichneter Entwurf (OE-09)
- E-Mail-Vorlagen für Bewerbungseingang und Bewerbungsworkflow (editierbar)
- Leere, deaktivierte SMTP-Konfiguration
- Entwurf der Pool-Einwilligung und Standard-Aufbewahrungsfristen (seit 0.5.0, OE-08)
"""

from sqlalchemy import Connection, text

from app.core.ids import uuid7

PRIVACY_DRAFT = """ENTWURF – NICHT FREIGEGEBEN

Dieser Text ist ein technischer Entwurf. Er ersetzt nicht die vom Auftraggeber und der/dem
Datenschutzbeauftragten freizugebenden Datenschutzhinweise (offene Entscheidung OE-09).

1. Verantwortliche Stelle
[Vom Auftraggeber zu ergänzen: Name, Anschrift, Kontakt]

2. Datenschutzbeauftragte/r
[Vom Auftraggeber zu ergänzen]

3. Zweck und Rechtsgrundlage
Wir verarbeiten Ihre Angaben und Unterlagen ausschließlich zur Durchführung des
Bewerbungsverfahrens (Art. 6 Abs. 1 lit. b DSGVO, § 26 BDSG bzw. die jeweils maßgebliche Regelung).

4. Empfänger
Zugriff erhalten nur die am Auswahlverfahren beteiligten Personen der Personalabteilung und der
zuständigen Fachbereiche. Eine automatisierte Bewertung oder Entscheidung findet nicht statt.

5. Speicherdauer
[Vom Auftraggeber zu ergänzen, siehe Löschfristen]

6. Ihre Rechte
Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung, Widerspruch und Beschwerde bei
einer Aufsichtsbehörde.
"""

POOL_CONSENT_DRAFT = """ENTWURF – NICHT FREIGEGEBEN

Dieser Text ist ein technischer Entwurf. Er ersetzt nicht die vom Auftraggeber und der/dem
Datenschutzbeauftragten freizugebende Einwilligungserklärung (offene Entscheidung OE-09).

Einwilligung in die Aufnahme in den Bewerberpool

Ich bin damit einverstanden, dass meine Bewerbungsdaten und -unterlagen über das abgeschlossene
Bewerbungsverfahren hinaus gespeichert werden, damit ich bei künftigen passenden Stellen
berücksichtigt und angesprochen werden kann.

Die Einwilligung ist freiwillig. Eine Ablehnung hat keine Nachteile. Die Einwilligung gilt für die
angegebene Dauer und kann jederzeit ohne Angabe von Gründen mit Wirkung für die Zukunft widerrufen
werden – über den Link in der E-Mail oder formlos gegenüber der Personalabteilung. Nach Widerruf
oder Ablauf werden die Daten gelöscht, soweit keine andere Rechtsgrundlage besteht.

[Vom Auftraggeber zu ergänzen: Verantwortliche Stelle, Rechtsgrundlage, Empfänger]
"""

RETENTION_DEFAULTS = (
    ("abgelehnt", 6, "Sechs Monate nach der Absage (vom Auftraggeber am 10.12.2026 bestätigt)"),
    ("zurueckgezogen", 6, "Sechs Monate nach dem Rückzug"),
    ("abgeschlossen", 6, "Sechs Monate nach dem administrativen Abschluss"),
    ("eingestellt", 3, "Drei Monate nach dem Eintritt (Übergabe in die Personalakte außerhalb des Systems)"),
    ("pool", 12, "Gültigkeit einer Einwilligung in den Bewerberpool"),
)

#: Platzhaltertext der BFD-Vorlage: Solange er im Text steht, wird die Nachricht nicht versendet.
BFD_MARKER = "‹Kontaktdaten der externen Stelle hier eintragen (sys → E-Mail-Vorlagen)›"

TEMPLATES = (
    (
        "eingangsbestaetigung",
        "Eingangsbestätigung (Stellenbewerbung)",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}} ist eingegangen",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihre Bewerbung und Ihr Interesse an einer Mitarbeit in unserem Unternehmen. "
        "Ihre Bewerbung für die Stelle „{{stellenbezeichnung}}“ ist erfolgreich bei uns eingegangen "
        "und wird nun geprüft.\n\n"
        "Ihre Bewerbungsnummer lautet: {{bewerbungsnummer}}.\n\n"
        "Sobald eine Entscheidung getroffen wurde, werden wir uns mit Ihnen in Verbindung setzen.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname", "stellenbezeichnung", "bewerbungsnummer"],
    ),
    (
        "eingangsbestaetigung_initiativ",
        "Eingangsbestätigung (Initiativbewerbung)",
        "extern",
        "Ihre Initiativbewerbung {{bewerbungsnummer}} ist eingegangen",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihre Initiativbewerbung und Ihr Interesse an einer Mitarbeit in unserem "
        "Unternehmen. Ihre Bewerbung ist erfolgreich bei uns eingegangen und wird nun geprüft.\n\n"
        "Ihre Bewerbungsnummer lautet: {{bewerbungsnummer}}.\n\n"
        "Sobald eine Entscheidung getroffen wurde, werden wir uns mit Ihnen in Verbindung setzen.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname", "bewerbungsnummer"],
    ),
    (
        "eingang_benachrichtigung",
        "Interne Benachrichtigung über neuen Eingang",
        "intern",
        "Neue Bewerbung {{bewerbungsnummer}}",
        "Guten Tag,\n\n"
        "in VAMIREO.recruiting ist eine neue Bewerbung eingegangen.\n\n"
        "Bewerbungsnummer: {{bewerbungsnummer}}\n"
        "Stelle: {{stellenbezeichnung}}\n"
        "Eingang: {{eingangsdatum}}\n\n"
        "Die Bewerbung finden Sie nach der Anmeldung unter:\n{{link}}\n\n"
        "Diese Nachricht wurde automatisch erzeugt und enthält bewusst keine Bewerberdaten.\n",
        ["bewerbungsnummer", "link"],
    ),
    (
        "unterlagenanforderung",
        "Anforderung fehlender Unterlagen",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}}: Bitte reichen Sie Unterlagen nach",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihre Bewerbung „{{stellenbezeichnung}}“. Für die weitere Bearbeitung "
        "benötigen wir noch folgende Unterlagen:\n\n{{angeforderte_unterlagen}}\n\n"
        "Bitte senden Sie uns diese bis zum {{rueckmeldefrist}} zu. Geben Sie dabei bitte Ihre "
        "Bewerbungsnummer {{bewerbungsnummer}} an.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname", "bewerbungsnummer", "angeforderte_unterlagen", "rueckmeldefrist"],
    ),
    (
        "einladung",
        "Einladung zum Vorstellungsgespräch",
        "extern",
        "Einladung zum Vorstellungsgespräch – {{stellenbezeichnung}}",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihre Bewerbung. Wir freuen uns, Sie zu einem persönlichen Gespräch "
        "einzuladen.\n\n"
        "Termin: {{termin}}\n"
        "Dauer: {{dauer}}\n"
        "Ort: {{ort}}\n"
        "Ihre Ansprechperson: {{ansprechpartner}}\n\n"
        "Bitte bestätigen Sie den Termin kurz per Antwort auf diese E-Mail. Sollte der Termin "
        "nicht passen, melden Sie sich bitte bei uns.\n\n"
        "Ihre Bewerbungsnummer: {{bewerbungsnummer}}\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname", "termin", "ort"],
    ),
    (
        "absage",
        "Absage",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}}",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihr Interesse an einer Mitarbeit in unserem Unternehmen und die Zeit, "
        "die Sie in Ihre Bewerbung „{{stellenbezeichnung}}“ investiert haben.\n\n"
        "Nach sorgfältiger Prüfung müssen wir Ihnen leider mitteilen, dass wir Ihre Bewerbung "
        "nicht berücksichtigen können. Diese Entscheidung ist keine Bewertung Ihrer Person.\n\n"
        "Wir wünschen Ihnen für Ihren weiteren Weg alles Gute.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname"],
    ),
    (
        "zwischenbescheid",
        "Zwischenbescheid",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}}: Zwischenstand",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihre Geduld. Ihre Bewerbung „{{stellenbezeichnung}}“ ist weiterhin in "
        "Bearbeitung. Wir melden uns, sobald eine Entscheidung getroffen wurde.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname"],
    ),
    (
        "interne_weiterleitung",
        "Interne Weiterleitung an den Fachbereich",
        "intern",
        "Bewerbung {{bewerbungsnummer}} zur Sichtung",
        "Guten Tag,\n\n"
        "Ihnen wurde in VAMIREO.recruiting eine Bewerbung zur Sichtung weitergeleitet.\n\n"
        "Bewerbungsnummer: {{bewerbungsnummer}}\n"
        "Stelle: {{stellenbezeichnung}}\n"
        "Bearbeitungsfrist: {{frist}}\n\n"
        "Die Bewerbung finden Sie nach der Anmeldung unter:\n{{link}}\n\n"
        "Diese Nachricht enthält bewusst keine Bewerberdaten und keine Unterlagen.\n",
        ["bewerbungsnummer", "link"],
    ),
    (
        "erinnerung",
        "Erinnerung an eine Aufgabe",
        "intern",
        "Erinnerung: {{aufgabe}} ({{bewerbungsnummer}})",
        "Guten Tag,\n\n"
        "in VAMIREO.recruiting ist eine Aufgabe offen:\n\n"
        "Aufgabe: {{aufgabe}}\n"
        "Bewerbungsnummer: {{bewerbungsnummer}}\n"
        "Frist: {{frist}}\n\n"
        "{{link}}\n\n"
        "Diese Nachricht wurde automatisch erzeugt und enthält bewusst keine Bewerberdaten.\n",
        ["aufgabe"],
    ),
    (
        "eskalation",
        "Eskalation einer überfälligen Aufgabe",
        "intern",
        "Eskalation Stufe {{stufe}}: {{aufgabe}} ({{bewerbungsnummer}})",
        "Guten Tag,\n\n"
        "eine Aufgabe in VAMIREO.recruiting ist überfällig und wurde an Sie eskaliert.\n\n"
        "Aufgabe: {{aufgabe}}\n"
        "Bewerbungsnummer: {{bewerbungsnummer}}\n"
        "Eskalationsstufe: {{stufe}}\n"
        "Frist: {{frist}}\n\n"
        "{{link}}\n\n"
        "Diese Nachricht wurde automatisch erzeugt und enthält bewusst keine Bewerberdaten.\n",
        ["aufgabe", "stufe"],
    ),
    # ---------------------------------------------------------------- Phase 4 (0.4.0)
    (
        "terminverschiebung",
        "Terminverschiebung",
        "extern",
        "Neuer Termin für Ihr Vorstellungsgespräch – {{stellenbezeichnung}}",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "leider müssen wir den Termin für Ihr Vorstellungsgespräch verschieben. Der neue Termin:\n\n"
        "Termin: {{termin}}\n"
        "Dauer: {{dauer}}\n"
        "Ort: {{ort}}\n"
        "Ihre Ansprechperson: {{ansprechpartner}}\n\n"
        "Die Kalenderdatei im Anhang ersetzt den bisherigen Termin. Bitte bestätigen Sie den neuen "
        "Termin kurz per Antwort auf diese E-Mail.\n\n"
        "Ihre Bewerbungsnummer: {{bewerbungsnummer}}\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname", "termin", "ort"],
    ),
    (
        "terminabsage",
        "Terminabsage",
        "extern",
        "Absage Ihres Gesprächstermins – {{stellenbezeichnung}}",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "leider müssen wir den vereinbarten Termin für Ihr Vorstellungsgespräch am {{termin}} absagen. "
        "Wir melden uns bei Ihnen, sobald wir mehr sagen können.\n\n"
        "Ihre Bewerbungsnummer: {{bewerbungsnummer}}\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname", "termin"],
    ),
    (
        "zusage",
        "Zusage",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}}: Zusage",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "wir freuen uns, Ihnen mitteilen zu können, dass wir Sie gern für die Stelle "
        "„{{stellenbezeichnung}}“ einstellen möchten.\n\n"
        "Vorgesehener Eintritt: {{eintrittsdatum}}\n\n"
        "Wir melden uns in Kürze mit den weiteren Schritten und den Vertragsunterlagen.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname"],
    ),
    (
        "interne_zuweisung",
        "Interne Benachrichtigung: Zuständigkeit übernommen",
        "intern",
        "Bewerbung {{bewerbungsnummer}}: Sie sind jetzt zuständig",
        "Guten Tag,\n\n"
        "Ihnen wurde in VAMIREO.recruiting die Zuständigkeit für eine Bewerbung übertragen.\n\n"
        "Bewerbungsnummer: {{bewerbungsnummer}}\n"
        "Stelle: {{stellenbezeichnung}}\n\n"
        "Die Bewerbung finden Sie nach der Anmeldung unter:\n{{link}}\n\n"
        "Diese Nachricht enthält bewusst keine Bewerberdaten und keine Unterlagen.\n",
        ["bewerbungsnummer", "link"],
    ),
    (
        "interner_termin",
        "Interne Benachrichtigung: Vorstellungsgespräch",
        "intern",
        "Vorstellungsgespräch {{bewerbungsnummer}}: {{termin}}",
        "Guten Tag,\n\n"
        "Sie nehmen an einem Vorstellungsgespräch teil. Die Kalenderdatei im Anhang können Sie in "
        "Ihren Kalender übernehmen; bei Verschiebung oder Absage erhalten Sie eine neue Nachricht.\n\n"
        "Bewerbungsnummer: {{bewerbungsnummer}}\n"
        "Stelle: {{stellenbezeichnung}}\n"
        "Termin: {{termin}}\n"
        "Ort: {{ort}}\n\n"
        "{{link}}\n\n"
        "Diese Nachricht enthält bewusst keine Bewerberdaten und keine Unterlagen.\n",
        ["bewerbungsnummer", "termin"],
    ),
    (
        "pool_einwilligung",
        "Bitte um Einwilligung in den Bewerberpool",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}}: Aufnahme in unseren Bewerberpool",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihr Interesse an einer Mitarbeit in unserem Unternehmen. Gern würden wir Sie bei "
        "künftigen passenden Stellen berücksichtigen. Dafür benötigen wir Ihre freiwillige Einwilligung, Ihre "
        "Bewerbung in unserem Bewerberpool zu speichern.\n\n"
        "Über den folgenden persönlichen Link können Sie die Einwilligungserklärung lesen und zustimmen oder "
        "ablehnen:\n{{einwilligungslink}}\n\n"
        "Der Link ist bis {{gueltig_bis}} gültig. Wenn Sie nichts unternehmen, wird Ihre Bewerbung nach Ablauf "
        "der Aufbewahrungsfrist gelöscht. Eine erteilte Einwilligung können Sie über denselben Link jederzeit "
        "widerrufen.\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["einwilligungslink", "gueltig_bis"],
    ),
    (
        "beteiligung_anfrage",
        "Beteiligungs- bzw. Freigabeanfrage (intern)",
        "intern",
        "Freigabe erbeten: {{freigabe}} zu {{bewerbungsnummer}}",
        "Guten Tag,\n\n"
        "zur Bewerbung {{bewerbungsnummer}} ({{stellenbezeichnung}}) wird Ihre Beteiligung bzw. Freigabe "
        "erbeten: {{freigabe}}.\n\n"
        "{{link}}\n\n"
        "Diese Nachricht enthält bewusst keine Bewerberdaten und keine Unterlagen.\n",
        ["bewerbungsnummer", "link"],
    ),
    (
        "bfd_externe_stelle",
        "Bundesfreiwilligendienst: Hinweis auf die externe Stelle",
        "extern",
        "Ihre Bewerbung {{bewerbungsnummer}}: Bundesfreiwilligendienst",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "vielen Dank für Ihr Interesse an einem Bundesfreiwilligendienst bei uns.\n\n"
        "Für Bewerberinnen und Bewerber aus dem Ausland können wir einen Platz im "
        "Bundesfreiwilligendienst nicht selbst vergeben. Bitte wenden Sie sich dafür direkt an unsere "
        "Partnerorganisation. Eine Weiterleitung Ihrer Bewerbung durch uns ist nicht möglich.\n\n"
        f"{BFD_MARKER}\n\n"
        "Mit freundlichen Grüßen\n\n"
        "Ihre Personalabteilung – {{unternehmen}}\n",
        ["vorname", "nachname"],
    ),
)


def ensure_defaults(conn: Connection) -> None:
    for scope, title in (
        ("portal", "Datenschutzhinweise für Bewerberinnen und Bewerber"),
        ("manual", "Datenschutzhinweise bei manuell erfassten Bewerbungen"),
        ("pool_consent", "Einwilligung in die Aufnahme in den Bewerberpool"),
    ):
        conn.execute(
            text(
                "INSERT INTO privacy_notices "
                "(id, scope, version, title, text, text_format, is_draft_text, published_at) "
                "SELECT :i, CAST(:s AS varchar), 1, :t, :x, 'text', true, now() "
                "WHERE NOT EXISTS (SELECT 1 FROM privacy_notices WHERE scope = CAST(:s AS varchar))"
            ),
            {
                "i": uuid7(),
                "s": scope,
                "t": title,
                "x": POOL_CONSENT_DRAFT if scope == "pool_consent" else PRIVACY_DRAFT,
            },
        )
    if conn.dialect.has_table(conn, "retention_rules"):
        for closure_type, months, description in RETENTION_DEFAULTS:
            conn.execute(
                text(
                    "INSERT INTO retention_rules (closure_type, months, description, version) "
                    "VALUES (:c, :m, :d, 1) ON CONFLICT (closure_type) DO NOTHING"
                ),
                {"c": closure_type, "m": months, "d": description},
            )
    for key, name, audience, subject, body, required in TEMPLATES:
        conn.execute(
            text(
                "INSERT INTO email_templates (id, key, name, audience, subject, body_text, required_placeholders, "
                "version) VALUES (:i, :k, :n, :a, :s, :b, :r, 1) ON CONFLICT (key) DO NOTHING"
            ),
            {"i": uuid7(), "k": key, "n": name, "a": audience, "s": subject, "b": body, "r": required},
        )
    conn.execute(
        text(
            "INSERT INTO smtp_config (id, enabled, host, port, security, from_address, from_name, "
            "ca_certificates_pem, timeout_seconds, max_attempts, version) "
            "VALUES (1, false, '', 587, 'starttls', '', '', '', 20, 6, 1) ON CONFLICT (id) DO NOTHING"
        )
    )
