# aiohttp proxy environment for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Home Assistant releases](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/home-assistant.yml/badge.svg)](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/home-assistant.yml)
[![Validate](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/validate.yml/badge.svg)](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/validate.yml)
<!-- ha-marketplace:exclude-end -->

Sends the requests of Home Assistant's shared HTTP client through a proxy, so
that the many integrations using it reach the internet where a proxy is the
only way out. The proxy is set in the integration, or taken from the standard
environment variables (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`).

## Why

Most integrations make their requests with Home Assistant's shared aiohttp
session (`async_get_clientsession`). aiohttp only uses a proxy when a session
is created with `trust_env=True`, and Home Assistant does not do that
([home-assistant/core#93692](https://github.com/home-assistant/core/pull/93692)
was not merged). So with the variables set, some integrations use the proxy
(those built on `requests` or `httpx`, such as Flightradar24) and others
(MeteoSwiss and many more) connect directly and fail.

## What it does

- Turns on `trust_env` for the shared sessions that already exist when it
  loads, and for any created afterwards.
- Takes the proxy and `NO_PROXY` from its settings, each falling back to its
  environment variable when left empty.
- Sends WebSockets (`ws://`, `wss://`) through the proxy too, which aiohttp
  does not do with `HTTP_PROXY` and `HTTPS_PROXY` alone.
- Makes `NO_PROXY` understand IP ranges such as `10.0.0.0/8` and
  `2001:db8::/32`, which Python ignores, so that local devices reached by IP
  address are not sent to the proxy. Loopback addresses are always reached
  directly. Host names, domains (`.example.com`) and `*` work as usual.

## Installation

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=diaznet&repository=ha-aiohttp-proxy-env&category=integration)

Install it from the **Marketplace**: select the badge above, or go to
**Settings** > **Marketplace** > **Add from link** and enter
`diaznet/ha-aiohttp-proxy-env`.

For a **manual install**, copy the entire `custom_components/aiohttp_proxy_env`
folder into `custom_components` in your Home Assistant configuration directory.
In Home Assistant Container, the manifest should be at
`/config/custom_components/aiohttp_proxy_env/manifest.json` inside the container.
Restart Home Assistant, then add the integration below. The custom integration
warning at startup means Home Assistant found the files, not that the proxy is
enabled.

Then:
<!-- ha-marketplace:exclude-end -->

1. Add the integration: **Settings** > **Devices & services** > **Add
   integration** > **aiohttp proxy environment**.

   [![Add the integration to your Home Assistant.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=aiohttp_proxy_env)

2. Fill in what your installation needs (below), and submit. It takes effect
   at once, and at every start after that.

To change the settings later: the integration's **Configure** button. To stop
using the proxy: delete or disable the integration, which undoes it at once,
without a restart.

### Home Assistant OS and Supervised

The environment of Home Assistant cannot be changed there, so enter the
settings in the integration:

- **Proxy**: like `http://proxy.example.com:3128`, with `user:password@`
  before the host if the proxy needs it.
- **Reach directly (NO_PROXY)**: what must not go through the proxy, comma
  separated: your local networks, `.local` and the names of add-ons and
  devices, like `localhost,.local,192.168.0.0/16`.

### Home Assistant Container and Core

Either enter the settings in the integration as above, or set the variables in
the environment of the Home Assistant process, restart, and leave the fields
empty. For example with Docker Compose:

```yaml
environment:
  HTTP_PROXY: http://proxy.example.com:3128
  HTTPS_PROXY: http://proxy.example.com:3128
  NO_PROXY: localhost,.example.com,.local,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
```

The setup dialog shows the variables Home Assistant sees, so a missing one
shows before you submit. Each field left empty falls back to its variable:
you can, for example, set the proxy in the environment and `NO_PROXY` in the
integration. The variables also reach the integrations that use `requests` or
`httpx`; the settings of the integration do not.

### Upgrading from 1.0.0

1.0.0 was set up with `aiohttp_proxy_env:` in `configuration.yaml`. From
1.1.0 that line is refused, and a repair says so: remove it, and add the
integration as above. Until then, the proxy is not used.

## Before you enable it

- **Everything not in `NO_PROXY` goes to the proxy**, local devices included,
  for every integration using the shared session. List your local networks,
  `.local` (mDNS names) and the names of other containers.
- Only proxies reached over plain HTTP (`http://...`) are supported; HTTPS
  sites still work through them, encrypted end to end.

## What it does not cover

This integration cannot enforce a website allowlist. If Home Assistant must
only reach approved sites, enforce the allowlist on the proxy and use network
rules to block direct internet access from Home Assistant.

- Requests made during startup, before this integration loads, connect
  directly.
- Integrations that create their own aiohttp session are not affected, nor
  are sessions created by `async_create_clientsession` before this
  integration loads.
- Integrations using `requests` or `httpx` follow the environment variables by
  themselves, with their own rules for `NO_PROXY` (IP ranges may not work
  there), and ignore the integration's settings.
- With `trust_env`, aiohttp also reads credentials from `~/.netrc` if there is
  one.

## Troubleshooting

- **Diagnostics**: Settings > Devices & services > aiohttp proxy environment >
  ⋮ > **Download diagnostics** shows the settings and variables in use (with
  passwords hidden) and whether the shared sessions use them.
- **Debug logs** show, for each request, whether its host went directly (and
  why) or to the proxy. Add to `configuration.yaml` and restart:

  ```yaml
  logger:
    logs:
      custom_components.aiohttp_proxy_env: debug
  ```

Report problems with the
[bug report form](https://github.com/diaznet/ha-aiohttp-proxy-env/issues/new/choose).

## Caveats

This is a workaround, not a supported feature: it changes Home Assistant and
aiohttp internals (`homeassistant.helpers.aiohttp_client`, and
`getproxies` and `proxy_bypass` in `aiohttp.helpers`). A Home Assistant update
could make it stop working; the likely result is requests connecting directly
again.

## Compatibility

Requires Home Assistant 2026.12.2 or later.

Every new Home Assistant release, stable and beta, is tested automatically in
its official container image: the tests check that the UI catalog lists the
integration, add it through its config flow, load it at startup, unload and
reload it, and change its settings. They check whether requests go through the
proxy or directly as configured. When a release breaks the integration,
an issue labelled
[`ha-compatibility`](https://github.com/diaznet/ha-aiohttp-proxy-env/issues?q=label%3Aha-compatibility)
is opened, usually before the release reaches the stable channel.

To run the same tests locally (Docker or Podman):

```sh
sh tests/run.sh ghcr.io/home-assistant/home-assistant:stable
sh tests/lint.sh
```

## License

MIT, see [LICENSE](LICENSE).
