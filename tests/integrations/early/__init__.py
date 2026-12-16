"""Creates the shared session before aiohttp_proxy_env is set up.

In a real install, core integrations do this; the test makes it certain.
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

DATA = "early_session"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    session = async_get_clientsession(hass)
    hass.data[DATA] = (id(session), session.trust_env)
    return True
