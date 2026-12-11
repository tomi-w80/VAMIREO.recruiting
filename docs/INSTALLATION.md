# Installation – VAMIREO.recruiting

| Merkmal | Wert |
|---|---|
| Version | 0.5.5 (Phasen 1 bis 5, Korrektur 5) |
| Stand | 10.12.2026 |
| Status | Grundinstallation für Test- und Abnahmeumgebungen. **Nicht für den Produktivbetrieb freigegeben.** Backup, Restore, Update und Deinstallation folgen in Phase 6 (`BACKUP_RESTORE.md`, `UPDATE.md`). |

## 1. Voraussetzungen

| Komponente | Anforderung |
|---|---|
| Betriebssystem | Linux-Server (x86_64) mit Docker Engine ≥ 24 und Docker Compose v2 |
| Ressourcen (0.5.0) | 2 vCPU, 6 GB RAM (davon bis 2 GB für ClamAV), 20 GB freier Speicher zuzüglich Platz für Bewerbungsunterlagen (Referenzumgebung für spätere Lasttests: OE-05) |
| Netzwerk | Ein externer Reverse-Proxy (z. B. vorhandener Nginx, Traefik, HAProxy) übernimmt TLS und leitet auf den veröffentlichten Port weiter. Ausgehend: LDAPS/STARTTLS zum Domänencontroller, SMTP zum Mailserver, HTTPS zu den ClamAV-Signaturservern (`database.clamav.net`) oder einem internen Spiegel (OE-13). |
| Build | Zugriff auf Docker Hub, PyPI und npm beim Erstellen der Images (oder vorab gebaute Images aus einer internen Registry, OE-30) |

Die Anwendung benötigt **keine** anderen VAMIREO-Anwendungen, keine gemeinsame Datenbank und keine externen Cloud-Dienste.

## 2. Aufbau

```
Browser ──HTTPS──▶ externer Reverse-Proxy ──HTTP──▶ proxy (nginx, Port 8480 auf 127.0.0.1)
                                                       ├── /karriere/ Bewerberportal (öffentlich, statisch)
                                                       ├── /app/      interne Oberfläche (statisch)
                                                       └── /api/      ──▶ backend (FastAPI)
                                                                            ├── db (PostgreSQL 17)
                                                                            ├── redis (Celery-Broker)
                                                                            ├── Volume documents (Unterlagen)
                                                                            ├── Volume deletion_journal (Löschjournal)
                                                                            └── LDAP/AD (ausgehend)
                                                     worker / scheduler (Celery) ──▶ db, redis, LDAP, SMTP, clamav
```

| Dienst | Aufgabe | Netzwerke |
|---|---|---|
| `proxy` | Auslieferung der Oberfläche, Weiterleitung `/api`, Sicherheits-Header, Rate-Limits | `edge` |
| `migrate` | Führt beim Start die Datenbankmigrationen aus und beendet sich | `internal` |
| `backend` | REST-API | `edge`, `internal`, `egress` |
| `worker` | Hintergrundaufgaben (E-Mail-Versand, Virenprüfung, LDAP-Revalidierung, Stellen-Zeitsteuerung, Bereinigung, tägliche Löschroutine um 02:17 Uhr) | `internal`, `egress` |
| `scheduler` | Zeitplan der Hintergrundaufgaben (Celery Beat) | `internal` |
| `db` | PostgreSQL 17 | `internal` |
| `redis` | Nachrichtenbroker (mit Passwort) | `internal` |
| `clamav` | Virenscanner (`clamd`) für alle Uploads; Signaturaktualisierung mit `freshclam` | `internal`, `clamav_update` |

- Netzwerk `internal` ist als `internal: true` angelegt: Datenbank und Redis haben keinen Internetzugang und keinen veröffentlichten Port.
- Alle Netzwerk- und Volume-Namen beginnen mit dem Compose-Projektnamen (Standard `vamireo-recruiting`). Mehrere Installationen oder andere Projekte auf demselben Host kollidieren deshalb nicht, solange Projektname und Port verschieden sind.
- Alle Container der Anwendung laufen mit schreibgeschütztem Dateisystem, ohne zusätzliche Linux-Capabilities und mit `no-new-privileges`. Ausnahme: Das offizielle ClamAV-Image braucht ein beschreibbares Dateisystem; es läuft mit `no-new-privileges` und ist nur aus dem internen Netz erreichbar.
- Volumes: `db_data` (Datenbank), `documents` (Bewerbungsunterlagen, nur `backend` und `worker`), `deletion_journal` (Löschjournal seit 0.5.0, nur `backend` und `worker`), `clamav_db` (Virensignaturen). `documents` gehört in jede Datensicherung zusammen mit der Datenbank. `deletion_journal` wird **getrennt** davon gesichert: Es dient dazu, nach einer Wiederherstellung die seither erfolgten Löschungen erneut anzuwenden (siehe `ADMINISTRATION.md` 18).
- Nach dem ersten Start lädt ClamAV die Signaturen herunter. Das dauert einige Minuten; bis dahin ist der Dienst nicht `healthy` und `worker` startet nicht. Uploads werden in dieser Zeit angenommen und geprüft, sobald ClamAV bereit ist.

## 3. Installation

### 3.1 Repository und Konfiguration

```bash
git clone <Repository-URL> vamireo-recruiting
```

```bash
cd vamireo-recruiting && cp .env.example .env
```

In `.env` anpassen:

| Variable | Bedeutung | Standard |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | Projektname, Präfix für Container, Netzwerke, Volumes | `vamireo-recruiting` |
| `RECRUITING_HTTP_BIND` / `RECRUITING_HTTP_PORT` | Adresse und Port, auf dem der externe Reverse-Proxy die Anwendung erreicht | `127.0.0.1` / `8480` |
| `RECRUITING_TRUSTED_PROXIES` | IP/CIDR des externen Reverse-Proxys; nur von dort wird `X-Forwarded-For` übernommen | `127.0.0.1/32` |
| `RECRUITING_SECRETS_DIR` | Verzeichnis mit den Secrets (außerhalb des Repositorys empfohlen) | `./secrets` |
| `RECRUITING_SESSION_COOKIE_SECURE` | Sitzungs-Cookie nur über HTTPS. In Produktion zwingend `true`; die Anwendung startet sonst nicht. | `true` |
| `RECRUITING_API_DOCS_ENABLED` | OpenAPI-Beschreibung für Berechtigte unter `/api/internal/v1/openapi.json` | `false` |
| `RECRUITING_*_CPUS`, `RECRUITING_*_MEMORY` | Ressourcenlimits je Dienst | siehe `.env.example` |
| `RECRUITING_CLAMAV_NO_FRESHCLAMD` | `true` schaltet die Signaturaktualisierung ab (nur sinnvoll, wenn die Signaturen anderweitig in das Volume `clamav_db` gelangen) | `false` |

`.env` enthält keine Passwörter. Passwörter und Schlüssel liegen ausschließlich im Secrets-Verzeichnis.

### 3.2 Secrets erzeugen

```bash
scripts/generate-secrets.sh
```

Das Skript erzeugt `master_key`, `db_owner_password`, `db_app_password` und `redis_password` mit Zufallswerten sowie seit 0.5.5 die leere Datei `kerberos.keytab` (für die Windows-Anmeldung, Administrationshandbuch §5.1; ohne Einrichtung bleibt sie leer). Vorhandene Dateien überschreibt es nie. Das Verzeichnis erhält die Rechte `0700`. Die Dateien sind `0644`, damit die Container-Benutzer sie lesen können.

> **Master-Key sichern.** Mit dem Master-Key sind das LDAP-Bind-Passwort, das SMTP-Passwort und die MFA-Geheimnisse verschlüsselt. Geht er verloren, müssen diese neu eingerichtet werden. Den Schlüssel getrennt von den Datensicherungen aufbewahren.

### 3.3 Images bauen und starten

```bash
docker compose build
```

```bash
docker compose up -d
```

Beim Bauen werden die Systempakete der Basis-Images aktualisiert (Debian-Spiegel `deb.debian.org`, Alpine-Spiegel). Ist der Spiegel nicht erreichbar, bricht der Build ab, damit kein veraltetes Image entsteht. Ein HTTP-Proxy wird über die Umgebungsvariablen `http_proxy`/`https_proxy` an den Build weitergegeben.

Hinter einem TLS-prüfenden Proxy kann beim Bauen eine zusätzliche CA übergeben werden. Sie wird nur während des Builds verwendet und gelangt nicht ins Image:

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f backend/Dockerfile -t vamireo-recruiting-backend:0.5.5 .
```

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f frontend/Dockerfile -t vamireo-recruiting-proxy:0.5.5 .
```

Kontrolle:

```bash
docker compose ps
```

```bash
curl -s http://127.0.0.1:8480/api/health/ready
```

Alle Dienste müssen `healthy` sein (`migrate` endet mit `exited (0)`). Die Bereitschaftsprüfung liefert `{"status":"ok"}`.

### 3.4 Ersten Administrator anlegen

```bash
docker compose exec backend recruiting-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Das Passwort wird verdeckt abgefragt (mindestens 12 Zeichen, darf den Benutzernamen nicht enthalten). Der Befehl verweigert die Ausführung, wenn bereits ein Administrator existiert. Bei der ersten Anmeldung muss der Administrator die Zwei-Faktor-Anmeldung (TOTP) einrichten und erhält einmalig verwendbare Wiederherstellungscodes.

Die Administratorrolle enthält **keine** fachlichen Rechte. Wer Bewerbungen bearbeiten soll, erhält dazu eine eigene, fachliche Rolle (siehe `ADMINISTRATION.md`).

### 3.5 Externer Reverse-Proxy

Beispiel für Nginx (TLS-Terminierung auf dem Host):

```nginx
server {
    listen 443 ssl;
    server_name bewerbung.example.invalid;
    ssl_certificate     /etc/ssl/certs/bewerbung.pem;
    ssl_certificate_key /etc/ssl/private/bewerbung.key;
    client_max_body_size 60m;
    proxy_read_timeout 180s;   # Uploads

    location / {
        proxy_pass http://127.0.0.1:8480;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

Das Bewerberportal ist unter `https://<host>/karriere/` erreichbar (`https://<host>/` leitet dorthin weiter), die interne Oberfläche unter `https://<host>/app/`. Die öffentliche Adresse muss in den Einstellungen als „Basis-URL der Anwendung“ eingetragen werden; daraus entstehen die Links in E-Mails und QR-Codes. Die Anwendung setzt ein Sitzungs-Cookie mit dem Präfix `__Host-` und benötigt deshalb HTTPS.

## 4. Anbindung an das Active Directory

Die LDAP-Konfiguration erfolgt in der Oberfläche unter **Administration → LDAP/AD** und wirkt ohne Neustart. Einzelheiten: `ADMINISTRATION.md` §4. Erforderlich sind:

- Domänencontroller (Hostname, der im Serverzertifikat steht), Port, LDAPS oder STARTTLS,
- Base-DN, Bind-Konto mit Leserechten,
- DN der **einen** Zugangsgruppe,
- das CA-Zertifikat (PEM), das das Serverzertifikat des Domänencontrollers ausgestellt hat.

Unverschlüsselte Verbindungen und das Abschalten der Zertifikatsprüfung sind nicht vorgesehen.

## 5. Betrieb

| Aufgabe | Befehl |
|---|---|
| Status | `docker compose ps` |
| Protokolle | `docker compose logs -f backend worker` |
| Stoppen | `docker compose stop` |
| Starten | `docker compose start` |
| Integrität des Audit-Protokolls prüfen | `docker compose exec backend recruiting-cli verify-audit` |
| Löschroutine sofort ausführen | `docker compose exec backend recruiting-cli run-retention` |
| Löschungen nach einer Wiederherstellung erneut anwenden | `docker compose exec backend recruiting-cli reapply-deletions` |
| Alte Audit-Einträge entfernen (Vorschau, dann ausführen) | `docker compose run --rm migrate recruiting-cli purge-audit-log --dry-run` bzw. ohne `--dry-run` |

Technische Protokolle enthalten keine Bewerberdaten und keine Passwörter.

## 6. Nur für Test- und Entwicklungsumgebungen

| Zweck | Befehl |
|---|---|
| Fiktive Demodaten anlegen (in `production` gesperrt) | `docker compose exec backend recruiting-cli seed-demo` |
| Entwicklungsdienste (PostgreSQL, Redis, Test-AD auf `127.0.0.1`) | `docker compose -f compose.dev.yaml up -d` |
| Stack mit Test-AD und Mailpit (Simulation), ClamAV ohne Signaturaktualisierung | `docker compose -f compose.yaml -f compose.test.yaml up -d` |

Die Demodaten sind fiktiv (Adressen unter `example.invalid`). Das Test-AD ist ein Samba-Container mit fiktiven Konten und einer eigenen Test-CA. Ergebnisse dagegen gelten als **Simulation** (Pflichtenheft §30.1).

## 7. Noch nicht enthalten (folgt laut Entwicklungsplan)

- Backup/Restore, Update- und Deinstallationsskripte (Phase 6). Bis dahin: Datenbank **und** Volume `documents` gemeinsam sichern, `deletion_journal` getrennt davon.

**Hinweis zum Update auf 0.5.0:** Die Migration setzt für bereits beendete Verfahren ein Löschdatum (Einstellung: 3 Monate nach Eintritt, sonst 6 Monate nach Abschluss). Liegt es in der Vergangenheit, löscht die nächste tägliche Löschroutine (02:17 Uhr) diese Bewerbungen. Soll eine Bewerbung erhalten bleiben, vorher eine Löschsperre anlegen. Die Anstehenden zeigt die Löschübersicht.

**Hinweis zum Update auf 0.5.5:** Vor dem Update `scripts/generate-secrets.sh` erneut ausführen. Es legt nur die neue Datei `secrets/kerberos.keytab` an und lässt vorhandene Geheimnisse unverändert; ohne diese Datei startet `docker compose` nicht. Systemrechte wirken ab 0.5.5 nur noch für lokale Konten mit Zwei-Faktor-Anmeldung: Hat bisher ein AD-Konto administriert, vorher ein lokales Administrationskonto einrichten (`recruiting-cli create-admin`).
