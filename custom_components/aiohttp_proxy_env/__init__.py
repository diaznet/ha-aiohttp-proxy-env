"""Make Home Assistant's aiohttp sessions use the proxy environment variables.

Home Assistant creates its shared aiohttp sessions without trust_env, so
HTTP_PROXY, HTTPS_PROXY and NO_PROXY are ignored by every integration that
uses async_get_clientsession().  This turns trust_env on for those sessions,
and teaches NO_PROXY IP ranges (10.0.0.0/8), which Python's urllib ignores,
so that local devices reached by IP address are not sent to the proxy.

Set up from the UI, once.  Removing or disabling the entry undoes it.

Unsupported: relies on Home Assistant and aiohttp internals.
"""

from __future__ import annotations

import ipaddress
import logging
import os
from collections.abc import Callable
from functools import lru_cache
from typing import Any

import aiohttp.helpers
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN

# A leftover `aiohttp_proxy_env:` in configuration.yaml raises a repair that
# leads to adding the integration from the UI.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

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


def bypass(host: str, original: Callable[[str], Any]) -> bool:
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


class _Patch:
    """The changes to aiohttp and Home Assistant, and how to undo them."""

    def __init__(self) -> None:
        self._bypass = aiohttp.helpers.proxy_bypass
        self._create = aiohttp_client._async_create_clientsession

    def apply(self, hass: HomeAssistant) -> int:
        """Patch; returns how many existing sessions were changed."""
        original_bypass, original_create = self._bypass, self._create
        aiohttp.helpers.proxy_bypass = lambda host: bypass(host, original_bypass)

        def create(*args: Any, **kwargs: Any) -> aiohttp.ClientSession:
            kwargs.setdefault("trust_env", True)
            return original_create(*args, **kwargs)

        aiohttp_client._async_create_clientsession = create
        # The shared sessions are created before custom integrations load, and
        # aiohttp reads this flag on every request.
        return self._set_trust_env(hass, True)

    def undo(self, hass: HomeAssistant) -> None:
        aiohttp.helpers.proxy_bypass = self._bypass
        aiohttp_client._async_create_clientsession = self._create
        self._set_trust_env(hass, False)

    @staticmethod
    def _set_trust_env(hass: HomeAssistant, value: bool) -> int:
        sessions = hass.data.get(aiohttp_client.DATA_CLIENTSESSION, {})
        for session in sessions.values():
            session._trust_env = value
        return len(sessions)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry[_Patch]) -> bool:
    patch = _Patch()
    count = patch.apply(hass)
    entry.runtime_data = patch
    _LOGGER.info(
        "Proxy environment variables enabled for %d existing aiohttp session(s)",
        count,
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry[_Patch]) -> bool:
    entry.runtime_data.undo(hass)
    _LOGGER.info("Proxy environment variables no longer used by aiohttp sessions")
    return True
