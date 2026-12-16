"""Diagnostics: what the integration sees and does, credentials hidden.

Home Assistant adds its own version and the integration's to the download.
"""

from __future__ import annotations

import os
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers import aiohttp_client

from . import ProxyEnvConfigEntry
from .const import CONF_NO_PROXY, CONF_PROXY
from .settings import SCHEMES, mask

VARIABLES = (
    "http_proxy",
    "https_proxy",
    "ws_proxy",
    "wss_proxy",
    "all_proxy",
    "no_proxy",
)


def _variable(name: str) -> str | None:
    value = os.environ.get(name) or os.environ.get(name.upper())
    return value if name == "no_proxy" else mask(value)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ProxyEnvConfigEntry
) -> dict[str, Any]:
    patch = entry.runtime_data
    settings = patch.settings
    proxies = settings.proxies()
    sessions = hass.data.get(aiohttp_client.DATA_CLIENTSESSION, {})
    return {
        "aiohttp": aiohttp.__version__,
        "applied": patch.applied,
        "options": {
            CONF_PROXY: mask(entry.options.get(CONF_PROXY)) or None,
            CONF_NO_PROXY: entry.options.get(CONF_NO_PROXY) or None,
        },
        "environment": {name.upper(): _variable(name) for name in VARIABLES},
        "in_use": {
            "proxy_source": "options" if settings.proxy else "environment",
            "no_proxy_source": "options" if settings.no_proxy else "environment",
            "proxies": {s: mask(proxies[s]) for s in SCHEMES if s in proxies},
            "no_proxy": settings.effective_no_proxy(),
        },
        "shared_sessions": [
            {"trust_env": session.trust_env} for session in sessions.values()
        ],
    }
