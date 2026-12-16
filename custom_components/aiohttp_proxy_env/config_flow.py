"""Set up aiohttp_proxy_env from the UI: one confirmation, nothing to fill in.

The settings are the proxy environment variables; the form shows what Home
Assistant sees of them, so that a variable missing from its environment is
noticed before confirming.  A single entry is allowed (single_config_entry in
the manifest).
"""

from __future__ import annotations

import os
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from yarl import URL

from .const import DOMAIN

NOT_SET = "(not set)"


def _variable(name: str) -> str | None:
    # As urllib: the lower-case variable wins.
    return os.environ.get(name.lower()) or os.environ.get(name.upper())


def _proxy(name: str) -> str:
    """A proxy variable, without any user name or password in it."""
    value = _variable(name)
    if not value:
        return NOT_SET
    try:
        return str(URL(value).with_user(None))
    except ValueError:
        return "(not a valid URL)"


class ProxyEnvConfigFlow(ConfigFlow, domain=DOMAIN):
    """Confirm, showing the proxy variables Home Assistant sees."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Proxy environment", data={})
        return self.async_show_form(
            step_id="user",
            description_placeholders={
                "http_proxy": _proxy("http_proxy"),
                "https_proxy": _proxy("https_proxy"),
                "no_proxy": _variable("no_proxy") or NOT_SET,
            },
        )
