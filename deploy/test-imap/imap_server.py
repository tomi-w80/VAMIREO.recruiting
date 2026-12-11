"""Minimaler IMAP-Testserver (nur Test/Entwicklung, Simulation – kein Ersatz für Kopano oder Dovecot).

Unterstützt genau den Befehlsumfang, den VAMIREO.recruiting beim Abruf nutzt: CAPABILITY, STARTTLS,
LOGIN, SELECT, CREATE, UID SEARCH/FETCH/MOVE/COPY/STORE/EXPUNGE, EXPUNGE, APPEND, NOOP, LOGOUT.
Nur Standardbibliothek, damit dieselbe Datei in pytest und als Container für die Browser-Tests läuft.
Alle Nachrichten sind fiktiv.
"""

import argparse
import re
import socketserver
import ssl
import threading
from dataclasses import dataclass, field
from pathlib import Path

USER, PASSWORD = "bewerbung", "Imap-Testpasswort-3"  # fiktive Zugangsdaten


@dataclass
class Message:
    uid: int
    data: bytes
    flags: set[str] = field(default_factory=set)


@dataclass
class Store:
    folders: dict[str, list[Message]] = field(default_factory=lambda: {"INBOX": []})
    next_uid: int = 1
    lock: threading.Lock = field(default_factory=threading.Lock)
    move_supported: bool = True
    uidplus: bool = True
    logins: int = 0

    def add(self, data: bytes, folder: str = "INBOX") -> int:
        with self.lock:
            uid = self.next_uid
            self.next_uid += 1
            self.folders.setdefault(folder, []).append(Message(uid, data))
            return uid

    def find(self, name: str) -> str | None:
        for key in self.folders:
            if key.upper() == name.upper():
                return key
        return None


_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|(\S+)')


def _args(text: str) -> list[str]:
    return [m.group(1).replace('\\"', '"').replace("\\\\", "\\") if m.group(1) is not None else m.group(2)
            for m in _TOKEN.finditer(text)]


def _uidset(spec: str, uids: list[int]) -> list[int]:
    wanted: set[int] = set()
    top = max(uids, default=0)
    for part in spec.split(","):
        if ":" in part:
            a, b = part.split(":", 1)
            lo, hi = int(a), (top if b == "*" else int(b))
            wanted |= {u for u in uids if min(lo, hi) <= u <= max(lo, hi)}
        else:
            wanted.add(top if part == "*" else int(part))
    return [u for u in uids if u in wanted]


class Handler(socketserver.StreamRequestHandler):
    server: "ImapServer"

    def setup(self) -> None:
        if self.server.implicit_tls:
            self.request = self.server.tls.wrap_socket(self.request, server_side=True)
        super().setup()

    def send(self, line: str | bytes) -> None:
        self.wfile.write(line if isinstance(line, bytes) else line.encode())
        self.wfile.flush()

    def caps(self) -> str:
        caps = ["IMAP4rev1", "AUTH=PLAIN"]
        if not self.server.implicit_tls and not self.tls_active:
            caps.append("STARTTLS")
            caps.append("LOGINDISABLED")
        if self.server.store.move_supported:
            caps.append("MOVE")
        if self.server.store.uidplus:
            caps.append("UIDPLUS")
        return " ".join(caps)

    def handle(self) -> None:  # noqa: C901
        self.tls_active = self.server.implicit_tls
        self.authed = False
        self.selected: str | None = None
        store = self.server.store
        self.send("* OK IMAP4rev1 Testserver bereit\r\n")
        while True:
            raw = self.rfile.readline()
            if not raw:
                return
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if not line:
                continue
            tag, _, rest = line.partition(" ")
            cmd, _, arg = rest.partition(" ")
            cmd = cmd.upper()
            try:
                if cmd == "CAPABILITY":
                    self.send(f"* CAPABILITY {self.caps()}\r\n{tag} OK CAPABILITY completed\r\n")
                elif cmd == "NOOP":
                    self.send(f"{tag} OK NOOP completed\r\n")
                elif cmd == "LOGOUT":
                    self.send(f"* BYE Auf Wiedersehen\r\n{tag} OK LOGOUT completed\r\n")
                    return
                elif cmd == "STARTTLS" and not self.tls_active:
                    self.send(f"{tag} OK Begin TLS negotiation now\r\n")
                    self.request = self.server.tls.wrap_socket(self.request, server_side=True)
                    self.rfile = self.request.makefile("rb")
                    self.wfile = self.request.makefile("wb")
                    self.tls_active = True
                elif cmd == "LOGIN":
                    if not self.tls_active:
                        self.send(f"{tag} NO Anmeldung nur verschlüsselt\r\n")
                        continue
                    user, password = _args(arg)[:2]
                    if user == USER and password == PASSWORD:
                        self.authed = True
                        store.logins += 1
                        self.send(f"{tag} OK LOGIN completed\r\n")
                    else:
                        self.send(f"{tag} NO [AUTHENTICATIONFAILED] Anmeldung fehlgeschlagen\r\n")
                elif not self.authed:
                    self.send(f"{tag} BAD Bitte zuerst anmelden\r\n")
                elif cmd == "SELECT":
                    name = store.find(_args(arg)[0])
                    if name is None:
                        self.send(f"{tag} NO Ordner nicht gefunden\r\n")
                        continue
                    self.selected = name
                    self.send(
                        f"* {len(store.folders[name])} EXISTS\r\n* 0 RECENT\r\n* OK [UIDVALIDITY 1] UIDs gültig\r\n"
                        f"{tag} OK [READ-WRITE] SELECT completed\r\n"
                    )
                elif cmd == "CREATE":
                    name = _args(arg)[0]
                    if store.find(name):
                        self.send(f"{tag} NO [ALREADYEXISTS] Ordner existiert bereits\r\n")
                    else:
                        store.folders[name] = []
                        self.send(f"{tag} OK CREATE completed\r\n")
                elif cmd == "APPEND":
                    self.append(tag, arg)
                elif cmd == "EXPUNGE" and self.selected:
                    self.expunge(tag, None)
                elif cmd == "UID" and self.selected:
                    self.uid_command(tag, arg)
                else:
                    self.send(f"{tag} BAD Befehl nicht unterstützt\r\n")
            except (ValueError, IndexError):
                self.send(f"{tag} BAD Ungültige Argumente\r\n")

    def append(self, tag: str, arg: str) -> None:
        match = re.match(r'^("(?:[^"\\]|\\.)*"|\S+)(?: \([^)]*\))?(?: "[^"]*")? \{(\d+)\+?\}$', arg)
        if not match:
            self.send(f"{tag} BAD APPEND-Syntax\r\n")
            return
        folder = self.server.store.find(_args(match.group(1))[0])
        if folder is None:
            self.send(f"{tag} NO [TRYCREATE] Ordner nicht gefunden\r\n")
            return
        if not arg.endswith("+}"):
            self.send("+ Bereit\r\n")
        data = self.rfile.read(int(match.group(2)))
        self.rfile.readline()
        uid = self.server.store.add(data, folder)
        self.send(f"{tag} OK [APPENDUID 1 {uid}] APPEND completed\r\n")

    def expunge(self, tag: str, only: set[int] | None) -> None:
        box = self.server.store.folders[self.selected or "INBOX"]
        keep = [m for m in box if "\\Deleted" not in m.flags or (only is not None and m.uid not in only)]
        for _ in range(len(box) - len(keep)):
            self.send("* 1 EXPUNGE\r\n")
        box[:] = keep
        self.send(f"{tag} OK EXPUNGE completed\r\n")

    def uid_command(self, tag: str, arg: str) -> None:
        store = self.server.store
        box = store.folders[self.selected or "INBOX"]
        sub, _, rest = arg.partition(" ")
        sub = sub.upper()
        uids = [m.uid for m in box]
        if sub == "SEARCH":
            self.send(f"* SEARCH {' '.join(str(u) for u in uids)}\r\n{tag} OK SEARCH completed\r\n")
            return
        spec, _, rest = rest.partition(" ")
        targets = _uidset(spec, uids)
        by_uid = {m.uid: (i + 1, m) for i, m in enumerate(box)}
        if sub == "FETCH":
            item = rest.strip("()").upper()
            for uid in targets:
                seq, msg = by_uid[uid]
                if item == "RFC822.SIZE":
                    self.send(f"* {seq} FETCH (UID {uid} RFC822.SIZE {len(msg.data)})\r\n")
                elif item in ("BODY.PEEK[]", "BODY.PEEK[HEADER]", "RFC822"):
                    data = msg.data
                    name = "BODY[]"
                    if item == "BODY.PEEK[HEADER]":
                        end = data.find(b"\r\n\r\n")
                        data = data[: end + 4] if end >= 0 else data
                        name = "BODY[HEADER]"
                    self.send(f"* {seq} FETCH (UID {uid} {name} {{{len(data)}}}\r\n".encode() + data + b")\r\n")
                else:
                    self.send(f"{tag} BAD FETCH-Element nicht unterstützt\r\n")
                    return
            self.send(f"{tag} OK FETCH completed\r\n")
        elif sub in ("MOVE", "COPY"):
            if sub == "MOVE" and not store.move_supported:
                self.send(f"{tag} BAD MOVE nicht unterstützt\r\n")
                return
            target = store.find(_args(rest)[0])
            if target is None:
                self.send(f"{tag} NO [TRYCREATE] Zielordner fehlt\r\n")
                return
            for uid in targets:
                _, msg = by_uid[uid]
                store.folders[target].append(Message(msg.uid, msg.data, set()))
                if sub == "MOVE":
                    box.remove(msg)
                    self.send("* 1 EXPUNGE\r\n")
            self.send(f"{tag} OK {sub} completed\r\n")
        elif sub == "STORE":
            mode, _, flags = rest.partition(" ")
            names = set(flags.strip("()").split())
            for uid in targets:
                _, msg = by_uid[uid]
                if mode.upper().startswith("+FLAGS"):
                    msg.flags |= names
                elif mode.upper().startswith("-FLAGS"):
                    msg.flags -= names
            self.send(f"{tag} OK STORE completed\r\n")
        elif sub == "EXPUNGE" and store.uidplus:
            self.expunge(tag, set(targets))
        else:
            self.send(f"{tag} BAD UID-Befehl nicht unterstützt\r\n")


class ImapServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address: tuple[str, int], tls: ssl.SSLContext, *, implicit_tls: bool, store: Store) -> None:
        self.tls = tls
        self.implicit_tls = implicit_tls
        self.store = store
        super().__init__(address, Handler)


def server_context(cert: Path, key: Path) -> ssl.SSLContext:
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(cert, key)
    return ctx


def main() -> None:
    parser = argparse.ArgumentParser(description="IMAP-Testserver (Simulation)")
    parser.add_argument("--host", default="0.0.0.0")  # noqa: S104 - nur im Testnetz
    parser.add_argument("--port", type=int, default=993)
    parser.add_argument("--starttls-port", type=int, default=143)
    parser.add_argument("--cert", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--seed", type=Path, help="Verzeichnis mit fiktiven .eml-Dateien für den Posteingang")
    args = parser.parse_args()
    store = Store()
    if args.seed and args.seed.is_dir():
        for path in sorted(args.seed.glob("*.eml")):
            store.add(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    tls = server_context(args.cert, args.key)
    plain = ImapServer((args.host, args.starttls_port), tls, implicit_tls=False, store=store)
    threading.Thread(target=plain.serve_forever, daemon=True).start()
    print(f"IMAP-Testserver: IMAPS {args.port}, STARTTLS {args.starttls_port}, {sum(map(len, store.folders.values()))} Nachrichten", flush=True)
    ImapServer((args.host, args.port), tls, implicit_tls=True, store=store).serve_forever()


if __name__ == "__main__":
    main()
