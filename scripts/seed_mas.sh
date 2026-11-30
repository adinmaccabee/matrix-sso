#!/usr/bin/env bash
# Apply scripts/sons_of_israel.py on a stack where MAS handles login (rerunnable).
#   1. regenerate the Authentik blueprint (the worker picks up the change by itself)
#   2. register missing accounts in MAS (MAS provisions them in Synapse)
#   3. issue compatibility tokens: an admin token for @akadmin, plus @jacob and every account
#      that still has a room to join
#   4. run the script's synapse mode with those tokens (rooms, invites, joins), then revoke them
set -euo pipefail
cd "$(dirname "$0")/.."
TOKENS=synapse/mas_tokens.json
trap 'rm -f "$TOKENS"' EXIT

python3 scripts/sons_of_israel.py blueprint blueprints/sons-of-israel.yaml

mapfile -t PEOPLE < <(python3 -c '
import sys; sys.path.insert(0, "scripts"); import sons_of_israel as s
for p in s.build_people(): print(p["localpart"] + "\t" + p["display"])')
EXISTING=$(docker compose exec -T postgresql psql -U authentik -d mas -tAc "select username from users")

token() {  # token USER [extra mas-cli args]
  docker compose exec -T mas mas-cli manage issue-compatibility-token -c /config/config.yaml "$@" 2>&1 | grep -o 'mct_[A-Za-z0-9_]*' | tail -1
}

declare -A TOK
NEW=()
for line in "${PEOPLE[@]}"; do
  user=${line%%$'\t'*}; display=${line#*$'\t'}
  if ! grep -qx "$user" <<<"$EXISTING"; then
    docker compose exec -T mas mas-cli manage register-user -c /config/config.yaml -y "$user" -d "$display" >/dev/null 2>&1
    NEW+=("$user")
  fi
done
echo "registered in MAS: ${#NEW[@]} new account(s) ${NEW[*]}"

# Wait until MAS has provisioned the new accounts in Synapse.
if ((${#NEW[@]})); then
  list=$(printf "'@%s:home.arpa'," "${NEW[@]}"); list=${list%,}
  for _ in $(seq 60); do
    n=$(docker compose exec -T postgresql psql -U authentik -d synapse -tAc "select count(*) from users where name in ($list)")
    [ "$n" -eq "${#NEW[@]}" ] && break; sleep 2
  done
  echo "provisioned in Synapse: $n/${#NEW[@]}"
fi

# Tokens are needed for @jacob (creates rooms, invites) and everyone with a room left to join.
mapfile -t PENDING < <(docker compose exec -T postgresql psql -U authentik -d synapse -tA -F $'\t' \
    -c "select user_id, room_id from local_current_membership where membership = 'join'" |
  python3 scripts/sons_of_israel.py pending synapse/sons_of_israel_state.json | grep -vx jacob || true)
echo "accounts with rooms left to join: ${#PENDING[@]}"

ADMIN=$(token akadmin --yes-i-want-to-grant-synapse-admin-privileges)
{
  printf '{"admin": "%s"' "$ADMIN"
  for user in jacob "${PENDING[@]}"; do printf ', "@%s:home.arpa": "%s"' "$user" "$(token "$user")"; done
  printf '}\n'
} > "$TOKENS"
chmod 600 "$TOKENS"

docker compose exec -T synapse python -u - synapse < scripts/sons_of_israel.py

docker compose exec -T synapse curl -fsS -X POST -H "Authorization: Bearer $ADMIN" -d '{}' \
  http://mas:8080/_matrix/client/v3/logout >/dev/null && echo "admin token revoked"
