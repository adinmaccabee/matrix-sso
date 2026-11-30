#!/usr/bin/env bash
# Health check for the local home.arpa stack (uses Caddy's local CA).
cd "$(dirname "$0")"
CA=caddy/data/caddy/pki/authorities/local/root.crt
R="--resolve home.arpa:443:127.0.0.1 --resolve matrix.home.arpa:443:127.0.0.1 --resolve auth.home.arpa:443:127.0.0.1 --resolve chat.home.arpa:443:127.0.0.1"
g() { curl -sS -m 10 --cacert $CA $R "$@"; }
docker compose ps --format '{{.Service}}\t{{.Status}}'
echo "auth_metadata issuer: $(g https://matrix.home.arpa/_matrix/client/v1/auth_metadata | python3 -c 'import sys,json; print(json.load(sys.stdin).get("issuer"))' 2>&1)"
echo "MAS discovery:        $(g https://home.arpa/.well-known/openid-configuration -o /dev/null -w '%{http_code}')"
echo "legacy login (MAS):   $(g https://matrix.home.arpa/_matrix/client/v3/login | cut -c1-150)"
echo "rtc transports:       $(g https://matrix.home.arpa/_matrix/client/v1/rtc/transports -o /dev/null -w '%{http_code} (401 = exists, needs auth)')"
echo "sliding sync:         $(g -X POST https://matrix.home.arpa/_matrix/client/unstable/org.matrix.simplified_msc3575/sync -o /dev/null -w '%{http_code} (401 = exists, needs auth)')"
echo "well-known client:    $(g https://home.arpa/.well-known/matrix/client | cut -c1-120)..."
echo "lk-jwt healthz:       $(g https://matrix.home.arpa/livekit/jwt/healthz -o /dev/null -w '%{http_code}')"
echo "livekit:              $(g https://matrix.home.arpa/livekit/sfu/ -w ' %{http_code}')"
echo "element:              $(g https://chat.home.arpa -o /dev/null -w '%{http_code}')"
echo "authentik upstream (MAS -> Authentik): $(docker compose logs mas --since 2m --no-log-prefix 2>&1 | grep -c 'Failed to fetch provider metadata') recent metadata errors"
