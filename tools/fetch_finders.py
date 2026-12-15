#!/usr/bin/env python3
"""Download one pre-discovery colour cutout per object from the DESI Legacy Imaging Surveys (DR10) viewer.

    python3 tools/fetch_finders.py <output_dir> [<size_px> [<pixscale_arcsec>]]

Reads data/imtc_catalog.json. One small request per object, a pause between requests, nothing personal sent.
Images are 80 x 80 arcsec by default (400 px at 0.2 arcsec/px), north up, east left. Existing files are kept.
"""
import json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = sys.argv[1]
size = int(sys.argv[2]) if len(sys.argv) > 2 else 400
pix = float(sys.argv[3]) if len(sys.argv) > 3 else 0.2
os.makedirs(out, exist_ok=True)
cat = json.load(open(os.path.join(ROOT, "data", "imtc_catalog.json"), encoding="utf-8"))
for o in cat["objects"]:
    p = os.path.join(out, o["tns_name"] + ".jpg")
    if os.path.exists(p) and os.path.getsize(p) > 2000:
        continue
    url = f"https://www.legacysurvey.org/viewer/cutout.jpg?ra={o['ra_deg']:.6f}&dec={o['dec_deg']:.6f}&layer=ls-dr10&pixscale={pix}&size={size}"
    req = urllib.request.Request(url, headers={"User-Agent": "astro-research-script/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        ok = data[:2] == b"\xff\xd8"
        if ok:
            open(p, "wb").write(data)
        print(o["tns_name"], len(data), "bytes", "ok" if ok else "NOT A JPEG", flush=True)
    except Exception as e:
        print(o["tns_name"], "error", str(e)[:80], flush=True)
    time.sleep(1.0)
