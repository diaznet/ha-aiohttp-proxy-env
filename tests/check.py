"""Compare the probe's results with what each mode and phase expects.

Usage: check.py results.json   (the mode is in the results)
Exits 1 on any mismatch.

An expected route is matched exactly, except "not proxy": anything that did
not reach a proxy (a direct server, or no answer at all).
"""

import json
import sys
from typing import Any

NOT_PROXY = "not proxy"

# Reached directly however the proxy is set: if these fail, the setup is broken.
LOCAL = {
    "ip_in_no_proxy_range": "direct",
    "name_in_no_proxy_domain": "direct",
    "name_in_no_proxy": "direct",
    "loopback": "direct",
}
REMOTE = (
    "external_http",
    "external_https",
    "ws_external",
    "wss_external",
    "ip_not_in_no_proxy",
    "ipv6_not_in_no_proxy",
)
# Without the integration nothing goes to a proxy.  If this fails, Home
# Assistant may now follow the proxy variables itself, which makes this
# integration unnecessary.
UNPROXIED = {**LOCAL, **dict.fromkeys(REMOTE, NOT_PROXY), "ipv6_in_no_proxy": NOT_PROXY}
# Through the proxy of the environment, and NO_PROXY of the environment.
ENVIRONMENT = {**UNPROXIED, **dict.fromkeys(REMOTE, "proxy")}
# Through the proxy of the options, which needs credentials.
OWN_PROXY = {
    **UNPROXIED,
    "external_http": "proxy2 user:secret",
    "external_https": "proxy2",
    "ws_external": "proxy2",
    "wss_external": "proxy2",
    "ip_not_in_no_proxy": "proxy2 user:secret",
    "ipv6_not_in_no_proxy": "proxy2 user:secret",
}
PHASES = {
    "baseline": {"main": UNPROXIED},
    "flow": {"main": ENVIRONMENT},
    "startup": {
        "main": ENVIRONMENT,
        "after_unload": UNPROXIED,
        "after_reload": ENVIRONMENT,
        "own_proxy": OWN_PROXY,
        # NO_PROXY `*`: every host directly.
        "no_proxy_all": UNPROXIED,
        "options_cleared": ENVIRONMENT,
    },
}


class Check:
    def __init__(self) -> None:
        self.failed = 0

    def __call__(self, what: str, actual: Any, expected: Any) -> None:
        if expected == NOT_PROXY:
            ok = not str(actual).startswith("proxy")
        else:
            ok = actual == expected
        mark = "ok  " if ok else "FAIL"
        print(f"  {mark} {what:40} expected {expected!s:20} got {actual}")
        self.failed += not ok


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as file:
        results = json.load(file)
    mode = results["mode"]
    check = Check()
    check("probe ran without error", results.get("probe_error"), None)
    for phase, expected_routes in PHASES[mode].items():
        routes = results.get("routes", {}).get(phase, {})
        for name, expected in expected_routes.items():
            check(f"{phase}: {name}", routes.get(name, "missing"), expected)
    check("early session started without proxy", results["early_trust_env"], False)
    check("probe got the early session", results["same_session"], True)
    check(
        "trust_env on the shared session", results.get("trust_env"), mode != "baseline"
    )
    if mode == "flow":
        flow = results.get("flow", {})
        check("Add integration lists the config flow", flow.get("listed"), True)
        check("flow shows a form", flow.get("form"), "form")
        placeholders = flow.get("placeholders") or {}
        check(
            "form shows HTTP_PROXY",
            placeholders.get("http_proxy"),
            "http://127.0.0.1:3128",
        )
        check(
            "form refuses bad values",
            flow.get("errors"),
            {"proxy": "invalid_proxy", "no_proxy": "invalid_no_proxy"},
        )
        check("flow creates the entry", flow.get("created"), "create_entry")
        check("second flow is refused", flow.get("second"), "single_instance_allowed")
    if mode == "startup":
        life = results.get("lifecycle", {})
        check("entry loaded at startup", life.get("loaded_at_startup"), "loaded")
        check(
            "after unload: trust_env",
            life.get("after_unload", {}).get("trust_env"),
            False,
        )
        check(
            "after reload: trust_env",
            life.get("after_reload", {}).get("trust_env"),
            True,
        )
        check("options saved", life.get("options_saved"), "create_entry")
        diagnostics = results.get("diagnostics", {})
        check("diagnostics: applied", diagnostics.get("applied"), True)
        check(
            "diagnostics: proxy from the options",
            diagnostics.get("in_use", {}).get("proxy_source"),
            "options",
        )
        check(
            "diagnostics: password hidden", "secret" in json.dumps(diagnostics), False
        )
    print(
        f"{mode}: {'passed' if not check.failed else 'FAILED'}"
        f" (Home Assistant {results['home_assistant']}, aiohttp {results['aiohttp']})"
    )
    return 1 if check.failed else 0


if __name__ == "__main__":
    sys.exit(main())
