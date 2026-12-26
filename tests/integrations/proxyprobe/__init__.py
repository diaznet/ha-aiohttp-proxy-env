"""Makes requests with the shared session and records which way each went.

PROBE_TARGETS (name=url,...) are the requests; the results are written as
JSON to PROBE_RESULTS, with the routes of each phase.  PROBE_MODE:

- baseline: only the requests.
- flow: checks the UI catalog, then adds aiohttp_proxy_env through its config
  flow after a submission the form must refuse, then tries to add it again.
- startup: the entry is loaded already.  After the requests, unloads and
  reloads it, then changes its options: a proxy of its own with credentials,
  then NO_PROXY `*`, then back to the environment; the requests are made again
  after each.
"""

import asyncio
import json
import os
from typing import Any

import aiohttp
from homeassistant.const import __version__
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration_descriptions

DOMAIN = "aiohttp_proxy_env"
OWN_PROXY = "http://user:secret@127.0.0.1:3129"
# Which fake proxy refused a CONNECT (see fake_servers.py).
CONNECT_REFUSED = {403: "proxy", 407: "proxy2"}


async def _route(session: aiohttp.ClientSession, url: str) -> str:
    """proxy, proxy2 [credentials], direct, or what went wrong."""
    try:
        async with asyncio.timeout(3):
            if url.startswith("ws"):
                async with session.ws_connect(url):
                    return "answer: a WebSocket"
            async with session.get(url) as response:
                body = (await response.text()).strip()
    except aiohttp.ClientHttpProxyError as exc:
        return CONNECT_REFUSED.get(exc.status, f"error: proxy status {exc.status}")
    except aiohttp.WSServerHandshakeError as exc:
        # A fake server answered the handshake with a plain response.
        name = exc.headers.get("X-Fake") if exc.headers else None
        return name or f"error: handshake {exc.status}"
    except Exception as exc:  # noqa: BLE001
        return f"error: {type(exc).__name__}"
    return (
        body
        if body.split(" ")[0] in ("proxy", "proxy2", "direct")
        else (f"answer: {body[:50]}")
    )


async def _routes(
    session: aiohttp.ClientSession, targets: dict[str, str]
) -> dict[str, str]:
    return {name: await _route(session, url) for name, url in targets.items()}


async def _add_from_ui(hass: HomeAssistant) -> dict[str, Any]:
    # Starting a flow by domain bypasses the catalog used by Add integration.
    descriptions = await async_get_integration_descriptions(hass)
    listing = descriptions["custom"]["integration"].get(DOMAIN, {})
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": "user"})
    refused = await flow.async_configure(
        form["flow_id"], {"proxy": "https://proxy.test:3128", "no_proxy": "10.0.0.0/33"}
    )
    created = await flow.async_configure(form["flow_id"], {})
    second = await flow.async_init(DOMAIN, context={"source": "user"})
    return {
        "listed": listing.get("config_flow", False),
        "form": form["type"],
        "placeholders": form.get("description_placeholders"),
        "errors": refused.get("errors"),
        "created": created["type"],
        "second": second.get("reason", second["type"]),
    }


async def _set_options(hass: HomeAssistant, options: dict[str, str]) -> str:
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    form = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(form["flow_id"], options)
    await hass.async_block_till_done()  # the reload
    return str(result["type"])


async def _startup(
    hass: HomeAssistant,
    session: aiohttp.ClientSession,
    targets: dict[str, str],
    results: dict[str, Any],
) -> None:
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    life: dict[str, Any] = {"loaded_at_startup": entry.state.value}
    await hass.config_entries.async_unload(entry.entry_id)
    life["after_unload"] = {"trust_env": session.trust_env}
    results["routes"]["after_unload"] = await _routes(session, targets)
    await hass.config_entries.async_setup(entry.entry_id)
    life["after_reload"] = {"trust_env": session.trust_env}
    results["routes"]["after_reload"] = await _routes(session, targets)

    life["options_saved"] = await _set_options(
        hass, {"proxy": OWN_PROXY, "no_proxy": ""}
    )
    results["routes"]["own_proxy"] = await _routes(session, targets)
    from custom_components.aiohttp_proxy_env.diagnostics import (  # noqa: PLC0415
        async_get_config_entry_diagnostics,
    )

    results["diagnostics"] = await async_get_config_entry_diagnostics(
        hass, hass.config_entries.async_entries(DOMAIN)[0]
    )
    await _set_options(hass, {"proxy": OWN_PROXY, "no_proxy": "*"})
    results["routes"]["no_proxy_all"] = await _routes(session, targets)
    await _set_options(hass, {"proxy": "", "no_proxy": ""})
    results["routes"]["options_cleared"] = await _routes(session, targets)
    results["lifecycle"] = life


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
    try:
        if mode == "flow":
            results["flow"] = await _add_from_ui(hass)
        results["trust_env"] = session.trust_env
        results["routes"] = {"main": await _routes(session, targets)}
        if mode == "startup":
            await _startup(hass, session, targets, results)
    except Exception as exc:  # noqa: BLE001
        results["probe_error"] = f"{type(exc).__name__}: {exc}"
    with open(os.environ["PROBE_RESULTS"], "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, default=str)
    return True
