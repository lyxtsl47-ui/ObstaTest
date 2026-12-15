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
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


OUT = PHASE05_DIR / "references-v1"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "ObstaTest-reference-bot/1.0 (reference acquisition)"
TARGETS = {
    "upholstered_sofa": (["C1-I02", "C1-I03"], "upholstered sofa"),
    "office_chair": (["C3-I02", "C3-I03"], "office chair"),
    "mattress": (["C4-I01", "C4-I02", "C4-I03"], "mattress"),
    "shopping_cart": (["C5-I01", "C5-I02", "C5-I03"], "shopping cart"),
}
ALLOWED = ("cc0", "public domain", "cc by", "cc-by", "cc by-sa", "cc-by-sa")


def api(params):
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)


def candidates(search_term, limit=100):
    pages = api({
        "action": "query", "generator": "search",
        "gsrsearch": f'filetype:bitmap "{search_term}"',
        "gsrnamespace": 6, "gsrlimit": limit,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1024,
    }).get("query", {}).get("pages", [])
    output = []
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = meta.get("LicenseShortName", {}).get("value", "unknown")
        mime = info.get("mime", "")
        size = int(info.get("size", 0))
        width, height = int(info.get("width", 0)), int(info.get("height", 0))
        title = page.get("title", "")
        accepted_license = any(token in license_name.lower() for token in ALLOWED)
        if accepted_license and mime in ("image/jpeg", "image/png") and size <= 10_000_000 and min(width, height) >= 500:
            output.append({
                "title": title, "original_url": info["url"],
                "url": info.get("thumburl", info["url"]),
                "description_url": info["descriptionurl"],
                "license": license_name, "mime": mime, "size": size,
                "width": width, "height": height,
                "artist": re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "unknown")),
                "credit": re.sub("<[^>]+>", "", meta.get("Credit", {}).get("value", "")),
            })
    output.sort(key=lambda row: (row["size"], row["title"]))
    return output


def download(url, path):
    if path.exists() and path.stat().st_size > 0:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(5):
        try:
            digest = hashlib.sha256()
            with urllib.request.urlopen(request, timeout=180) as response, path.open("wb") as target:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk); target.write(chunk)
            time.sleep(2)
            return digest.hexdigest()
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 4:
                raise
            time.sleep(10 * (attempt + 1))


def main():
    rows = []
    audit = {}
    for category, (target_ids, search_term) in TARGETS.items():
        pool = candidates(search_term)
        audit[category] = {"search_term": search_term, "eligible_count": len(pool)}
        if len(pool) < len(target_ids):
            raise RuntimeError(f"Not enough eligible images for {category}: {len(pool)}")
        # Deterministic quantiles avoid selecting near-duplicate adjacent category entries.
        indices = [round((i + 1) * (len(pool) - 1) / (len(target_ids) + 1)) for i in range(len(target_ids))]
        for target_id, index in zip(target_ids, indices):
            item = pool[index]
            suffix = ".png" if item["mime"] == "image/png" else ".jpg"
            path = OUT / f"{target_id}{suffix}"
            sha256 = download(item["url"], path)
            rows.append({
                "target_id": target_id, "category": category, "search_term": search_term,
                "file_title": item["title"], "description_page": item["description_url"],
                "original_url": item["original_url"], "download_url": item["url"],
                "license": item["license"], "artist": item["artist"],
                "credit": item["credit"], "width": item["width"], "height": item["height"],
                "bytes": item["size"], "local_path": str(path), "sha256": sha256,
                "selection_rule": "deterministic licensed-image quantile; no driving outcome used",
            })
    with (PHASE05_DIR / "reference-manifest-v1.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    (OUT / "acquisition-audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"downloaded": len(rows), "audit": audit}, indent=2))


if __name__ == "__main__":
    main()
