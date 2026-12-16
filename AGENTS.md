# aiohttp_proxy_env

A Home Assistant custom integration (YAML-only, no config flow, no entities)
that makes the shared aiohttp sessions follow `HTTP_PROXY` / `HTTPS_PROXY` /
`NO_PROXY`. All the code is in `custom_components/aiohttp_proxy_env/__init__.py`.
`README.md` is the user documentation; keep it in step with behaviour changes.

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

`_patch()` is idempotent (flag on the `aiohttp_client` module) because Home
Assistant can set an integration up again without reimporting it.

## Testing

There are no automated tests yet. Verify changes by starting a real Home
Assistant in the official image; a bare `HomeAssistant()` object in a script
fails before any session exists (it needs the `network` component and the
integration loader).

- Image: `ghcr.io/home-assistant/home-assistant:stable`, with
  `--entrypoint sh` and `python -m homeassistant -c /cfg` under `timeout`.
- Network: `--network host`. `none` breaks session creation (zeroconf needs an
  interface); the local Podman machine is rootful, so `pasta` is refused and
  the default bridge fails on nftables.
- Set the proxy to `http://proxy.invalid:3128`: a request that went to the
  proxy fails with `Cannot connect to host proxy.invalid:3128`, so the log
  shows where each request went without touching a real proxy.
- Add a throwaway probe integration (`after_dependencies:
  ["aiohttp_proxy_env"]`) whose `async_setup` makes requests with
  `async_get_clientsession(hass)` and logs each result, and compare runs
  with and without `aiohttp_proxy_env:` in `configuration.yaml`.
- Cover the existing-session path: a second throwaway integration that calls
  `async_get_clientsession` first, listed in the test copy's
  `"dependencies"`, so the session exists before this integration's setup.

Record the tested Home Assistant / aiohttp / Python versions in `README.md`.

## Releasing

Repository: https://github.com/diaznet/ha-aiohttp-proxy-env (MIT). For a
release, bump `version` in `manifest.json` and tag the commit with the same
version; HACS offers tagged releases to users.
