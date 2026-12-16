"""Make Home Assistant's aiohttp sessions use the proxy environment variables.

Home Assistant creates its shared aiohttp sessions without trust_env, so
HTTP_PROXY, HTTPS_PROXY and NO_PROXY are ignored by every integration that
uses async_get_clientsession().  This turns trust_env on for those sessions,
and teaches NO_PROXY IP ranges (10.0.0.0/8), which Python's urllib ignores,
so that local devices reached by IP address are not sent to the proxy.

Unsupported: relies on Home Assistant and aiohttp internals.
"""

from __future__ import annotations

import ipaddress
import logging
import os
from functools import lru_cache
from typing import Any

import aiohttp.helpers
from homeassistant.core import HomeAssistant
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

DOMAIN = "aiohttp_proxy_env"
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)

_LOGGER = logging.getLogger(__name__)

type Network = ipaddress.IPv4Network | ipaddress.IPv6Network


def _no_proxy() -> str:
    # As urllib: the lower-case variable wins.
    return os.environ.get("no_proxy") or os.environ.get("NO_PROXY") or ""


@lru_cache
def _networks(no_proxy: str) -> tuple[Network, ...]:
    """The IP ranges and addresses in NO_PROXY."""
    networks = []
    for entry in no_proxy.split(","):
        try:
            networks.append(ipaddress.ip_network(entry.strip(), strict=False))
        except ValueError:
            pass  # a host name or domain, left to urllib
    return tuple(networks)


def bypass(host: str, original: Any) -> bool:
    """Whether a host is reached directly rather than through the proxy."""
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        pass
    else:
        if address.is_loopback or any(
            address in network for network in _networks(_no_proxy())
        ):
            return True
    return bool(original(host))


def _patch() -> None:
    """Patch aiohttp and Home Assistant, once."""
    if getattr(aiohttp_client, "_proxy_env_patched", False):
        return
    original_bypass = aiohttp.helpers.proxy_bypass
    aiohttp.helpers.proxy_bypass = lambda host: bypass(host, original_bypass)

    original_create = aiohttp_client._async_create_clientsession

    def create(*args: Any, **kwargs: Any) -> aiohttp.ClientSession:
        kwargs.setdefault("trust_env", True)
        return original_create(*args, **kwargs)

    aiohttp_client._async_create_clientsession = create
    aiohttp_client._proxy_env_patched = True


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    _patch()
    # The shared sessions are created before custom integrations load, and
    # aiohttp reads this flag on every request.
    sessions = hass.data.get(aiohttp_client.DATA_CLIENTSESSION, {})
    for session in sessions.values():
        session._trust_env = True
    _LOGGER.info(
        "Proxy environment variables enabled for %d existing aiohttp session(s)",
        len(sessions),
    )
    return True
