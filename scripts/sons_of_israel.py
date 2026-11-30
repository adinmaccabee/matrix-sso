"""Sons of Israel: Jacob + sons + grandsons + great-grandsons + great-great-grandsons (NRSVUE spellings).

Sources: Genesis 46:8-27 (sons, grandsons, sons of Perez and Beriah),
Exodus 6:16-19 (sons of Gershon, Kohath, Merari), Numbers 26:8 (Eliab son of Pallu),
Numbers 26:29,35 (Machir son of Manasseh; Shuthelah, Becher, Tahan of Ephraim).
Generation 5 (GEN5): Numbers 26:9, 29, 36; Exodus 6:20-22; 1 Chronicles 2:9, 7:31-32, 23:19-23.

Modes:
  python3 sons_of_israel.py blueprint OUT.yaml   -> Authentik blueprint (users)
  python  sons_of_israel.py synapse              -> run INSIDE the synapse container:
                                                    accounts, rooms, invites, joins (idempotent)
  python3 sons_of_israel.py list                 -> print everyone (gen, mxid, display name, rooms)

With MAS enabled, Synapse's admin login endpoint is gone: run scripts/seed_mas.sh instead. It
registers accounts in MAS, issues compatibility tokens into /data/mas_tokens.json, then runs the
synapse mode, which uses those tokens when the file exists.
"""
import json, sys

SERVER = "home.arpa"

# (person, father, generation). Generation 1 = Jacob.
TREE = {
    "Reuben":   {"Hanoch": [], "Pallu": ["Eliab"], "Hezron": [], "Carmi": []},
    "Simeon":   {"Jemuel": [], "Jamin": [], "Ohad": [], "Jachin": [], "Zohar": [], "Shaul": []},
    "Levi":     {"Gershon": ["Libni", "Shimei"], "Kohath": ["Amram", "Izhar", "Hebron", "Uzziel"],
                 "Merari": ["Mahli", "Mushi"]},
    "Judah":    {"Er": [], "Onan": [], "Shelah": [], "Perez": ["Hezron", "Hamul"], "Zerah": []},
    "Issachar": {"Tola": [], "Puvah": [], "Jashub": [], "Shimron": []},
    "Zebulun":  {"Sered": [], "Elon": [], "Jahleel": []},
    "Gad":      {"Ziphion": [], "Haggi": [], "Shuni": [], "Ezbon": [], "Eri": [], "Arodi": [], "Areli": []},
    "Asher":    {"Imnah": [], "Ishvah": [], "Ishvi": [], "Beriah": ["Heber", "Malchiel"]},
    "Joseph":   {"Manasseh": ["Machir"], "Ephraim": ["Shuthelah", "Becher", "Tahan"]},
    "Benjamin": {"Bela": [], "Becher": [], "Ashbel": [], "Gera": [], "Naaman": [], "Ehi": [],
                 "Rosh": [], "Muppim": [], "Huppim": [], "Ard": []},
    "Dan":      {"Hashum": []},
    "Naphtali": {"Jahzeel": [], "Guni": [], "Jezer": [], "Shillem": []},
}

# Generation 5: sons of the great-grandsons, keyed by (tribe, father). Only lines where scripture
# names them. Gershon's grandsons are left out: 1 Chronicles 6 and 23 disagree about them.
GEN5 = {
    ("Reuben", "Eliab"):     ["Nemuel", "Dathan", "Abiram"],                     # Num 26:9
    ("Levi", "Amram"):       ["Aaron", "Moses"],                                 # Exod 6:20
    ("Levi", "Izhar"):       ["Korah", "Nepheg", "Zichri"],                      # Exod 6:21
    ("Levi", "Uzziel"):      ["Mishael", "Elzaphan", "Sithri"],                  # Exod 6:22
    ("Levi", "Hebron"):      ["Jeriah", "Amariah", "Jahaziel", "Jekameam"],      # 1 Chr 23:19
    ("Levi", "Mahli"):       ["Eleazar", "Kish"],                                # 1 Chr 23:21
    ("Levi", "Mushi"):       ["Mahli", "Eder", "Jeremoth"],                      # 1 Chr 23:23
    ("Judah", "Hezron"):     ["Jerahmeel", "Ram", "Chelubai"],                   # 1 Chr 2:9
    ("Asher", "Heber"):      ["Japhlet", "Shomer", "Hotham"],                    # 1 Chr 7:32
    ("Asher", "Malchiel"):   ["Birzaith"],                                       # 1 Chr 7:31
    ("Joseph", "Machir"):    ["Gilead"],                                         # Num 26:29
    ("Joseph", "Shuthelah"): ["Eran"],                                           # Num 26:36
}

# 12 tribe rooms, one per son of Jacob (Ephraim and Manasseh are part of Joseph's room),
# plus ALL_ROOM, which everyone is in.
ROOMS = {
    "reuben": "Reuben", "simeon": "Simeon", "levi": "Levi", "judah": "Judah",
    "issachar": "Issachar", "zebulun": "Zebulun", "dan": "Dan", "naphtali": "Naphtali",
    "gad": "Gad", "asher": "Asher", "joseph": "Joseph", "benjamin": "Benjamin",
    "israel": "Israel (Jacob)",
}
ALL_ROOM = "israel"
TOPICS = {
    "levi": "Descendants of Levi. Genesis 46:11; Exodus 6:16-19.",
    "joseph": "Descendants of Joseph through Manasseh and Ephraim. Genesis 46:20; Numbers 26:29, 35.",
    "israel": "All the descendants of Jacob, whose name became Israel. Genesis 32:28; 46:8-27.",
}


def build_people():
    """Return list of dicts: key, name, father, gen, tribe(son of Jacob)."""
    people = [{"name": "Jacob", "father": None, "gen": 1, "tribe": None}]
    for son, grandsons in TREE.items():
        people.append({"name": son, "father": "Jacob", "gen": 2, "tribe": son})
        for gs, ggs in grandsons.items():
            people.append({"name": gs, "father": son, "gen": 3, "tribe": son})
            for g in ggs:
                people.append({"name": g, "father": gs, "gen": 4, "tribe": son})
    for (tribe, father), sons in GEN5.items():
        assert any(p["tribe"] == tribe and p["name"] == father and p["gen"] == 4 for p in people), father
        for s in sons:
            people.append({"name": s, "father": father, "gen": 5, "tribe": tribe})
    # Usernames: lowercase name; names used by more than one person get ".<tribe>" (Ephraim/Manasseh
    # lines use the tribe-room name, not Joseph, so they read naturally).
    # Duplicates are counted over generations 1-4 only, so adding generation 5 never renames an
    # existing account; a generation-5 name that is already taken gets ".<father>" (@mahli.mushi).
    counts = {}
    for p in people:
        if p["gen"] <= 4:
            counts[p["name"]] = counts.get(p["name"], 0) + 1
    for p in people:
        # Name qualifier for duplicate names (kept stable: e.g. @becher.ephraim, @hezron.judah).
        base = p["name"].lower()
        if p["gen"] == 5:
            p["localpart"] = f"{base}.{p['father'].lower()}" if p["name"] in counts else base
        else:
            p["localpart"] = f"{base}.{name_qualifier(p)}" if counts[p["name"]] > 1 else base
        p["mxid"] = f"@{p['localpart']}:{SERVER}"
        p["display"] = "Jacob (Israel)" if p["name"] == "Jacob" else f"{p['name']} son of {p['father']}"
    return people


def name_qualifier(p):
    """Suffix for duplicate names: the son of Jacob, or Ephraim/Manasseh within Joseph's line."""
    if p["tribe"] == "Joseph":
        return (p["name"] if p["gen"] == 3 else p["father"]).lower()
    return p["tribe"].lower()


def rooms_of(p):
    if p["name"] == "Jacob":
        return list(ROOMS)
    return [p["tribe"].lower(), ALL_ROOM]


# ---------------------------------------------------------------- Authentik blueprint
def write_blueprint(path):
    q = json.dumps  # JSON strings are valid YAML scalars
    lines = [
        "# yaml-language-server: $schema=https://goauthentik.io/blueprints/schema.json",
        "# Generated by scripts/sons_of_israel.py - do not edit by hand.",
        "version: 1",
        "metadata:",
        "  name: Sons of Israel users",
        "entries:",
    ]
    for p in build_people():
        lines += [
            "  - model: authentik_core.user",
            f"    identifiers:",
            f"      username: {q(p['localpart'])}",
            f"    attrs:",
            f"      name: {q(p['display'])}",
            f"      path: {q('users/sons-of-israel')}",
            f"      is_active: true",
            f"      attributes:",
            f"        generation: {p['gen']}",
            f"        rooms: {q(rooms_of(p))}",
        ]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {path}")


# ---------------------------------------------------------------- Synapse (inside container)
def run_synapse():
    import hashlib, hmac, urllib.request, urllib.error, urllib.parse, yaml, os

    BASE = "http://localhost:8008"
    cfg = yaml.safe_load(open("/data/homeserver.yaml"))
    STATE = "/data/sons_of_israel_state.json"
    state = json.load(open(STATE)) if os.path.exists(STATE) else {"rooms": {}}

    def call(method, path, token=None, body=None, ok=(200,)):
        import time
        for _ in range(10):
            code, data = _call(method, path, token, body, ok + (429,))
            if code != 429:
                return code, data
            wait = data.get("retry_after_ms", 5000) / 1000 + 1
            print(f"  rate limited on {path.split('?')[0]}, waiting {wait:.0f}s", flush=True)
            time.sleep(wait)
        raise SystemExit(f"{method} {path}: still rate limited")

    def _call(method, path, token, body, ok):
        req = urllib.request.Request(path if path.startswith("http") else BASE + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              **({"Authorization": f"Bearer {token}"} if token else {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            data = json.loads(e.read() or b"{}")
            if e.code not in ok:
                raise SystemExit(f"{method} {path} -> {e.code} {data}")
            return e.code, data

    # MAS mode: tokens issued by `mas-cli manage issue-compatibility-token` (see scripts/seed_mas.sh)
    TOKENS = "/data/mas_tokens.json"
    mas_tokens = json.load(open(TOKENS)) if os.path.exists(TOKENS) else None

    # 1. Server admin = @akadmin (maps to Authentik akadmin on SSO login via allow_existing_users)
    admin = mas_tokens["admin"] if mas_tokens else state.get("admin_token")
    if admin and not mas_tokens:
        code, _ = call("GET", "/_matrix/client/v3/account/whoami", admin, ok=(200, 401))
        if code != 200:
            admin = None
    if not admin:
        secret = cfg["registration_shared_secret"]
        nonce = call("GET", "/_synapse/admin/v1/register")[1]["nonce"]
        user, pw = "akadmin", os.urandom(24).hex()
        mac = hmac.new(secret.encode(), digestmod=hashlib.sha1)
        mac.update(b"\x00".join([nonce.encode(), user.encode(), pw.encode(), b"admin"]))
        code, r = call("POST", "/_synapse/admin/v1/register",
                       body={"nonce": nonce, "username": user, "password": pw, "admin": True,
                             "mac": mac.hexdigest()}, ok=(200, 400))
        if code != 200:
            raise SystemExit(f"could not register akadmin (and no saved token): {r}")
        admin = r["access_token"]
        state["admin_token"] = admin
        print("registered @akadmin:home.arpa as server admin")

    def save():
        with open(STATE, "w") as f:
            json.dump(state, f, indent=1)
        os.chmod(STATE, 0o600)
    save()

    people = build_people()

    # 2. Accounts (no password: login is SSO-only via Authentik). Under MAS, MAS creates them.
    for p in people:
        if mas_tokens:
            call("GET", f"/_synapse/admin/v2/users/{urllib.parse.quote(p['mxid'])}", admin)
        else:
            call("PUT", f"/_synapse/admin/v2/users/{urllib.parse.quote(p['mxid'])}", admin,
                 body={"displayname": p["display"]}, ok=(200, 201))
    print(f"accounts ensured: {len(people)}")
    # Exempt the seeded accounts from rate limits so bulk room setup doesn't hit 429s.
    for p in people:
        call("POST", f"/_synapse/admin/v1/users/{urllib.parse.quote(p['mxid'])}/override_ratelimit",
             admin, body={"messages_per_second": 0, "burst_count": 0})

    tokens = {}
    def token_for(p):
        if p["mxid"] not in tokens and mas_tokens:
            if p["mxid"] not in mas_tokens:
                raise SystemExit(f"no MAS token for {p['mxid']} in {TOKENS}")
            tokens[p["mxid"]] = mas_tokens[p["mxid"]]
        if p["mxid"] not in tokens:
            tokens[p["mxid"]] = call("POST", f"/_synapse/admin/v1/users/{urllib.parse.quote(p['mxid'])}/login",
                                     admin, body={})[1]["access_token"]
        return tokens[p["mxid"]]

    jacob = next(p for p in people if p["name"] == "Jacob")
    jt = token_for(jacob)

    # 2b. Delete rooms we created earlier that are no longer in ROOMS (e.g. the old Levi room)
    for key in [k for k in state["rooms"] if k not in ROOMS]:
        rid = state["rooms"][key]
        code, r = call("DELETE", f"/_synapse/admin/v2/rooms/{urllib.parse.quote(rid)}", admin,
                       body={"purge": True, "block": False}, ok=(200, 404))
        print(f"deleting old room {key} ({rid}): {code} {r}")
        del state["rooms"][key]
        save()

    # 3. Rooms, created by Jacob (creator => highest power). Private, invite-only.
    for key, title in ROOMS.items():
        rid = state["rooms"].get(key)
        if rid:
            code, _ = call("GET", f"/_synapse/admin/v1/rooms/{urllib.parse.quote(rid)}", admin, ok=(200, 404))
            if code == 404:
                rid = None
        if not rid:
            topic = TOPICS.get(key, f"Descendants of {title}. Genesis 46:8-27.")
            _, r = call("POST", "/_matrix/client/v3/createRoom", jt, body={
                "name": f"Tribe of {title}",
                "topic": topic,
                "room_alias_name": key,
                "preset": "private_chat",
                "visibility": "private",
                # Jacob is the creator: PL 100 on room v<=11, "creator" (above 100) on v12+.
                # Everyone may start/join Element Call calls (see scripts/allow_calls.py).
                "power_level_content_override": {"events": {
                    "org.matrix.msc3401.call": 0, "org.matrix.msc3401.call.member": 0,
                    "m.call.member": 0, "m.rtc.member": 0, "org.matrix.msc4075.rtc.notification": 0}},
            }, ok=(200, 400))
            if "room_id" not in r:  # alias already taken (rerun after state loss)
                alias = urllib.parse.quote(f"#{key}:{SERVER}")
                r = call("GET", f"/_matrix/client/v3/directory/room/{alias}", jt)[1]
            rid = r["room_id"]
            state["rooms"][key] = rid
            save()
            print(f"room {key}: {rid}")

    # 4. Invite + join members
    joined = 0
    for p in people:
        if p is jacob:
            continue
        for key in rooms_of(p):
            rid = state["rooms"][key]
            members = call("GET", f"/_synapse/admin/v1/rooms/{urllib.parse.quote(rid)}/members", admin)[1]["members"]
            if p["mxid"] in members:
                continue
            call("POST", f"/_matrix/client/v3/rooms/{urllib.parse.quote(rid)}/invite", jt,
                 body={"user_id": p["mxid"]}, ok=(200, 403))  # 403 = already invited
            call("POST", f"/_matrix/client/v3/rooms/{urllib.parse.quote(rid)}/join", token_for(p), body={})
            joined += 1
    print(f"new memberships: {joined}")

    # 5. Drop the temporary per-user tokens (keep admin's)
    # Under MAS the legacy logout endpoint is served by MAS's compatibility layer, not Synapse.
    logout = ("http://mas:8080" if mas_tokens else "") + "/_matrix/client/v3/logout"
    for mxid, t in tokens.items():
        call("POST", logout, t, body={})

    # 6. Summary
    for key, rid in state["rooms"].items():
        m = call("GET", f"/_synapse/admin/v1/rooms/{urllib.parse.quote(rid)}/members", admin)[1]["members"]
        info = call("GET", f"/_synapse/admin/v1/rooms/{urllib.parse.quote(rid)}", admin)[1]
        st = call("GET", f"/_synapse/admin/v1/rooms/{urllib.parse.quote(rid)}/state", admin)[1]["state"]
        pls = next(e["content"] for e in st if e["type"] == "m.room.power_levels")
        role = pls.get("users", {}).get(jacob["mxid"], "creator" if info["creator"] == jacob["mxid"] else "?")
        print(f"  #{key}:{SERVER}  v{info['version']}  members={len(m):2d}  "
              f"creator={info['creator']}  jacob={role}  users_pl={pls.get('users')}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "blueprint":
        write_blueprint(sys.argv[2])
    elif mode == "synapse":
        run_synapse()
    elif mode == "list":
        for p in build_people():
            print(p["gen"], p["mxid"].ljust(28), p["display"].ljust(28), ",".join(rooms_of(p)))
    elif mode == "pending":
        # Host side, for seed_mas.sh: localparts that still have to join a room.
        # argv[2] = state file; stdin = "user_id<TAB>room_id" lines of current joins.
        rooms = json.load(open(sys.argv[2])).get("rooms", {})
        joined = {tuple(l.rstrip("\n").split("\t")) for l in sys.stdin if "\t" in l}
        for p in build_people():
            if any(k not in rooms or (p["mxid"], rooms[k]) not in joined for k in rooms_of(p)):
                print(p["localpart"])
    else:
        sys.exit(__doc__)
