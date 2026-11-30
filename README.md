# matrix-sso

A local Matrix stack in Docker Compose. Login goes through Authentik, it works with Element X, and video calls run through Element Call.
Everything is served on `*.home.arpa` behind Caddy with a self-signed local CA.

| URL | Service |
|---|---|
| https://chat.home.arpa | Element Web |
| https://matrix.home.arpa | Synapse (server name `home.arpa`, users are `@name:home.arpa`) |
| https://home.arpa | Matrix Authentication Service (MAS), the OIDC login used by Element X and Element Web; also serves `.well-known/matrix/*` |
| https://auth.home.arpa | Authentik, the identity provider behind MAS |
| `matrix.home.arpa/livekit/{sfu,jwt}` | LiveKit SFU + `lk-jwt-service`, the Element Call backend |
| https://mail.home.arpa | mailcow (optional, separate Compose project; see [Mail](#mail-mailcow)) |

## How it fits together

```
browser / Element X ──► Caddy (443, local CA) ──► Element Web
                                         ├──► Synapse ◄──► MAS ──► Authentik (upstream OIDC)
                                         └──► lk-jwt-service ──► LiveKit (ICE: 7881/tcp, 7882/udp)
```

- **Login:** Synapse hands authentication to MAS (`matrix_authentication_service` in `homeserver.yaml`).
  MAS has password login turned off and sends everyone to Authentik.
  The Authentik username becomes the Matrix localpart. `on_conflict: add` links an Authentik user to an existing Matrix account with the same name.
- **Authentik setup** is declarative, in [`blueprints/`](blueprints): the OAuth2 provider/application, plus the demo users.
- **Hostnames:** Caddy has Docker network aliases for every `*.home.arpa` name, so containers reach each other through the same URLs a browser uses.
  MAS and lk-jwt-service trust the local CA through a mounted CA bundle, and Synapse through `SSL_CERT_FILE`.
- **Calls:** Element Call needs `matrix_rtc` transports and `.well-known` `rtc_foci`, plus delayed events (`max_event_delay_duration`) and MSC3266/MSC4222.
  Call membership events have to be at power level 0 for everyone to join; see [`scripts/allow_calls.py`](scripts/allow_calls.py).

## Demo data

[`scripts/sons_of_israel.py`](scripts/sons_of_israel.py) creates Jacob and his male descendants down to his great-great-grandsons, where scripture names them (NRSVUE spellings; Genesis 46, Exodus 6, Numbers 26, 1 Chronicles 2, 7, 23).
That's 112 accounts, in 12 tribe rooms (one per son of Jacob), plus `#israel`, which everyone is in. All rooms are created by `@jacob`.
`python3 scripts/sons_of_israel.py list` shows the list.
With MAS enabled, apply it with [`scripts/seed_mas.sh`](scripts/seed_mas.sh) (rerunnable). That script registers accounts in MAS and runs the Synapse part with MAS compatibility tokens, because Synapse's admin login endpoint isn't available under MAS.

## Mail (mailcow)

[mailcow](https://mailcow.email) runs as its own Compose project (default `~/mailcow-dockerized`). Its nginx listens on `127.0.0.1:8880` only, and Caddy serves it as `mail.home.arpa` (via `host.docker.internal`).
Mail is local only: the mail domain is `home.arpa`, with no public DNS and no Let's Encrypt. ClamAV is off to save memory.

- **Login:** mailcow's generic OIDC points at Authentik ([`blueprints/mailcow.yaml`](blueprints/mailcow.yaml)).
  The demo users have no email in Authentik, so the provider's email claim is `<username>@home.arpa`, the same localpart as the Matrix ID.
  mailcow creates the mailbox on first login from its `Default` template.
- **Reaching Authentik:** mailcow's PHP container gets `auth.home.arpa` → `host-gateway` and a CA bundle that includes Caddy's root, in a `docker-compose.override.yml`.
  Rerun the script if Caddy's CA changes.
- **Setup:** add `MAILCOW_OIDC_SECRET` to `.env`, recreate `authentik-server`/`authentik-worker` (they read `.env`), then run [`scripts/mailcow_setup.sh`](scripts/mailcow_setup.sh).
  The script writes a random admin password to `.admin-password` in the mailcow directory. The admin login is `/admin`.
- mailcow needs about 3 GiB of RAM on top of this stack, so give Docker Desktop's VM at least 6–8 GiB.

## What is *not* in this repo

Secrets and generated state are gitignored (see [`.gitignore`](.gitignore), which is an allowlist):

- `.env`: all passwords and keys (template: [`.env.example`](.env.example))
- `synapse/`: `homeserver.yaml` (DB password, secrets), the signing key, the media store
- `mas/config.yaml`: MAS signing keys and secrets (generate with `mas-cli config generate --synapse-config homeserver.yaml`, then set `http.public_base`, `database`, `matrix`, `passwords.enabled: false` and `upstream_oauth2`; see the MAS docs)
- `livekit/livekit.yaml` (template: [`livekit/livekit.yaml.example`](livekit/livekit.yaml.example))
- `caddy/data`: Caddy's local CA, *including its private key*

So this is a reference setup rather than a one-command installer.
Setting it up from scratch means generating `.env`, a Synapse config (`synapse generate`, then Postgres + the MAS/RTC blocks described above), and a MAS config.

## Client setup

- Map `home.arpa`, `chat.home.arpa`, `matrix.home.arpa`, `auth.home.arpa` (and `mail.home.arpa` if you use mailcow) to the host in your hosts file or DNS.
- Trust Caddy's root CA: `caddy/data/caddy/pki/authorities/local/root.crt`.
  - **Windows:** `certutil -user -addstore Root root.crt`
  - **Firefox:** Firefox keeps its own store; add the CA with NSS `certutil -A -t "C,," -d sql:<profile>` or through the Firefox settings.
- `./check.sh` probes every endpoint.
