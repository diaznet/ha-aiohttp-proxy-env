"""Make Home Assistant's aiohttp sessions use a proxy.

Home Assistant creates its shared aiohttp sessions without trust_env, so
HTTP_PROXY, HTTPS_PROXY and NO_PROXY are ignored by every integration that
uses async_get_clientsession().  This turns trust_env on for those sessions,
and has aiohttp take the proxy and NO_PROXY from settings.Settings: the
integration's options, or the environment variables.  NO_PROXY also accepts
IP ranges (10.0.0.0/8), which Python's urllib ignores.

Set up from the UI, once.  Removing or disabling the entry undoes it.

Unsupported: relies on Home Assistant and aiohttp internals.
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import aiohttp.helpers
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .settings import Settings, mask

# A leftover `aiohttp_proxy_env:` in configuration.yaml raises a repair that
# leads to adding the integration from the UI.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LOGGER = logging.getLogger(__name__)

# The names replaced are aiohttp's private imports of urllib's functions, so
# they are typed as nothing.
_helpers: Any = aiohttp.helpers


class Patch:
    """The changes to aiohttp and Home Assistant, and how to undo them.

    aiohttp.helpers.get_env_proxy_for_url, which aiohttp calls for each
    request of a session with trust_env, looks up urllib's getproxies() and
    proxy_bypass() through the aiohttp.helpers module; those two are replaced.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._getproxies = _helpers.getproxies
        self._bypass = _helpers.proxy_bypass
        self._create = aiohttp_client._async_create_clientsession

    @property
    def applied(self) -> bool:
        return bool(_helpers.getproxies == self.settings.proxies)

    def apply(self, hass: HomeAssistant) -> int:
        """Patch; returns how many existing sessions were changed."""
        _helpers.getproxies = self.settings.proxies
        _helpers.proxy_bypass = self.settings.bypass
        original_create = self._create

        def create(*args: Any, **kwargs: Any) -> aiohttp.ClientSession:
            kwargs.setdefault("trust_env", True)
            session: aiohttp.ClientSession = original_create(*args, **kwargs)
            return session

        aiohttp_client._async_create_clientsession = create
        # The shared sessions are created before custom integrations load, and
        # aiohttp reads this flag on every request.
        return self._set_trust_env(hass, True)

    def undo(self, hass: HomeAssistant) -> None:
        _helpers.getproxies = self._getproxies
        _helpers.proxy_bypass = self._bypass
        aiohttp_client._async_create_clientsession = self._create
        # Home Assistant never creates them with trust_env.
        self._set_trust_env(hass, False)

    @staticmethod
    def _set_trust_env(hass: HomeAssistant, value: bool) -> int:
        sessions = hass.data.get(aiohttp_client.DATA_CLIENTSESSION, {})
        for session in sessions.values():
            session._trust_env = value
        return len(sessions)


type ProxyEnvConfigEntry = ConfigEntry[Patch]


async def async_setup_entry(hass: HomeAssistant, entry: ProxyEnvConfigEntry) -> bool:
    settings = Settings.from_options(dict(entry.options))
    patch = Patch(settings)
    count = patch.apply(hass)
    entry.runtime_data = patch
    proxies = settings.proxies()
    _LOGGER.info(
        "Proxy enabled for %d existing aiohttp session(s): %s, NO_PROXY %s",
        count,
        mask(proxies.get("https") or proxies.get("http")) or "no proxy set",
        settings.effective_no_proxy() or "empty",
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ProxyEnvConfigEntry) -> bool:
    entry.runtime_data.undo(hass)
    _LOGGER.info("Proxy no longer used by aiohttp sessions")
    return True
