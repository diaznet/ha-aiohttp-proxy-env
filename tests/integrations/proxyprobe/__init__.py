"""Makes requests with the shared session and records which way each went.

The targets come from the PROBE_TARGETS environment variable (name=url,...);
the results are written as JSON to PROBE_RESULTS.
"""

import json
import os

import aiohttp
from homeassistant.const import __version__
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

TIMEOUT = aiohttp.ClientTimeout(total=3)


async def _route(session: aiohttp.ClientSession, url: str) -> str:
    """proxy, direct, or what went wrong."""
    try:
        async with session.get(url, timeout=TIMEOUT) as response:
            body = (await response.text()).strip()
    except aiohttp.ClientHttpProxyError:
        return "proxy"  # the fake proxy refuses CONNECT
    except Exception as exc:  # noqa: BLE001
        return f"error: {type(exc).__name__}"
    return body if body in ("proxy", "direct") else f"answer: {body[:50]}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    session = async_get_clientsession(hass)
    early = hass.data.get("early_session")
    targets = dict(
        item.split("=", 1) for item in os.environ["PROBE_TARGETS"].split(",")
    )
    results = {
        "home_assistant": __version__,
        "aiohttp": aiohttp.__version__,
        "early_trust_env": early[1] if early else None,
        "same_session": early is not None and early[0] == id(session),
        "trust_env": session.trust_env,
        "routes": {name: await _route(session, url) for name, url in targets.items()},
    }
    with open(os.environ["PROBE_RESULTS"], "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2)
    return True
