"""Compare the probe's results with what each scenario expects.

Usage: check.py baseline|patched results.json
Exits 1 on any mismatch.
"""

import json
import sys

# Reached directly in both scenarios: if these fail, the test setup is broken.
DIRECT = {
    "ip_in_no_proxy_range": "direct",
    "name_in_no_proxy_domain": "direct",
    "name_in_no_proxy": "direct",
    "loopback": "direct",
}
EXPECTED = {
    "patched": {
        **DIRECT,
        "external_http": "proxy",
        "external_https": "proxy",
        "ip_not_in_no_proxy": "proxy",
    },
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


def main() -> int:
    scenario, path = sys.argv[1], sys.argv[2]
    results = json.load(open(path, encoding="utf-8"))
    routes = results["routes"]
    failed = 0
    for name, expected in EXPECTED[scenario].items():
        actual = routes.get(name, "missing")
        ok = actual != "proxy" if expected == "not proxy" else actual == expected
        print(f"  {'ok  ' if ok else 'FAIL'} {name:26} expected {expected:10} got {actual}")
        failed += not ok
    problems = []
    if results["early_trust_env"] is not False:
        problems.append("the session created early should start without trust_env")
    if not results["same_session"]:
        problems.append("the probe should get the session created early")
    if results["trust_env"] is not (scenario == "patched"):
        problems.append(f"trust_env is {results['trust_env']} on the shared session")
    for problem in problems:
        print(f"  FAIL {problem}")
    problems += ["route"] * failed
    print(
        f"{scenario}: {'passed' if not problems else 'FAILED'}"
        f" (Home Assistant {results['home_assistant']}, aiohttp {results['aiohttp']})"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
