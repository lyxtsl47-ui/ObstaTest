#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

OUT = PHASE05_DIR / "reference-pool-v2"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://commons.wikimedia.org/w/api.php"
UA = "ObstaTest-reference-bot/1.0 (reference screening)"
QUERIES = {
    "sofa": 'sofa',
    "office_chair": 'office chair',
    "mattress": 'mattress',
    "shopping_cart": 'shopping cart',
}
ALLOWED = ("cc0", "public domain", "cc by", "cc-by", "cc by-sa", "cc-by-sa")


def query_api(params):
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)


def download(url, path):
    if path.exists() and path.stat().st_size:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    last_error = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                content = response.read()
            path.write_bytes(content)
            time.sleep(1.5)
            return hashlib.sha256(content).hexdigest()
        except Exception as error:
            last_error = error
            time.sleep(5 * (attempt + 1))
    raise last_error


rows = []
for category, search_term in QUERIES.items():
    payload = query_api({
        "action": "query", "generator": "search",
        "gsrsearch": f'filetype:bitmap "{search_term}"', "gsrnamespace": 6,
        "gsrlimit": 30, "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 480,
    })
    rank = 0
    for page in payload.get("query", {}).get("pages", []):
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = meta.get("LicenseShortName", {}).get("value", "unknown")
        if not any(token in license_name.lower() for token in ALLOWED):
            continue
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if min(int(info.get("width", 0)), int(info.get("height", 0))) < 480:
            continue
        rank += 1
        if rank > 12:
            break
        suffix = ".png" if info["mime"] == "image/png" else ".jpg"
        path = OUT / f"{category}-{rank:02d}{suffix}"
        actual_url = info.get("thumburl", info["url"])
        sha256 = download(actual_url, path)
        rows.append({
            "category": category, "search_term": search_term, "rank": rank,
            "title": page.get("title", ""), "description_page": info["descriptionurl"],
            "original_url": info["url"], "download_url": actual_url,
            "license": license_name, "width": info.get("width"), "height": info.get("height"),
            "local_path": str(path), "sha256": sha256,
            "screening_status": "pending", "rejection_reason": "",
        })

if not rows:
    raise RuntimeError("No eligible reference-pool images returned")
with (PHASE05_DIR / "reference-pool-v2.csv").open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps({"downloaded": len(rows), "by_category": {key: sum(r["category"] == key for r in rows) for key in QUERIES}}, indent=2))
