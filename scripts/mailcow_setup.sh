#!/bin/bash
# Set up mailcow at https://mail.home.arpa next to this stack, with login through Authentik.
# Rerunnable. Needs: this stack running, jq, and MAILCOW_OIDC_SECRET in .env
# (blueprints/mailcow.yaml creates the matching Authentik provider).
#
#   bash scripts/mailcow_setup.sh [mailcow dir, default ~/mailcow-dockerized]
#
# mailcow's nginx listens on 127.0.0.1:8880 only; Caddy serves it as mail.home.arpa.
# Mail stays local: domain home.arpa, no Let's Encrypt, no public DNS.
set -euo pipefail
STACK=$(cd "$(dirname "$0")/.." && pwd)
MC=${1:-$HOME/mailcow-dockerized}
SECRET=$(grep '^MAILCOW_OIDC_SECRET=' "$STACK/.env" | cut -d= -f2)
[ -n "$SECRET" ] || { echo "Set MAILCOW_OIDC_SECRET in .env first (openssl rand -hex 32)"; exit 1; }
command -v jq >/dev/null || { echo "jq is required"; exit 1; }

# 1. Clone and generate mailcow.conf
[ -d "$MC" ] || git clone https://github.com/mailcow/mailcow-dockerized "$MC"
cd "$MC"
if [ ! -f mailcow.conf ]; then
  MAILCOW_HOSTNAME=mail.home.arpa MAILCOW_TZ=$(cat /etc/timezone 2>/dev/null || echo UTC) \
    MAILCOW_BRANCH=master SKIP_CLAMD=y ./generate_config.sh < /dev/null
fi
sed -i \
  -e 's/^HTTP_PORT=.*/HTTP_PORT=8880/'   -e 's/^HTTP_BIND=.*/HTTP_BIND=127.0.0.1/' \
  -e 's/^HTTPS_PORT=.*/HTTPS_PORT=8443/' -e 's/^HTTPS_BIND=.*/HTTPS_BIND=127.0.0.1/' \
  -e 's/^HTTP_REDIRECT=.*/HTTP_REDIRECT=n/' \
  -e 's/^SKIP_LETS_ENCRYPT=.*/SKIP_LETS_ENCRYPT=y/' -e 's/^SKIP_IP_CHECK=.*/SKIP_IP_CHECK=y/' \
  -e 's/^SKIP_HTTP_VERIFICATION=.*/SKIP_HTTP_VERIFICATION=y/' \
  mailcow.conf
if ! grep -q '^API_KEY=' mailcow.conf; then
  sed -i "s/^#API_KEY=$/API_KEY=$(openssl rand -hex 24)/; s|^#API_ALLOW_FROM=.*|API_ALLOW_FROM=127.0.0.1,172.16.0.0/12,192.168.0.0/16,10.0.0.0/8|" mailcow.conf
fi

# 2. Let PHP reach auth.home.arpa (Caddy on the host) and trust the Caddy CA
img=$(docker compose config --format json | jq -r '.services["php-fpm-mailcow"].image')
mkdir -p data/conf/local-ca
docker run --rm --entrypoint cat "$img" /etc/ssl/certs/ca-certificates.crt > data/conf/local-ca/ca-certificates.crt
cat "$STACK/caddy/data/caddy/pki/authorities/local/root.crt" >> data/conf/local-ca/ca-certificates.crt
cat > docker-compose.override.yml <<'EOF'
# From matrix-sso/scripts/mailcow_setup.sh: let mailcow's PHP reach Authentik (auth.home.arpa via
# the matrix-sso Caddy published on the host) and trust the Caddy local CA (image CAs + Caddy root).
services:
  php-fpm-mailcow:
    extra_hosts:
      - "auth.home.arpa:host-gateway"
    volumes:
      - ./data/conf/local-ca/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro
EOF

# 3. Start and wait for the API
docker compose up -d
KEY=$(grep '^API_KEY=' mailcow.conf | cut -d= -f2)
api() { # method path [json]
  if [ "$1" = GET ]; then curl -s -H "X-API-Key: $KEY" "http://127.0.0.1:8880/api/v1/$2"
  else curl -s -H "X-API-Key: $KEY" -H 'Content-Type: application/json' -X POST -d "$3" "http://127.0.0.1:8880/api/v1/$2"; fi
}
for _ in $(seq 1 60); do api GET get/status/version | jq -e .version >/dev/null 2>&1 && break; sleep 5; done

# 4. Mail domain, SSO (mailboxes are created on first login from the Default template)
api GET get/domain/home.arpa | jq -e '.domain_name' >/dev/null 2>&1 || \
  api POST add/domain '{"domain":"home.arpa","description":"Local test domain","aliases":400,"mailboxes":200,"defquota":1024,"maxquota":10240,"quota":204800,"active":1,"restart_sogo":1}' | jq -c '.[] | {type,msg}'
TPL=$(api GET get/mailbox/template/all | jq -r '.[0].template')
A=https://auth.home.arpa/application/o
api POST edit/identity-provider "$(jq -nc --arg s "$SECRET" --arg t "$TPL" --arg a "$A" '{items:["identity-provider"],attr:{
  authsource:"generic-oidc", authorize_url:($a+"/authorize/"), token_url:($a+"/token/"), userinfo_url:($a+"/userinfo/"),
  client_id:"mailcow", client_secret:$s, redirect_url:"https://mail.home.arpa", client_scopes:"openid profile email",
  ignore_ssl_error:0, login_provisioning:1, default_template:$t}}')" | jq -c '.[] | {type,msg}'

# 5. Replace the default admin password (admin/moohoo); saved to .admin-password in the mailcow dir
if [ ! -f .admin-password ]; then
  PW="$(openssl rand -base64 18 | tr -d '/+=')Aa1"
  r=$(api POST edit/admin "$(jq -nc --arg p "$PW" '{items:["admin"],attr:{username_new:"admin",active:1,password:$p,password2:$p}}')")
  echo "$r" | jq -c '.[] | {type,msg}'
  echo "$r" | jq -e 'all(.type=="success")' >/dev/null && (umask 077; echo "$PW" > .admin-password)
fi
echo "Done: https://mail.home.arpa (admin password in $MC/.admin-password)"
