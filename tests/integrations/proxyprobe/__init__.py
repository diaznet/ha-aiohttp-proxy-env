"""Makes requests with the shared session and records which way each went.

PROBE_TARGETS (name=url,...) are the requests; the results are written as
JSON to PROBE_RESULTS.  PROBE_MODE:

- baseline: only the requests.
- flow: first adds aiohttp_proxy_env through its config flow, as from the UI,
  and tries to add it a second time.
- startup: the entry is loaded already; after the requests, unloads it and
  sets it up again, checking a request after each.
"""

import json
import os
from typing import Any

import aiohttp
from homeassistant.const import __version__
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

DOMAIN = "aiohttp_proxy_env"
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


async def _add_from_ui(hass: HomeAssistant) -> dict[str, Any]:
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": "user"})
    created = await flow.async_configure(form["flow_id"], {})
    second = await flow.async_init(DOMAIN, context={"source": "user"})
    return {
        "form": form["type"],
        "placeholders": form.get("description_placeholders"),
        "created": created["type"],
        "second": second.get("reason", second["type"]),
    }


async def _unload_and_reload(
    hass: HomeAssistant, session: aiohttp.ClientSession, url: str
) -> dict[str, Any]:
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    result: dict[str, Any] = {"loaded_at_startup": entry.state.value}
    await hass.config_entries.async_unload(entry.entry_id)
    result["after_unload"] = {
        "trust_env": session.trust_env,
        "route": await _route(session, url),
    }
    await hass.config_entries.async_setup(entry.entry_id)
    result["after_reload"] = {
        "trust_env": session.trust_env,
        "route": await _route(session, url),
    }
    return result


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    mode = os.environ["PROBE_MODE"]
    session = async_get_clientsession(hass)
    early = hass.data.get("early_session")
    targets = dict(
        item.split("=", 1) for item in os.environ["PROBE_TARGETS"].split(",")
    )
    results: dict[str, Any] = {
        "mode": mode,
        "home_assistant": __version__,
        "aiohttp": aiohttp.__version__,
        "early_trust_env": early[1] if early else None,
        "same_session": early is not None and early[0] == id(session),
    }
    if mode == "flow":
        results["flow"] = await _add_from_ui(hass)
    results["trust_env"] = session.trust_env
    results["routes"] = {
        name: await _route(session, url) for name, url in targets.items()
    }
    if mode == "startup":
        results["lifecycle"] = await _unload_and_reload(
            hass, session, targets["external_http"]
        )
    with open(os.environ["PROBE_RESULTS"], "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2)
    return True
