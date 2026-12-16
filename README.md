# aiohttp proxy environment for Home Assistant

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

1. Copy `custom_components/aiohttp_proxy_env` into the `custom_components`
   folder of your Home Assistant configuration, or add
   `https://github.com/diaznet/ha-aiohttp-proxy-env` to HACS as a custom
   repository of type *Integration*.
2. Add to `configuration.yaml`:

   ```yaml
   aiohttp_proxy_env:
   ```

3. Set the proxy variables in the environment of the Home Assistant process,
   for example in Docker Compose:

   ```yaml
   environment:
     HTTP_PROXY: http://proxy.example.com:3128
     HTTPS_PROXY: http://proxy.example.com:3128
     NO_PROXY: localhost,.example.com,.local,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
   ```

4. Restart Home Assistant. The log shows, at info level:
   `Proxy environment variables enabled for N existing aiohttp session(s)`.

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
working; the likely result is requests connecting directly again. To undo it,
remove the line from `configuration.yaml` and restart.

Tested with Home Assistant 2026.12.2 (aiohttp 3.14.5, Python 3.14).

## License

MIT, see [LICENSE](LICENSE).
