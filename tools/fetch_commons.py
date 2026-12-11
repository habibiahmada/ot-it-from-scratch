"""Download one image from Wikimedia Commons and print its credit line.

Usage:
    python3 tools/fetch_commons.py "File:Simatic S7-1200.JPG" path/to/images/plc-s7-1200.jpg
    python3 tools/fetch_commons.py --search "pneumatic cylinder"

Only free licences are accepted (CC0, public domain, CC BY, CC BY-SA). The
script prints a Markdown table row for the lesson's "Image credits" section.
Animated GIFs are downloaded at their original size; other images are scaled
to at most 960 px wide by Commons itself.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "ot-it-lesson-image-fetcher/1.0 (educational repository)"}
FREE = re.compile(r"^(CC0|Public domain|PD|CC BY(-SA)? [0-9.]+)", re.I)


def _get(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def _clean(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def info(titles: str | None = None, search: str | None = None) -> list[dict]:
    params = {"action": "query", "format": "json", "prop": "imageinfo",
              "iiprop": "url|extmetadata|mime|size", "iiurlwidth": 960}
    if titles:
        params["titles"] = titles
    else:
        params.update(generator="search", gsrnamespace=6, gsrlimit=10, gsrsearch=search)
    pages = _get(params).get("query", {}).get("pages", {}).values()
    out = []
    for p in pages:
        if "imageinfo" not in p:
            continue
        ii = p["imageinfo"][0]
        m = ii.get("extmetadata", {})
        out.append({
            "title": p["title"],
            "license": _clean(m.get("LicenseShortName", {}).get("value", "")),
            "author": _clean(m.get("Artist", {}).get("value", "")) or "unknown",
            "mime": ii.get("mime", ""),
            "size": (ii.get("width"), ii.get("height")),
            "url": ii["url"],
            "thumb": ii.get("thumburl", ii["url"]),
            "page": ii.get("descriptionurl", ""),
        })
    return out


def main() -> None:
    if sys.argv[1] == "--search":
        for r in info(search=sys.argv[2]):
            ok = "ok " if FREE.match(r["license"]) else "NO "
            print(f"{ok}{r['title']} | {r['license']} | {r['author'][:40]} | {r['mime']} {r['size']}")
        return

    title, dest = sys.argv[1], Path(sys.argv[2])
    r = info(titles=title)
    if not r:
        sys.exit(f"not found: {title}")
    r = r[0]
    if not FREE.match(r["license"]):
        sys.exit(f"refused, licence is not free: {r['license']}")
    src = r["url"] if r["mime"] == "image/gif" else r["thumb"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(src, headers=UA), timeout=60) as resp:
        dest.write_bytes(resp.read())
    print(f"saved {dest} ({dest.stat().st_size // 1024} KB)")
    name = r["title"].removeprefix("File:")
    print(f"| `{dest.name}` | [{name}]({r['page']}) | {r['author']} | {r['license']} |")


if __name__ == "__main__":
    main()
