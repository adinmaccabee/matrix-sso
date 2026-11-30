"""Let every member start/join Element Call calls in the tribe rooms.
Run inside the synapse container:  python - TOKEN < allow_calls.py   (TOKEN = an access token for @jacob)
Sets the call event types to power level 0 in every room Jacob is joined to.
"""
import json, sys, urllib.parse, urllib.request

TOKEN = sys.argv[1]
BASE = "http://localhost:8008"
CALL_EVENTS = {
    "org.matrix.msc3401.call": 0,          # call (room-level) state
    "org.matrix.msc3401.call.member": 0,   # per-participant call membership (what joining sends)
    "m.call.member": 0,                    # stable name, for newer clients
    "m.rtc.member": 0,
    "org.matrix.msc4075.rtc.notification": 0,
}

def call(method, path, body=None):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(r) as resp:
        return json.loads(resp.read() or b"{}")

me = call("GET", "/_matrix/client/v3/account/whoami")["user_id"]
assert me == "@jacob:home.arpa", me
for rid in call("GET", "/_matrix/client/v3/joined_rooms")["joined_rooms"]:
    q = urllib.parse.quote(rid)
    name = call("GET", f"/_matrix/client/v3/rooms/{q}/state/m.room.name/").get("name", rid)
    pl = call("GET", f"/_matrix/client/v3/rooms/{q}/state/m.room.power_levels/")
    events = pl.setdefault("events", {})
    if all(events.get(k) == v for k, v in CALL_EVENTS.items()):
        print(f"  {name}: already ok"); continue
    events.update(CALL_EVENTS)
    call("PUT", f"/_matrix/client/v3/rooms/{q}/state/m.room.power_levels/", pl)
    print(f"  {name}: call events -> power level 0")
