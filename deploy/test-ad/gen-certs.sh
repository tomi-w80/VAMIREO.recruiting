#!/bin/bash
# Erzeugt Test-Zertifikate für das Test-AD (nur Entwicklung/Test):
#   ca.crt            – vertrauenswürdige Test-CA
#   server.crt/.key   – Serverzertifikat für test-ad / localhost (kein 127.0.0.1!)
#   foreign-ca.crt    – fremde CA für Negativtests (AT-56)
#   imap.crt/.key     – Serverzertifikat für den IMAP-Testserver test-imap (E-Mail-Eingang, 0.5.2)
set -euo pipefail
OUT="${1:-$(dirname "$0")/certs}"
mkdir -p "$OUT"
cd "$OUT"
EXT=(subjectAltName=DNS:test-ad,DNS:localhost extendedKeyUsage=serverAuth
     keyUsage=critical,digitalSignature,keyEncipherment basicConstraints=CA:FALSE
     authorityKeyIdentifier=keyid subjectKeyIdentifier=hash)
imap_cert() {
  [ -f imap.crt ] && return 0
  openssl req -newkey rsa:2048 -nodes -subj "/CN=test-imap" -keyout imap.key -out imap.csr 2>/dev/null
  printf '%s\n' "${EXT[@]}" | sed 's/^subjectAltName=.*/subjectAltName=DNS:test-imap,DNS:localhost/' > imap-ext.cnf
  openssl x509 -req -in imap.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 3650 \
    -extfile imap-ext.cnf -out imap.crt 2>/dev/null
  chmod 644 imap.key  # nur Test: der IMAP-Testserver läuft ohne Root-Rechte
  rm -f imap.csr imap-ext.cnf ca.srl
  echo "IMAP-Testzertifikat erzeugt in $OUT"
}
if [ -f server.crt ] && [ -f foreign-ca.crt ]; then
  imap_cert
  exit 0
fi
# CA-Erweiterungen nach RFC 5280, damit auch strikte Prüfungen (Python ≥ 3.13) greifen
CA_EXT=(-addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
        -addext "subjectKeyIdentifier=hash")
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=VAMIREO Test-CA" "${CA_EXT[@]}" \
  -keyout ca.key -out ca.crt 2>/dev/null
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=Fremde Test-CA" "${CA_EXT[@]}" \
  -keyout foreign-ca.key -out foreign-ca.crt 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=test-ad" -keyout server.key -out server.csr 2>/dev/null
printf '%s\n' "${EXT[@]}" > ext.cnf
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 3650 \
  -extfile ext.cnf -out server.crt 2>/dev/null
chmod 600 server.key
rm -f server.csr ext.cnf ca.srl
imap_cert
echo "Test-Zertifikate erzeugt in $OUT"
