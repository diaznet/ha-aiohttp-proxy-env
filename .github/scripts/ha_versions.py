"""Print `versions=<JSON list>` for $GITHUB_OUTPUT: the Home Assistant versions
to test.

The versions in $REQUESTED (comma-separated) if set; otherwise the latest
stable release and, while one is newer, the latest beta (release candidate),
from PyPI.
"""

import json
import os
import re
import urllib.request

PYPI = "https://pypi.org/pypi/homeassistant/json"
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:b(\d+))?")


def key(version: str) -> tuple[int, int, int, float]:
    match = VERSION.fullmatch(version)
    assert match
    year, month, patch, beta = match.groups()
    # A beta comes before the release it leads to.
    return int(year), int(month), int(patch), float(beta) if beta else float("inf")


def latest() -> list[str]:
    with urllib.request.urlopen(PYPI, timeout=30) as response:
        releases = json.load(response)["releases"]
    published = [
        version
        for version, files in releases.items()
        if VERSION.fullmatch(version) and files and not all(f["yanked"] for f in files)
    ]
    stable = max((v for v in published if "b" not in v), key=key)
    beta = max((v for v in published if "b" in v), key=key)
    return [stable, beta] if key(beta) > key(stable) else [stable]


requested = os.environ.get("REQUESTED", "").strip()
versions = [v.strip() for v in requested.split(",") if v.strip()] or latest()
print(f"versions={json.dumps(versions)}")
