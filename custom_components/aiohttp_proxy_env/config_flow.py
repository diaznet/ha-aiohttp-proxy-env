"""Set up aiohttp_proxy_env from the UI, and change its settings later.

Two optional fields, the proxy and NO_PROXY; each left empty falls back to its
environment variable.  The form shows what Home Assistant sees of those, so
that a variable missing from its environment is noticed.  A single entry is
allowed (single_config_entry in the manifest).
"""

from __future__ import annotations

from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback

from .const import CONF_NO_PROXY, CONF_PROXY, DOMAIN
from .settings import environment, mask, validate

NOT_SET = "-"


def _schema(values: dict[str, Any]) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Optional(
                field, description={"suggested_value": values.get(field, "")}
            ): str
            for field in (CONF_PROXY, CONF_NO_PROXY)
        }
    )


def _placeholders() -> dict[str, str]:
    env = environment()
    return {
        # Translations may not contain URLs: hassfest wants them as placeholders.
        "example_proxy": "http://proxy.example.com:3128",
        "http_proxy": mask(env.get("http")) or NOT_SET,
        "https_proxy": mask(env.get("https")) or NOT_SET,
        "no_proxy": env.get("no") or NOT_SET,
    }


def _clean(user_input: dict[str, Any]) -> dict[str, str]:
    return {f: (user_input.get(f) or "").strip() for f in (CONF_PROXY, CONF_NO_PROXY)}


class ProxyEnvConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the integration, with or without settings of its own."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ProxyEnvOptionsFlow:
        return ProxyEnvOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            options = _clean(user_input)
            errors = validate(options[CONF_PROXY], options[CONF_NO_PROXY])
            if not errors:
                return self.async_create_entry(title="Proxy", data={}, options=options)
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}),
            errors=errors,
            description_placeholders=_placeholders(),
        )


class ProxyEnvOptionsFlow(OptionsFlowWithReload):
    """Change the settings; the entry is reloaded with them."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            options = _clean(user_input)
            errors = validate(options[CONF_PROXY], options[CONF_NO_PROXY])
            if not errors:
                return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(user_input or dict(self.config_entry.options)),
            errors=errors,
            description_placeholders=_placeholders(),
        )
