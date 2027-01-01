#!/usr/bin/env python3
"""Checks every link in the Library and in I'm Stuck. Needs internet.

Also fails if a link points at something Focus blocks.
"""
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

SHARE = Path(__file__).parent.parent / "overlay/usr/share"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
           "Accept": "text/html,*/*", "Accept-Language": "en"}


def links():
    for subject in json.loads((SHARE / "periphery-library/library.json").read_text())["subjects"]:
        yield from (item[2] for item in subject["items"])
    for f in (SHARE / "periphery-stuck/subjects").glob("*.json"):
        for topic in json.loads(f.read_text())["topics"]:
            yield from (r["url"] for r in topic["read"] if "url" in r)


def check(url):
    for _attempt in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as r:
                moved = urlsplit(r.url).hostname != urlsplit(url).hostname
                return f"moved  {url} -> {r.url}" if moved else None
        except urllib.error.HTTPError as e:
            # Some sites refuse scripts but work in a browser.
            return f"{'refuses scripts' if e.code in (403, 418, 429, 503) else 'BROKEN'} ({e.code})  {url}"
        except OSError as e:
            problem = f"BROKEN ({e})  {url}"
    return problem


def main():
    blocked = {line.strip() for f in (SHARE / "periphery-focus/lists").glob("*.txt")
               for line in f.read_text().splitlines() if line.strip() and not line.startswith("#")}
    urls = sorted({u for u in links() if not u.startswith("file:")})
    found = []
    for u in urls:
        parts = urlsplit(u).hostname.split(".")
        if any(".".join(parts[i:]) in blocked for i in range(len(parts))):
            found.append(f"BROKEN (blocked by Focus)  {u}")
    with ThreadPoolExecutor(12) as pool:
        found += [r for r in pool.map(check, urls) if r]
    print("\n".join(found))
    print(f"{len(urls)} links checked, {sum('BROKEN' in f for f in found)} broken")
    return any("BROKEN" in f for f in found)


if __name__ == "__main__":
    sys.exit(main())
