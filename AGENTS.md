# aiohttp_proxy_env

A Home Assistant custom integration (no entities) that sends the requests of
the shared aiohttp sessions through a proxy, taken from its options or from
`HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`. `README.md` is the user
documentation; keep it in step with behaviour changes.

## Code

In `custom_components/aiohttp_proxy_env/`:

- `settings.py`: `Settings`, the rules. Each option (`proxy`, `no_proxy`)
  falls back to its environment variable when empty. `proxies()` gives the
  proxy per scheme (WebSockets fall back to the HTTP(S) proxy: aiohttp looks
  proxies up by URL scheme, so without this `ws://`/`wss://` go direct);
  `bypass()` adds loopback and IP ranges to urllib's NO_PROXY matching, and
  logs each decision at debug level.
- `__init__.py`: `Patch`. The config entry is the switch: `async_setup_entry`
  applies, `async_unload_entry` undoes, so removing, disabling or
  reconfiguring (options flow with reload) takes effect without a restart.
  YAML setup was dropped in 1.1.0: `config_entry_only_config_schema` turns a
  leftover `aiohttp_proxy_env:` line into a repair.
- `config_flow.py`: one form, the two optional fields, also the options flow;
  `single_config_entry` allows one entry. Schemas use `probatio`, which
  replaced voluptuous in Home Assistant core.
- `diagnostics.py`: settings, variables and what is in use, passwords hidden.

## The internals it relies on

Each can change with a Home Assistant or aiohttp release:

- `homeassistant.helpers.aiohttp_client._async_create_clientsession` is wrapped
  to pass `trust_env=True`. Covers sessions created after setup.
- `hass.data[aiohttp_client.DATA_CLIENTSESSION]` holds the shared sessions,
  which core integrations create before custom ones load. Their private
  `_trust_env` is set; aiohttp reads it on every request, not only at
  construction. Without this the integration does nothing in a real install.
  Undo sets it back to `False`, which Home Assistant always creates them with.
- `aiohttp.helpers.getproxies` and `aiohttp.helpers.proxy_bypass`: aiohttp's
  imports of urllib's functions, looked up by `get_env_proxy_for_url` on each
  request of a session with `trust_env`. Replacing those two, rather than the
  whole lookup, keeps aiohttp's own handling of credentials, `https://`
  proxies and `.netrc`. Both are private, so they are reached through an
  `Any`-typed alias, as is urllib's undocumented `proxy_bypass_environment`.

## Testing

`sh tests/run.sh [image]` starts a real Home Assistant in its official image
and checks which way each probe request went:

- `baseline`: without the integration.
- `patched`: two starts on one configuration. `flow` checks the UI catalog,
  verifies the form rejects invalid settings, adds the integration and
  checks a second entry is refused. `startup` loads the saved entry at boot,
  unloads and reloads it, then sets options (own proxy with credentials,
  NO_PROXY `*`, back to the environment) and checks diagnostics.

Every change must keep all of it passing: a change to behaviour gets a target
in `tests/in_container.sh` or a phase in the probe, and expectations in
`tests/check.py`. Prove a new check can fail by breaking the code on purpose
in a scratch copy. `sh tests/lint.sh [image]` runs ruff and strict mypy
against Home Assistant's types (config in `pyproject.toml`).

How the harness works, so you can extend it without rediscovering it:

- Nothing leaves the container. `tests/fake_servers.py` has the environment's
  proxy (answers "proxy", refuses CONNECT with 403), the options' proxy
  (answers "proxy2" and the credentials it got, refuses CONNECT with 407) and
  a direct server; each names itself in `X-Fake`, which a failed WebSocket
  handshake still shows. External names like `example.test` resolve nowhere,
  so only a proxy can answer them; IPv6 targets are never connected to.
- The container's own IP stands for a local device; `/etc/hosts` maps the
  test names to it, and `NO_PROXY` holds its /24.
- `tests/integrations/early` creates the shared session first (the patched
  run makes `aiohttp_proxy_env` depend on it), as core integrations do in a
  real install; `proxyprobe` drives everything and writes JSON results.
- A bare `HomeAssistant()` in a script cannot stand in for this: creating a
  session needs the `network` component and the integration loader.
- Locally the Podman machine is rootful: pass `DOCKER=podman
  DOCKER_NETWORK=host`. The default bridge fails on nftables there, `pasta`
  is refused, and `none` breaks session creation (zeroconf needs an
  interface). On GitHub's runners the default bridge works.

## CI

- `home-assistant.yml` runs the tests against the latest stable and, while
  newer, the latest beta (`.github/scripts/ha_versions.py`, from PyPI).
  Scheduled runs skip a version already passed with the same
  `custom_components/` and `tests/` (an `actions/cache` entry), open one issue
  per failing version labelled `ha-compatibility`, and close it once it passes
  (`.github/scripts/report.sh`). An image not published yet is skipped, not
  failed. `All versions passed` sums the matrix up under a fixed name.
- `validate.yml`: hassfest and the HACS action (the catalog requires both, with
  nothing ignored), and `Lint` against the minimum version.
- `release.yml`: a published release whose tag is not `v` + the manifest
  version is turned back into a draft.
- Branch protection on `main` requires `hassfest`, `HACS`, `Lint` and `All
  versions passed`; the owner can push directly (admins are not enforced).
- Dependabot (`.github/dependabot.yml`) updates the versioned actions weekly.

## Releasing

Repository: https://github.com/diaznet/ha-aiohttp-proxy-env (MIT, public).
The Marketplace (Home Assistant 2026.11+) and HACS share one catalog and
`hacs.json`, and install from GitHub releases:

1. Bump `version` in `manifest.json`.
2. Push, and wait for all checks to pass.
3. Publish a full GitHub release (not only a tag) tagged `vX.Y.Z`, matching
   the manifest version.

`homeassistant` in `hacs.json` is the minimum version, chosen by the owner
(2026.12.2), also named in the README and used by `Lint`; code may use
anything that version has. Check specific versions by running the release
tests by hand with `versions` and `report` off, so failures open no issues.

Keep `integration_type: service`: Home Assistant omits `system` integrations
from the catalog used by Add integration and the setup link, even when a
config flow can be started directly by domain.

Catalog rules that constrain changes: translation strings may not
contain URLs (use description placeholders); `brand/icon.png` (256 px) and
`icon@2x.png` (512 px) are required; only the first folder in
`custom_components/` is installed, so test integrations stay in `tests/`.
