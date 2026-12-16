# aiohttp_proxy_env

A Home Assistant custom integration (no entities) that makes the shared
aiohttp sessions follow `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`. The patch is
in `custom_components/aiohttp_proxy_env/__init__.py`; `config_flow.py` is a
single confirmation step showing the variables Home Assistant sees (with
`single_config_entry`, so one entry at most). `README.md` is the user
documentation; keep it in step with behaviour changes.

The config entry is the switch: `async_setup_entry` applies the patch and
`async_unload_entry` undoes it (`_Patch` keeps the originals), so deleting or
disabling the integration takes effect without a restart. YAML setup was
dropped in 1.1.0: `CONFIG_SCHEMA = config_entry_only_config_schema` turns a
leftover `aiohttp_proxy_env:` line into a repair.

## How it works, and the internals it relies on

It monkeypatches; each patch depends on an internal that can change:

- `homeassistant.helpers.aiohttp_client._async_create_clientsession` is wrapped
  to pass `trust_env=True` to `aiohttp.ClientSession`. Covers sessions created
  after setup.
- `hass.data[aiohttp_client.DATA_CLIENTSESSION]` holds the shared sessions,
  which core integrations create before custom ones load. Their private
  `_trust_env` is set to `True`; this works because aiohttp reads it on every
  request (`ClientSession._request` in `aiohttp/client.py`), not only at
  construction. Without this step the integration does nothing in a real
  install.
- `aiohttp.helpers.proxy_bypass` (imported there from `urllib.request`, looked
  up by `get_env_proxy_for_url` on each request) is replaced by `bypass()`,
  which adds IP ranges and loopback before falling back to urllib. urllib
  only matches names and domain suffixes, so without this a `10.0.0.0/8`
  entry is ignored and local devices reached by IP go to the proxy.
- `NO_PROXY` is read on each call, lower-case variable first, as urllib does.

Undoing sets `_trust_env` back to `False` on every shared session: Home
Assistant never creates them with `trust_env`, so `False` is their original
state.

## Testing

`sh tests/run.sh [image]` starts a real Home Assistant in its official image
and checks which way each probe request went, in two scenarios:

- `baseline`: without the integration.
- `patched`: two starts on one configuration. `flow` adds the integration
  through its config flow, as the UI does, and checks a second one is
  refused; `startup` loads the saved entry at boot, then unloads and reloads
  it, checking a request after each.

Every change must keep all of it passing; a change to behaviour gets a target
in `tests/in_container.sh` or a step in the probe, and an expectation in
`tests/check.py`. Prove a new check can fail by breaking the code on purpose
in a scratch copy.

How the harness works, so you can extend it without rediscovering it:

- Nothing leaves the container. `tests/fake_servers.py` is the proxy (answers
  "proxy", refuses CONNECT with 403) and a direct server (answers "direct");
  external names like `example.test` resolve nowhere, so only the proxy can
  answer them.
- The container's own IP stands for a local device; `/etc/hosts` maps the
  test names to it, and `NO_PROXY` holds its /24.
- `tests/integrations/early` creates the shared session first (the patched
  run makes `aiohttp_proxy_env` depend on it), as core integrations do in a
  real install; `proxyprobe` makes the requests and writes JSON results.
- A bare `HomeAssistant()` in a script cannot stand in for this: creating a
  session needs the `network` component and the integration loader.
- Locally the Podman machine is rootful: pass `DOCKER=podman
  DOCKER_NETWORK=host`. The default bridge fails on nftables there, `pasta`
  is refused, and `none` breaks session creation (zeroconf needs an
  interface). On GitHub's runners the default bridge works.

## CI

- `.github/workflows/home-assistant.yml` runs the tests against the latest
  stable and, while newer, the latest beta (`.github/scripts/ha_versions.py`,
  from PyPI). Scheduled runs skip a version already passed with the same
  `custom_components/` and `tests/` (an `actions/cache` entry), open one issue
  per failing version labelled `ha-compatibility`, and close it once it passes
  (`.github/scripts/report.sh`). A release on PyPI whose image is not
  published yet is skipped with a warning, not failed.
- `.github/workflows/validate.yml` runs hassfest and the HACS action, which
  the Marketplace catalog requires to pass with nothing ignored.
- Dependabot (`.github/dependabot.yml`) opens a weekly pull request updating
  the versioned actions; both workflows run on it.

## Releasing

Repository: https://github.com/diaznet/ha-aiohttp-proxy-env (MIT, public).
The Marketplace (Home Assistant 2026.11+) and HACS share one catalog and
`hacs.json`, and install from GitHub releases:

1. Bump `version` in `manifest.json`.
2. Push, and wait for both workflows to pass.
3. Publish a full GitHub release (not only a tag) named and tagged `vX.Y.Z`,
   matching the manifest version.

`homeassistant` in `hacs.json` is the minimum version, chosen by the owner
(2026.12.2), also named in the README; code may use anything that version
has. Check specific versions by running the workflow by hand with `versions`
and `report` off, so failures open no issues.

Catalog rules that constrain changes: the integration is `integration_type:
system`, so hassfest refuses `categories`; `brand/icon.png` (256 px) and
`icon@2x.png` (512 px) are required; only the first folder in
`custom_components/` is installed, so test integrations stay in `tests/`.
