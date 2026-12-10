"""IMAP-Testserver für pytest: lädt deploy/test-imap/imap_server.py und startet ihn mit Test-CA.

Simulation – ersetzt keinen Test gegen das reale Postfach (Kopano) des Auftraggebers.
"""

import importlib.util
import ssl
import sys
import threading
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from pathlib import Path

from app.core.time import utcnow
from tests.smtp_server import free_port, make_ca_and_cert

_PATH = Path(__file__).resolve().parents[2] / "deploy" / "test-imap" / "imap_server.py"
_spec = importlib.util.spec_from_file_location("vamireo_test_imap_server", _PATH)
assert _spec and _spec.loader
imap = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = imap
_spec.loader.exec_module(imap)

USER, PASSWORD = imap.USER, imap.PASSWORD


class _QuietServer(imap.ImapServer):
    def handle_error(self, request, client_address) -> None:  # noqa: ANN001
        pass  # abgebrochene TLS-Handshakes (Negativtests) nicht auf stderr ausgeben


class ImapTestServer:
    def __init__(self, tmp: Path, *, implicit_tls: bool = True, hostname: str = "localhost") -> None:
        tmp.mkdir(parents=True, exist_ok=True)
        self.ca_pem, cert, key = make_ca_and_cert(tmp, hostname)
        self.store = imap.Store()
        self.port = free_port()
        self.implicit_tls = implicit_tls
        ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ctx.load_cert_chain(cert, key)
        self.server = _QuietServer(("127.0.0.1", self.port), ctx, implicit_tls=implicit_tls, store=self.store)

    def __enter__(self) -> "ImapTestServer":
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()

    def folder(self, name: str) -> list:
        return self.store.folders.get(name, [])


def make_mail(
    *,
    subject: str = "Bewerbung als Heilerziehungspfleger (m/w/d)",
    sender: str = "Frieda Fiktiva <frieda.fiktiva@example.org>",
    body: str = "Sehr geehrte Damen und Herren,\nanbei meine Unterlagen.\nFrieda Fiktiva (fiktiv)",
    html: str | None = None,
    attachments: list[tuple[str, str, bytes]] | None = None,
    message_id: str | None = "auto",
    date: bool = True,
) -> bytes:
    """Fiktive Bewerbungsmail. attachments: [(Dateiname, MIME-Typ, Inhalt)]."""
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = "bewerbung@example.org"
    msg["Subject"] = subject
    if date:
        msg["Date"] = format_datetime(utcnow())
    if message_id:
        msg["Message-ID"] = make_msgid(domain="example.org") if message_id == "auto" else message_id
    if body:
        msg.set_content(body)
    if html:
        if body:
            msg.add_alternative(html, subtype="html")
        else:
            msg.set_content(html, subtype="html")
    for name, mime, data in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return msg.as_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
