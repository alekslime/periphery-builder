#!/usr/bin/env python3
"""Checks that every student tool can really be installed.

Needs apt with Ubuntu 26.04 sources, and internet for the Snap store and links.
Usage: python3 tests/check_tools.py [tools.json]
"""
import json
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DEFAULT = Path(__file__).parent.parent / "overlay/usr/share/periphery-welcome/tools.json"
AGENT = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}


def check_apt(names):
    out = subprocess.run(["apt-cache", "policy", *names], capture_output=True, text=True, check=True,
                         env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"}).stdout
    found, name = set(), ""
    for line in out.splitlines():
        if line and not line.startswith(" "):
            name = line.rstrip(":")
        elif "Candidate:" in line and "(none)" not in line:
            found.add(name)
    return [f"apt package missing: {n}" for n in names if n not in found]


def check_snap(tool):
    request = urllib.request.Request(
        f"https://api.snapcraft.io/v2/snaps/info/{tool['snap']}?fields=confinement,channel-map",
        headers={**AGENT, "Snap-Device-Series": "16"})
    try:
        channels = json.load(urllib.request.urlopen(request, timeout=30))["channel-map"]
    except OSError as e:
        return [f"snap {tool['snap']}: {e}"]
    track, risk = tool.get("channel", "latest/stable").split("/")
    for c in channels:
        ch = c["channel"]
        if (ch["architecture"], ch["track"], ch["risk"]) == ("amd64", track, risk):
            classic = c["confinement"] == "classic"
            if classic != tool.get("classic", False):
                return [f"snap {tool['snap']}: classic should be {classic}"]
            return []
    return [f"snap {tool['snap']}: no {track}/{risk} for amd64"]


def check_url(tool):
    try:
        urllib.request.urlopen(urllib.request.Request(tool["url"], headers=AGENT), timeout=30)
    except OSError as e:
        return [f"link {tool['url']}: {e}"]
    return []


def main():
    tools = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else DEFAULT).read_text())["tools"].values()
    problems = check_apt(sorted({p for t in tools for p in t.get("apt", [])}))
    with ThreadPoolExecutor(4) as pool:
        for found in pool.map(check_snap, [t for t in tools if "snap" in t]):
            problems += found
        for found in pool.map(check_url, [t for t in tools if "url" in t]):
            problems += found
    print("\n".join(problems) or f"All {len(tools)} tools are available.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
