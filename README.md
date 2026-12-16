# aiohttp proxy environment for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Home Assistant releases](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/home-assistant.yml/badge.svg)](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/home-assistant.yml)
[![Validate](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/validate.yml/badge.svg)](https://github.com/diaznet/ha-aiohttp-proxy-env/actions/workflows/validate.yml)
<!-- ha-marketplace:exclude-end -->

Makes Home Assistant's shared HTTP client follow the standard proxy environment
variables (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`), so that integrations using
it reach the internet through your proxy.

## Why

Most integrations make their requests with Home Assistant's shared aiohttp
session (`async_get_clientsession`). aiohttp only reads the proxy variables when
a session is created with `trust_env=True`, and Home Assistant does not do that
([home-assistant/core#93692](https://github.com/home-assistant/core/pull/93692)
was not merged). So with the variables set, some integrations use the proxy
(those built on `requests` or `httpx`, such as Flightradar24) and others
(MeteoSwiss, HACS and many more) connect directly and fail.

## What it does

- Turns on `trust_env` for the shared sessions that already exist when it
  loads, and for any created afterwards.
- Makes `NO_PROXY` understand IP ranges such as `10.0.0.0/8`, which Python
  ignores, so that local devices reached by IP address are not sent to the
  proxy. Loopback addresses are always reached directly.

Host names and domains in `NO_PROXY` (`localhost`, `.example.com`) work as
usual.

## Installation

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=diaznet&repository=ha-aiohttp-proxy-env&category=integration)

Install it from the **Marketplace**: select the badge above, or go to
**Settings** > **Marketplace** > **Add from link** and enter
`diaznet/ha-aiohttp-proxy-env`. Or copy `custom_components/aiohttp_proxy_env`
into the `custom_components` folder of your Home Assistant configuration, and
restart.

Then:
<!-- ha-marketplace:exclude-end -->

1. Set the proxy variables in the environment of the Home Assistant process,
   for example in Docker Compose, and restart Home Assistant so that it sees
   them:

   ```yaml
   environment:
     HTTP_PROXY: http://proxy.example.com:3128
     HTTPS_PROXY: http://proxy.example.com:3128
     NO_PROXY: localhost,.example.com,.local,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
   ```

2. Add the integration: **Settings** > **Devices & services** > **Add
   integration** > **aiohttp proxy environment**.

   [![Add the integration to your Home Assistant.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=aiohttp_proxy_env)

   The dialog shows the proxy variables Home Assistant sees; confirm. It takes
   effect at once, and at every start after that. There is nothing to fill
   in, and it can be added once.

To stop using the proxy, delete or disable the integration: that undoes it at
once, without a restart.

### Upgrading from 1.0.0

1.0.0 was set up with `aiohttp_proxy_env:` in `configuration.yaml`. From
1.1.0 that line is refused, and a repair says so: remove it, and add the
integration as above. Until then, the proxy is not used.

## Before you enable it

- **Everything not in `NO_PROXY` now goes to the proxy**, local devices
  included, for every integration using the shared session. List your local
  networks, `.local` (mDNS names) and the names of other containers.
- Requests made during startup, before this integration loads, connect
  directly.
- Integrations that create their own aiohttp session are not affected.
  Those using `requests` or `httpx` already follow the variables.
- With `trust_env`, aiohttp also reads credentials from `~/.netrc` if there is
  one.
- Only plain `http://` proxy addresses are used; aiohttp skips `https://`
  proxy addresses from the environment.

## Caveats

This is a workaround, not a supported feature: it changes Home Assistant and
aiohttp internals (`homeassistant.helpers.aiohttp_client` and
`aiohttp.helpers.proxy_bypass`). A Home Assistant update could make it stop
working; the likely result is requests connecting directly again.

## Compatibility

Requires Home Assistant 2026.12.2 or later.

Every new Home Assistant release, stable and beta, is tested automatically in
its official container image: requests are checked to go through the proxy or
directly as `NO_PROXY` says. When a release breaks the integration, an issue
labelled
[`ha-compatibility`](https://github.com/diaznet/ha-aiohttp-proxy-env/issues?q=label%3Aha-compatibility)
is opened, usually before the release reaches the stable channel.

To run the same tests locally (Docker or Podman):

```sh
sh tests/run.sh ghcr.io/home-assistant/home-assistant:stable
```

## License

MIT, see [LICENSE](LICENSE).
