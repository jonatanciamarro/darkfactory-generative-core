import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(".")
env = {}
for line in (ROOT / ".env").read_text(encoding="utf-8", errors="ignore").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
key = env.get("PEXELS_API_KEY") or os.environ.get("PEXELS_API_KEY", "")
assert key, "PEXELS_API_KEY missing"

OUT = ROOT / "data" / "broll"
QUERIES = {
    "pexels_cork": "cork board texture",
    "pexels_desk": "dark wooden desk top view",
    "pexels_radar": "radar screen military",
    "pexels_papers": "stack old papers documents vintage",
}
for slug, query in QUERIES.items():
    params = urllib.parse.urlencode(
        {"query": query, "orientation": "landscape", "size": "large", "per_page": 3}
    )
    req = urllib.request.Request(
        f"https://api.pexels.com/v1/search?{params}",
        headers={
            "Authorization": key,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.load(resp)
    photos = payload.get("photos") or []
    if not photos:
        print(f"{slug}: NO RESULTS for {query!r}")
        continue
    src = photos[0]["src"]
    url = src.get("large2x") or src.get("large") or next(iter(src.values()))
    dest = OUT / f"{slug}.jpg"
    img_req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        },
    )
    with urllib.request.urlopen(img_req, timeout=120) as img_resp:
        dest.write_bytes(img_resp.read())
    print(
        f"{slug}: {dest} {dest.stat().st_size} bytes (alt: {photos[0].get('alt', '')[:60]})"
    )
