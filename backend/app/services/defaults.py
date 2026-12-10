"""Standarddaten, die nach jeder Migration vorhanden sein müssen (nur anlegen, nie überschreiben).

- Datenschutzhinweise als deutlich gekennzeichneter Entwurf (OE-09)
- E-Mail-Vorlagen für Bewerbungseingang und Bewerbungsworkflow (editierbar)
- Leere, deaktivierte SMTP-Konfiguration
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
)


def ensure_defaults(conn: Connection) -> None:
    for scope, title in (
        ("portal", "Datenschutzhinweise für Bewerberinnen und Bewerber"),
        ("manual", "Datenschutzhinweise bei manuell erfassten Bewerbungen"),
    ):
        conn.execute(
            text(
                "INSERT INTO privacy_notices "
                "(id, scope, version, title, text, text_format, is_draft_text, published_at) "
                "SELECT :i, CAST(:s AS varchar), 1, :t, :x, 'text', true, now() "
                "WHERE NOT EXISTS (SELECT 1 FROM privacy_notices WHERE scope = CAST(:s AS varchar))"
            ),
            {"i": uuid7(), "s": scope, "t": title, "x": PRIVACY_DRAFT},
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
