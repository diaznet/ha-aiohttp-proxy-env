"""Compare the probe's results with what each mode expects.

Usage: check.py results.json   (the mode is in the results)
Exits 1 on any mismatch.
"""

import json
import sys
from typing import Any

# Reached directly in every mode: if these fail, the test setup is broken.
DIRECT = {
    "ip_in_no_proxy_range": "direct",
    "name_in_no_proxy_domain": "direct",
    "name_in_no_proxy": "direct",
    "loopback": "direct",
}
PATCHED = {
    **DIRECT,
    "external_http": "proxy",
    "external_https": "proxy",
    "ip_not_in_no_proxy": "proxy",
}
ROUTES = {
    "flow": PATCHED,
    "startup": PATCHED,
    # Without the integration nothing goes to the proxy.  If this fails,
    # Home Assistant may now follow the proxy variables itself, which makes
    # this integration unnecessary.
    "baseline": {
        **DIRECT,
        "external_http": "not proxy",
        "external_https": "not proxy",
        "ip_not_in_no_proxy": "not proxy",
    },
}


class Check:
    def __init__(self) -> None:
        self.failed = 0

    def __call__(self, what: str, actual: Any, expected: Any) -> None:
        ok = actual != "proxy" if expected == "not proxy" else actual == expected
        print(f"  {'ok  ' if ok else 'FAIL'} {what:34} expected {expected!s:12} got {actual}")
        self.failed += not ok


def main() -> int:
    results = json.load(open(sys.argv[1], encoding="utf-8"))
    mode = results["mode"]
    check = Check()
    for name, expected in ROUTES[mode].items():
        check(name, results["routes"].get(name, "missing"), expected)
    check("early session started without proxy", results["early_trust_env"], False)
    check("probe got the early session", results["same_session"], True)
    check("trust_env on the shared session", results["trust_env"], mode != "baseline")
    if mode == "flow":
        flow = results["flow"]
        check("flow shows a form", flow["form"], "form")
        check("form shows HTTP_PROXY", flow["placeholders"]["http_proxy"], "http://127.0.0.1:3128")
        check("flow creates the entry", flow["created"], "create_entry")
        check("second flow is refused", flow["second"], "single_instance_allowed")
    if mode == "startup":
        life = results["lifecycle"]
        check("entry loaded at startup", life["loaded_at_startup"], "loaded")
        check("after unload: trust_env", life["after_unload"]["trust_env"], False)
        check("after unload: external_http", life["after_unload"]["route"], "not proxy")
        check("after reload: trust_env", life["after_reload"]["trust_env"], True)
        check("after reload: external_http", life["after_reload"]["route"], "proxy")
    print(
        f"{mode}: {'passed' if not check.failed else 'FAILED'}"
        f" (Home Assistant {results['home_assistant']}, aiohttp {results['aiohttp']})"
    )
    return 1 if check.failed else 0


if __name__ == "__main__":
    sys.exit(main())
