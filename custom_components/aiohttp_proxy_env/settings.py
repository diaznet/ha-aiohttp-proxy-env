"""Which proxy to use, and which hosts to reach directly.

Each setting comes from the integration's options when filled in there, and
otherwise from the environment variables, so that the proxy can be set both
where the environment can be changed (Home Assistant Container and Core) and
where it cannot (Home Assistant OS and Supervised).
"""

from __future__ import annotations

import contextlib
import ipaddress
import logging
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from yarl import URL

from .const import CONF_NO_PROXY, CONF_PROXY

_LOGGER = logging.getLogger(__name__)

type Network = ipaddress.IPv4Network | ipaddress.IPv6Network

# proxy_bypass_environment() is undocumented, so typeshed leaves it out; it is
# what proxy_bypass() uses on Linux, given the NO_PROXY to match.
_urllib: Any = urllib.request

# The schemes aiohttp asks a proxy for.
SCHEMES = ("http", "https", "ws", "wss")


def environment() -> dict[str, str]:
    """The proxy environment variables, by scheme, and "no" for NO_PROXY.

    As urllib reads them: any letter case, the lower-case variable winning.
    """
    return urllib.request.getproxies_environment()


@lru_cache
def networks(no_proxy: str) -> tuple[Network, ...]:
    """The IP ranges and addresses in a NO_PROXY value."""
    found = []
    for entry in no_proxy.split(","):
        # A host name or domain is not a network: left to urllib.
        with contextlib.suppress(ValueError):
            found.append(ipaddress.ip_network(entry.strip(), strict=False))
    return tuple(found)


def mask(url: str | None) -> str | None:
    """A proxy URL with any user name and password hidden."""
    if not url:
        return url
    try:
        parsed = URL(url)
    except ValueError:
        return "(not a valid URL)"
    if parsed.user is None and parsed.password is None:
        return url
    return str(parsed.with_user("***").with_password("***"))


@dataclass(frozen=True)
class Settings:
    """The integration's options; None or empty means the environment's."""

    proxy: str | None = None
    no_proxy: str | None = None

    @classmethod
    def from_options(cls, options: dict[str, str]) -> Settings:
        return cls(
            proxy=options.get(CONF_PROXY) or None,
            no_proxy=options.get(CONF_NO_PROXY) or None,
        )

    def proxies(self) -> dict[str, str]:
        """The proxy of each scheme, as urllib.request.getproxies() returns.

        WebSockets go through the HTTP(S) proxy, unless WS_PROXY or WSS_PROXY
        name another: aiohttp looks the proxy up by the scheme of the URL, so
        without these a ws:// or wss:// connection would not use any.
        """
        env = environment()
        if self.proxy:
            proxies = dict.fromkeys(SCHEMES, self.proxy)
        else:
            proxies = {s: env[s] for s in SCHEMES if s in env}
            if "http" in proxies:
                proxies.setdefault("ws", proxies["http"])
            if "https" in proxies:
                proxies.setdefault("wss", proxies["https"])
        no_proxy = self.effective_no_proxy()
        if no_proxy:
            proxies["no"] = no_proxy
        return proxies

    def effective_no_proxy(self) -> str:
        return self.no_proxy or environment().get("no", "")

    def bypass(self, host: str) -> bool:
        """Whether a host is reached directly rather than through the proxy.

        Loopback addresses always are.  IP addresses are also matched against
        the ranges in NO_PROXY (like 10.0.0.0/8), which urllib ignores; names
        and domains, and `*` for every host, are matched as urllib does.
        """
        no_proxy = self.effective_no_proxy()
        try:
            address = ipaddress.ip_address(host.strip("[]"))
        except ValueError:
            pass
        else:
            if address.is_loopback:
                _LOGGER.debug("%s: direct, loopback", host)
                return True
            if any(address in network for network in networks(no_proxy)):
                _LOGGER.debug("%s: direct, in an IP range of NO_PROXY", host)
                return True
        if no_proxy and _urllib.proxy_bypass_environment(host, {"no": no_proxy}):
            _LOGGER.debug("%s: direct, in NO_PROXY", host)
            return True
        _LOGGER.debug("%s: not in NO_PROXY, through the proxy if one is set", host)
        return False


def validate(proxy: str, no_proxy: str) -> dict[str, str]:
    """Errors in what was entered in the form, by field."""
    errors = {}
    if proxy:
        try:
            url = URL(proxy)
        except ValueError:
            url = None
        # aiohttp uses only http:// proxies (it skips https:// ones).
        if url is None or url.scheme != "http" or not url.host:
            errors[CONF_PROXY] = "invalid_proxy"
    for entry in (e.strip() for e in no_proxy.split(",")):
        if "/" in entry:
            try:
                ipaddress.ip_network(entry, strict=False)
            except ValueError:
                errors[CONF_NO_PROXY] = "invalid_no_proxy"
    return errors
