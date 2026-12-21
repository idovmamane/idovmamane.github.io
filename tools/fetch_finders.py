#!/usr/bin/env python3
"""Download one pre-discovery colour cutout per object from the DESI Legacy Imaging Surveys (DR10) viewer.

    python3 tools/fetch_finders.py <output_dir> [<size_px> [<pixscale_arcsec>]]

Reads data/imtc_catalog.json. One small request per object, a pause between requests, nothing personal sent.
Images are 80 x 80 arcsec by default (400 px at 0.2 arcsec/px), north up, east left. Existing files are kept.
Legacy Surveys DR10 does not cover the Galactic plane: where its image is empty, the DECaPS2 layer of the same
viewer is used instead, and the layer is recorded in tools/sources/finder_layers.json for the caption.
"""
import json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYERS_PATH = os.path.join(ROOT, "tools", "sources", "finder_layers.json")
EMPTY_BYTES = 10000          # an empty (uncovered) 400 px cutout is about 3 kB; real ones are 28 kB or more
out = sys.argv[1]
size = int(sys.argv[2]) if len(sys.argv) > 2 else 400
pix = float(sys.argv[3]) if len(sys.argv) > 3 else 0.2
os.makedirs(out, exist_ok=True)
cat = json.load(open(os.path.join(ROOT, "data", "imtc_catalog.json"), encoding="utf-8"))
layers = json.load(open(LAYERS_PATH, encoding="utf-8")) if os.path.exists(LAYERS_PATH) else {}


def cutout(o, layer):
    url = f"https://www.legacysurvey.org/viewer/cutout.jpg?ra={o['ra_deg']:.6f}&dec={o['dec_deg']:.6f}&layer={layer}&pixscale={pix}&size={size}"
    req = urllib.request.Request(url, headers={"User-Agent": "astro-research-script/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data if data[:2] == b"\xff\xd8" else None


for o in cat["objects"]:
    p = os.path.join(out, o["tns_name"] + ".jpg")
    if os.path.exists(p) and os.path.getsize(p) > EMPTY_BYTES:
        continue
    try:
        layer, data = "ls-dr10", cutout(o, "ls-dr10")
        if data is not None and len(data) < EMPTY_BYTES:
            time.sleep(1.0)
            layer, data = "decaps2", cutout(o, "decaps2")
        if data is not None and len(data) >= EMPTY_BYTES:
            open(p, "wb").write(data)
            if layer == "ls-dr10":
                layers.pop(o["tns_name"], None)
            else:
                layers[o["tns_name"]] = layer
            print(o["tns_name"], len(data), "bytes", layer, flush=True)
        else:
            print(o["tns_name"], "no usable image", flush=True)
    except Exception as e:
        print(o["tns_name"], "error", str(e)[:80], flush=True)
    time.sleep(1.0)

with open(LAYERS_PATH, "w", encoding="utf-8") as g:
    json.dump(dict(sorted(layers.items())), g, indent=1)
    g.write("\n")
