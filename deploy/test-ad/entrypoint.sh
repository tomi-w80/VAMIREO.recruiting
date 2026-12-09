#!/bin/bash
# Provisioniert eine fiktive Test-Domäne und startet Samba im Vordergrund.
set -euo pipefail

REALM="${TEST_AD_REALM:-TESTAD.VAMIREO.TEST}"
DOMAIN="${TEST_AD_DOMAIN:-TESTAD}"
ADMINPASS="${TEST_AD_ADMIN_PASSWORD:-Admin-Test-2026!}"
USERPASS="${TEST_AD_USER_PASSWORD:-Test-Passwort-2026!}"
CERTS=/certs

if [ ! -f /var/lib/samba/private/sam.ldb ]; then
  samba-tool domain provision \
    --server-role=dc --use-rfc2307 --dns-backend=NONE \
    --realm="$REALM" --domain="$DOMAIN" --adminpass="$ADMINPASS" \
    --option="tls enabled = yes" \
    --option="tls keyfile = $CERTS/server.key" \
    --option="tls certfile = $CERTS/server.crt" \
    --option="tls cafile = $CERTS/ca.crt" \
    --option="ldap server require strong auth = yes" \
    --option="server services = -dns" \
    --option="dns update command = /bin/true"

  # Passwortrichtlinie nur für die Testdomäne lockern (Konten werden in Tests häufig neu gesetzt).
  samba-tool domain passwordsettings set --history-length=0 --min-pwd-age=0 \
    --account-lockout-threshold=0 >/dev/null

  # Fiktive Organisationseinheit und Gruppen
  samba-tool ou add "OU=Mitarbeitende"
  samba-tool group add VAMIREO-recruiting
  samba-tool group add Recruiting-Untergruppe
  samba-tool group add Andere-Anwendung
  samba-tool group addmembers VAMIREO-recruiting Recruiting-Untergruppe

  create_user() {  # benutzername vorname nachname
    samba-tool user create "$1" "$USERPASS" --given-name="$2" --surname="$3" \
      --mail-address="$1@testad.vamireo.test" --userou="OU=Mitarbeitende"
  }
  create_user erika.musterfrau Erika Musterfrau
  create_user max.mustermann Max Mustermann
  create_user lena.beispiel Lena Beispiel
  create_user ohne.gruppe Otto Ohnegruppe
  create_user gesperrt.konto Gerd Gesperrt
  create_user verschachtelt.konto Vera Verschachtelt

  samba-tool group addmembers VAMIREO-recruiting erika.musterfrau,max.mustermann,lena.beispiel,gesperrt.konto
  samba-tool group addmembers Recruiting-Untergruppe verschachtelt.konto
  samba-tool group addmembers Andere-Anwendung ohne.gruppe
  samba-tool user disable gesperrt.konto

  # Dienstkonto für Suche und Revalidierung (Bind-DN)
  samba-tool user create svc-recruiting "$USERPASS" --userou="OU=Mitarbeitende" \
    --given-name=Dienst --surname=Recruiting
  touch /var/lib/samba/.provisioned
fi

exec samba --foreground --no-process-group --debug-stdout -d 1
