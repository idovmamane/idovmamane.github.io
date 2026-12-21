#!/usr/bin/env python3
"""Build the IMTC static site from the data files in data/ and the texts in tools/content/.

    python3 tools/build_site.py

Reads   data/imtc_catalog.json, data/imtc_photometry_nightly.csv, data/photometry/<tns_name>.csv
        tools/site_config.json        names, addresses, optional ORCID / contact / DOI
        tools/content/*.html          long texts (research notes, methods, about)
Writes  index.html, discoveries/, atlas/, objects/<tns_name>/, research/, methods/, certificates/, about/,
        404.html, sitemap.xml, robots.txt

Standard library only. The pages are plain HTML: no build step is needed on the host.
"""
import csv, datetime, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charts
from charts import esc, marker_path, SHAPE, STATUS_SHAPE, status_class, MONTHS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
CFG = json.load(open(os.path.join(TOOLS, "site_config.json"), encoding="utf-8"))
if CFG.get("custom_domain"):                     # a domain of one's own replaces the github.io address everywhere
    CFG["base_url"] = "https://" + CFG["custom_domain"].strip().strip("/")
CAT = json.load(open(os.path.join(ROOT, "data", "imtc_catalog.json"), encoding="utf-8"))
OG_IMAGE = "assets/img/og.png"                   # preview image for shared links: a screenshot of og.html, 1200 x 630
META, OBJECTS = CAT["meta"], CAT["objects"]
RELEASE = json.load(open(os.path.join(TOOLS, "sources", "release.json"), encoding="utf-8"))
DOI_ALL = CFG.get("zenodo_doi", "")                                       # stands for every version and resolves to the latest
DOI_VERSION = RELEASE.get("version_dois", {}).get(META["version"], "")    # the DOI of this version, known once it is archived
DOI_CITE = DOI_VERSION or DOI_ALL                                         # what a citation of this version carries
BY_NAME = {o["tns_name"]: o for o in OBJECTS}
NAV = [("discoveries/", "Discoveries"), ("atlas/", "Sky Atlas"), ("research/", "Research"),
       ("methods/", "Data & Methods"), ("certificates/", "Certificates"), ("about/", "About")]
FIELDS = [{"name": "COSMOS", "label": (0, -1, "middle")}, {"name": "ECDFS", "label": (-1, 0, "end")},
          {"name": "EDFS", "label": (0, 1, "middle")}, {"name": "ELAIS-S1", "label": (1, 0, "start")},
          {"name": "Wide survey", "label": (0, -1, "middle")}]
FIELD_LONG = {"COSMOS": "COSMOS deep field", "ECDFS": "Extended Chandra Deep Field South", "EDFS": "Euclid Deep Field South",
              "ELAIS-S1": "ELAIS-S1 deep field", "XMM-LSS": "XMM-LSS deep field", "Wide survey": "Wide survey area"}
_FL = os.path.join(TOOLS, "sources", "finder_layers.json")
FINDER_LAYERS = json.load(open(_FL, encoding="utf-8")) if os.path.exists(_FL) else {}   # finders not from Legacy Surveys DR10
WRITTEN = []


# ------------------------------------------------------------------------------------------- data
def _f(x):
    return float(x) if x not in ("", None) else None


def load_points():
    """Points to plot for each object: nightly means, or single visits when all the data are from one night."""
    nightly = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "imtc_photometry_nightly.csv"), encoding="utf-8")):
        nightly.setdefault(r["tns_name"], []).append(
            {"band": r["band"], "mjd_utc": float(r["mjd_utc"]), "utc": r["utc"], "n_visits": int(r["n_visits"]), "snr": float(r["snr"]),
             "mag_ab": _f(r["mag_ab"]), "mag_err": _f(r["mag_err"]), "limit_3sigma_mag": _f(r["limit_3sigma_mag"])})
    out = {}
    for o in OBJECTS:
        name = o["tns_name"]
        if o["n_nights"] >= 2:
            out[name] = ("nightly", nightly.get(name, []))
            continue
        pts = []
        for r in csv.DictReader(open(os.path.join(ROOT, "data", "photometry", name + ".csv"), encoding="utf-8")):
            if r["outlier"]:
                continue                      # flagged by build_catalog.py; it stays in the data file
            pts.append({"band": r["band"], "mjd_utc": float(r["mjd_tai"]) - 37.0 / 86400.0, "utc": r["utc"], "n_visits": 1, "snr": float(r["snr"]),
                        "mag_ab": _f(r["mag_ab"]), "mag_err": _f(r["mag_err"]), "limit_3sigma_mag": _f(r["limit_3sigma_mag"])})
        out[name] = ("visits", pts)
    return out


POINTS = load_points()


# ---------------------------------------------------------------------------------------- helpers
def date_long(utc):
    d = datetime.datetime.strptime(utc[:10], "%Y-%m-%d")
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def date_short(utc):
    d = datetime.datetime.strptime(utc[:10], "%Y-%m-%d")
    return f"{MONTHS[d.month - 1]} {d.day}"


def band_of(filter_name):
    return filter_name.split("-")[0]


def mag_pair(mag, err):
    """Magnitude and error as text; three decimals when the error is below 0.005 mag."""
    nd = 3 if err < 0.005 else 2
    return f"{mag:.{nd}f}", f"{err:.{nd}f}"


def shape_icon(cls, size=16):
    return (f'<svg viewBox="0 0 16 16" width="{size}" height="{size}" aria-hidden="true">'
            f'<path class="s-{cls}" d="{marker_path(STATUS_SHAPE[cls], 8, 8, 5.4)}"/></svg>')


HYP_ICON = ('<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5.4" fill="none" '
            'stroke="currentColor" stroke-width="1.5" stroke-dasharray="2.4 2.2"/></svg>')
ICON_EXT = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" style="vertical-align:-1px"><path d="M6 3h7v7M13 3 5 11" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
ICON_DL = '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M8 2v8m0 0L4.5 6.5M8 10l3.5-3.5M3 13h10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def badges(o, hyp=True):
    out = []
    if o["status"] == "confirmed":
        out.append(f'<span class="badge">{shape_icon("confirmed")}Confirmed · {esc(o["classification"])}</span>')
    else:
        out.append(f'<span class="badge">{shape_icon("candidate")}Candidate</span>')
    if o["possibly_nuclear"]:
        out.append(f'<span class="badge">{shape_icon("nuclear")}Possibly nuclear</span>')
    if hyp and o["hypothesis"]:
        out.append(f'<span class="badge hypothesis">{HYP_ICON}Research hypothesis</span>')
    return '<span class="badges">' + "".join(out) + "</span>"


def ext(url, text):
    return f'<a href="{esc(url)}" rel="noopener">{text} {ICON_EXT}</a>'


def obj_url(root, o):
    return f'{root}objects/{o["tns_name"]}/'


def ads_url(bibcode):
    return "https://ui.adsabs.harvard.edu/abs/" + bibcode


def n_word(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


# ----------------------------------------------------------------------------------------- figures
def lc_refs(o):
    refs = [(charts.utc_mjd(o["tns_received_utc"]), "Reported to TNS")]
    cc = o.get("classification_credit") or {}
    if cc.get("received_utc"):
        refs.append((charts.utc_mjd(cc["received_utc"]), f'Classified {cc.get("type") or o["classification"]}'))
    return refs


def lc_plot(o, pts, width, height, variant, refs):
    svg, hover = charts.lightcurve(pts, width=width, height=height, refs=refs)
    bands = "".join(b for b in charts.BAND_ORDER if any(h["band"] == b for h in hover))
    label = (f'Light curve of {o["designation"]}: {len(hover)} points in the {", ".join(bands)} bands. '
             'Use the left and right arrow keys to read the points one by one.')
    return (f'<div class="lc-plot lc-{variant}" tabindex="0" role="group" aria-label="{esc(label)}" data-w="{width}" data-h="{height}" '
            f"data-points='{esc(json.dumps(hover, separators=(',', ':')))}'>{svg}<div class=\"tip\" hidden></div></div>")


def lc_table(pts, kind):
    rows = []
    for p in sorted(pts, key=lambda p: (p["mjd_utc"], charts.BAND_ORDER.index(p["band"]))):
        if p["mag_ab"] is not None:
            m, e = mag_pair(p["mag_ab"], p["mag_err"])
        elif p["limit_3sigma_mag"] is not None:
            m, e = f'&gt; {p["limit_3sigma_mag"]:.2f}', "3σ limit"
        else:
            continue
        rows.append(f'<tr><td class="num">{esc(p["utc"][:16])}</td><td class="num">{p["mjd_utc"]:.4f}</td><td>{p["band"]}</td>'
                    f'<td class="num">{m}</td><td class="num">{e}</td><td class="num">{p["n_visits"]}</td><td class="num">{p["snr"]:.1f}</td></tr>')
    what = "nightly means" if kind == "nightly" else "single visits"
    return ('<details class="table-view"><summary>Show these points as a table</summary><div class="table-scroll" style="box-shadow:none">'
            f'<table class="plain-table" style="margin:.2rem .8rem .4rem;width:calc(100% - 1.6rem)"><caption class="visually-hidden">Plotted photometry ({what})</caption>'
            '<thead><tr><th>Date (UT)</th><th>MJD (UTC)</th><th>Band</th><th>AB mag</th><th>± 1σ</th><th>Visits</th><th>S/N</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div></details>')


def lc_caption(o, kind, has_limits):
    src = ("Nightly inverse-variance weighted means" if kind == "nightly" else "Single visits (all the data are from one night)")
    lim = " Open chevrons are 3σ upper limits." if has_limits else ""
    return (f'{src} of Rubin difference-image PSF photometry (alerts and forced photometry, via the ALeRCE broker), AB magnitudes. '
            f'Error bars are 1σ and statistical only; they are drawn when larger than the marker. Thin lines join the points of a band to guide the eye.{lim} '
            f'No correction for Galactic extinction. Data as of {esc(o["lightcurve_as_of"])}.')


def lc_figure(o, root, *, title=None, sub=None, wide=(760, 360), narrow=(340, 270), refs=True, table=True, cls="card fig", more=False, caption=None):
    kind, pts = POINTS[o["tns_name"]]
    if not any(p["mag_ab"] is not None for p in pts):
        return ""
    r = lc_refs(o) if refs else ()
    bands = [b for b in charts.BAND_ORDER if any(p["band"] == b and p["mag_ab"] is not None for p in pts)]
    has_limits = any(p["mag_ab"] is None and p["limit_3sigma_mag"] is not None for p in pts)
    limit_only = [b for b in charts.BAND_ORDER if b not in bands and any(p["band"] == b and p["mag_ab"] is None and p["limit_3sigma_mag"] is not None for p in pts)]
    title = title or f'Light curve of {o["designation"]}'
    sub = sub or ("Rubin LSSTCam, " + ("nightly means" if kind == "nightly" else "single visits"))
    out = [f'<figure class="{cls}" style="margin:0"><div class="fig-head"><div><p class="fig-title">{esc(title)}</p><p class="fig-sub">{esc(sub)}</p></div>',
           charts.legend(bands, has_limits, limit_only), "</div>",
           lc_plot(o, pts, wide[0], wide[1], "wide", r), lc_plot(o, pts, narrow[0], narrow[1], "narrow", r),
           f'<figcaption class="fig-cap">{caption or lc_caption(o, kind, has_limits)}</figcaption>']
    if table:
        page = f'<a class="btn small" href="{obj_url(root, o)}">Object page →</a>' if more else ""
        out.append(lc_table(pts, kind))
        out.append(f'<div class="fig-actions"><a class="btn small" href="{root}{o["photometry_file"]}" download>{ICON_DL} All {o["n_visits"]} visits (CSV)</a>{page}</div>')
    out.append("</figure>")
    return "".join(out)


def sparkline(o, width, height):
    pts = [p for p in POINTS[o["tns_name"]][1] if p["mag_ab"] is not None]
    svg, _ = charts.lightcurve(pts, width=width, height=height, compact=True)
    return svg


def finder_figure(o, root):
    """Archival image with a cross-hair: 400 px at 0.2 arcsec per pixel, north up, east left."""
    name = o["tns_name"]
    if not os.path.exists(os.path.join(ROOT, "assets", "img", "finders", name + ".jpg")):
        return ""
    overlay = ('<svg viewBox="0 0 400 400" aria-hidden="true">'
               '<path class="mark" d="M200,172V186M200,214V228M172,200H186M214,200H228"/>'
               '<line class="bar" x1="20" x2="70" y1="380" y2="380"/><text class="lab" x="45" y="372" text-anchor="middle">10″</text>'
               '<text class="lab" x="200" y="18" text-anchor="middle">N</text><text class="lab" x="10" y="204">E</text></svg>')
    alt = f'Archival colour image of the sky around {o["designation"]}, 80 arcseconds across'
    if FINDER_LAYERS.get(name) == "decaps2":
        survey, credit = "DECaPS2 colour image (DECam Plane Survey, 2018–2019)", "Image: DECaPS2 (Saydjari et al. 2023), shown through the Legacy Surveys viewer."
    else:
        survey, credit = "Legacy Surveys DR10 colour image", "Image: Legacy Surveys / D. Lang (Perimeter Institute)."
    return (f'<figure class="finder"><div class="frame"><img src="{root}assets/img/finders/{name}.jpg" width="400" height="400" loading="lazy" alt="{esc(alt)}">'
            f'{overlay}</div><figcaption class="fig-cap">{survey}, 80″ × 80″, north up, east left. '
            'It was taken years before the transient, which is therefore not visible; the cross-hair marks its position. '
            f'{credit}</figcaption></figure>')


# ------------------------------------------------------------------------------------------ layout
def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full) or ROOT, exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text)
    WRITTEN.append(path)


def og_tags():
    if not os.path.exists(os.path.join(ROOT, OG_IMAGE)):
        return ""
    img = CFG["base_url"].rstrip("/") + "/" + OG_IMAGE
    return (f'<meta property="og:image" content="{esc(img)}">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="Light curve of SN 2026ajpf from the {esc(CFG["site_title"])}">\n<meta name="twitter:card" content="summary_large_image">\n')


def layout(path, title, desc, body, *, active="", scripts=(), head="", absolute=False, index=True):
    depth = path.count("/")
    root = "/" if absolute else ("../" * depth)
    home = root if root else "./"
    url = CFG["base_url"].rstrip("/") + "/" + (path[:-10] if path.endswith("index.html") else path)
    full_title = title if title.startswith(CFG["site_name"]) else f'{title} · {CFG["site_name"]}'
    nav = "".join(f'<a href="{root}{href}"{" aria-current=\"page\"" if href == active else ""}>{esc(text)}</a>' for href, text in NAV)
    doi = (f'<li>DOI: <a href="https://doi.org/{esc(DOI_ALL or DOI_CITE)}">{esc(DOI_ALL or DOI_CITE)}</a></li>' if DOI_CITE else "")
    repo = f'<li><a href="{esc(CFG["repo_url"])}">Source code and data on GitHub</a></li>' if CFG.get("repo_url") else ""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="{esc(CFG["author"])}">
{"" if index else '<meta name="robots" content="noindex">'}
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(CFG["site_title"])}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
{og_tags()}<meta name="theme-color" content="#f5f4ef" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0a0e1a" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{root}assets/img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{root}assets/fonts/ibm-plex-sans-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/css/site.css">
<script>try{{var t=localStorage.getItem("imtc-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}}catch(e){{}}</script>
{head}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-head"><div class="wrap">
<a class="brand" href="{home}"><b>{esc(CFG["site_name"])}</b><span>{esc(CFG["site_title"])}</span></a>
<nav class="nav" aria-label="Main">{nav}</nav>
<button class="theme-btn" type="button" aria-label="Switch between light and dark theme" title="Light / dark">
<svg class="sun" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="3" fill="currentColor"/><path d="M8 1v2M8 13v2M1 8h2M13 8h2M3 3l1.4 1.4M11.6 11.6 13 13M3 13l1.4-1.4M11.6 4.4 13 3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>
<svg class="moon" viewBox="0 0 16 16" aria-hidden="true"><path d="M13.2 9.8A5.6 5.6 0 0 1 6.2 2.8a5.6 5.6 0 1 0 7 7Z" fill="currentColor"/></svg>
</button>
</div></header>
<main id="main">
{body}
</main>
<footer class="site-foot"><div class="wrap">
<div class="cols">
<div><h2>{esc(CFG["site_title"])}</h2>
<p style="max-width:30rem;margin:0">Transients found in the public Rubin Observatory alert stream and reported to the IAU Transient Name Server by {esc(CFG["author"])}, {esc(CFG["author_status"]).lower()}. Not peer reviewed.</p></div>
<div><h2>Catalogue</h2><ul>
<li>Version {esc(META["version"])}, {n_word(META["n_objects"], "object")}</li>
<li>Light curves as of {esc(META["lightcurve_as_of"])}</li>
{doi}<li><a href="{root}methods/#downloads">Download the data</a></li>
<li><a href="{root}methods/#cite">How to cite</a></li></ul></div>
<div><h2>Elsewhere</h2><ul>
<li><a href="https://www.wis-tns.org/" rel="noopener">Transient Name Server</a></li>
{repo}<li><a href="{root}about/">About and contact</a></li></ul></div>
</div>
<p class="fine">Catalogue and texts © 2026 {esc(CFG["author"])}, <a href="https://creativecommons.org/licenses/by/4.0/" rel="license noopener">CC BY 4.0</a>; source data remain under the terms of their providers (<a href="{root}methods/#credits">credits</a>). This site sets no cookies and has no analytics; the Sky Atlas loads Aladin Lite and sky images from CDS, Strasbourg.</p>
</div></footer>
<script src="{root}assets/js/site.js" defer></script>
{"".join(f'<script src="{root}assets/js/{s}" defer></script>' for s in scripts)}
</body>
</html>
'''


def page_head(eyebrow, title, lede="", extra="", wide=False):
    return (f'<div class="wrap{" wide" if wide else ""} page-head"><p class="eyebrow">{esc(eyebrow)}</p><h1>{title}</h1>'
            + (f'<p class="lede">{lede}</p>' if lede else "") + extra + "</div>")


# ------------------------------------------------------------------------------------------- pages
def counts():
    conf = [o for o in OBJECTS if o["status"] == "confirmed"]
    return {"n_objects": len(OBJECTS), "n_confirmed": len(conf), "n_candidates": len(OBJECTS) - len(conf),
            "n_nuclear": sum(1 for o in OBJECTS if o["possibly_nuclear"]), "n_hypothesis": sum(1 for o in OBJECTS if o["hypothesis"]),
            "n_visits": sum(o["n_visits"] for o in OBJECTS), "n_alerts": sum(o["n_alerts"] for o in OBJECTS),
            "first_report": min(o["tns_received_utc"] for o in OBJECTS), "last_report": max(o["tns_received_utc"] for o in OBJECTS),
            "first_discovery": min(o["discovery_utc"] for o in OBJECTS), "last_discovery": max(o["discovery_utc"] for o in OBJECTS)}


def ocard(o, root):
    return (f'<article class="card ocard">{badges(o)}<h3><a href="{obj_url(root, o)}">{esc(o["designation"])}</a></h3>'
            f'<p class="kind">{esc(o["kind"])} · {esc(o["field"])}</p><p class="sum">{esc(o["summary"])}</p>'
            f'<div class="spark">{sparkline(o, 150, 44)}<div class="meta">{esc(" ".join(o["bands"]))}<br>{n_word(o["n_nights"], "night")}</div></div></article>')


def sky_map():
    """All-sky map in two drawings: one for wide screens, one for phones (the style sheet shows one of them)."""
    return (charts.allsky(OBJECTS, FIELDS, cls="sky-wide")
            + charts.allsky(OBJECTS, FIELDS, width=340, height=250, cls="sky-narrow"))


def map_legend():
    return ('<div class="legend" aria-label="Symbols">'
            f'<span class="key">{shape_icon("candidate")}Candidate</span>'
            f'<span class="key">{shape_icon("nuclear")}Candidate, possibly nuclear</span>'
            f'<span class="key">{shape_icon("confirmed")}Confirmed</span></div>')


def build_home():
    c = counts()
    root = ""
    sn = BY_NAME.get("2026ajpf") or OBJECTS[0]
    conf = [o for o in OBJECTS if o["status"] == "confirmed"]
    conf_sub = "; ".join(f'{o["designation"]}, {o["classification"]}' + (f', z = {o["redshift"]}' if o["redshift"] else "") for o in conf)
    cc = sn.get("classification_credit") or {}
    hero_cap = (f'Rubin photometry of {esc(sn["designation"])}, nightly means in the {", ".join(sn["bands"])} bands. Dashed lines mark the report to the TNS ({date_short(sn["tns_received_utc"])})'
                + (f' and the spectroscopic classification by the {esc(cc["group"])} team ({date_short(cc["received_utc"])})' if cc.get("group") and cc.get("received_utc") else "")
                + f'. <a href="{obj_url(root, sn)}">Object page →</a>')
    hero_fig = lc_figure(sn, root, title=sn["designation"], sub=f'{sn["kind"]} · Rubin LSSTCam', wide=(480, 300), table=False, cls="card fig hero-fig", caption=hero_cap)
    stats = [(c["n_objects"], "Objects reported", f'to the Transient Name Server, {date_long(c["first_report"])} to {date_long(c["last_report"])}'),
             (c["n_confirmed"], "Classified by a spectrum", conf_sub or "none yet"),
             (c["n_candidates"], "Unclassified candidates", "designated AT: reported, no spectrum yet"),
             (c["n_nuclear"], "Possibly nuclear", "reported as coincident with a galaxy centre")]
    stat_html = "".join(f'<div class="stat"><div class="num">{n}</div><div class="lab">{esc(lab)}</div><div class="sub">{esc(sub)}</div></div>' for n, lab, sub in stats)
    feat = [BY_NAME[n] for n in CFG["home_featured"] if n in BY_NAME]
    latest = sorted(OBJECTS, key=lambda o: o["tns_received_utc"], reverse=True)[:8]
    latest_html = "".join(f'<li><time datetime="{esc(o["tns_received_utc"][:10])}">{esc(date_long(o["tns_received_utc"]))}</time>'
                          f'<a href="{obj_url(root, o)}">{esc(o["designation"])}</a><span class="k">{esc(o["field"])}</span></li>' for o in latest)
    fields = "".join(f'<li><span>{esc(FIELD_LONG.get(f["name"], f["name"]))}</span><span>{sum(1 for o in OBJECTS if o["field"] == f["name"])}</span></li>'
                     for f in FIELDS if any(o["field"] == f["name"] for o in OBJECTS))
    body = f'''<section class="hero"><div class="wrap">
<div class="hero-grid">
<div><p class="eyebrow">Independent astronomical research</p>
<h1>Discovering the transient universe.</h1>
<p class="lede">The {esc(CFG["site_title"])} (IMTC) records the supernova candidates and other transients I find in the public alert stream of the Vera C. Rubin Observatory and report to the IAU Transient Name Server.</p>
<div class="btn-row"><a class="btn primary" href="discoveries/">Browse the catalogue</a><a class="btn" href="methods/">Data and methods</a></div></div>
{hero_fig}
</div>
<div class="stats">{stat_html}</div>
</div></section>

<section class="section"><div class="wrap">
<div class="section-head"><h2>Featured research</h2><a class="more" href="research/">All research notes →</a></div>
<div class="cards">{"".join(ocard(o, root) for o in feat)}</div>
</div></section>

<section class="section"><div class="wrap">
<div class="section-head"><h2>Where they are</h2><a class="more" href="atlas/">Open the Sky Atlas →</a></div>
<div class="two-col">
<figure class="card fig" style="margin:0"><div class="fig-head"><div><p class="fig-title">The {c["n_objects"]} objects on the sky</p><p class="fig-sub">Equatorial coordinates (J2000); rings group the objects of one field</p></div>{map_legend()}</div>
{sky_map()}
<figcaption class="fig-cap">All objects lie in the Rubin deep-drilling fields or in the area of the wide survey observed in October–November 2026. The positions are listed in the <a href="discoveries/">catalogue table</a>.</figcaption></figure>
<div class="stack">
<div class="card panel"><h3>By field</h3><ul class="facts">{fields}</ul></div>
<div class="card panel"><h3>Latest reports</h3><ul class="latest">{latest_html}</ul></div>
</div>
</div>
</div></section>

<section class="section"><div class="wrap">
<div class="section-head"><h2>How the catalogue is made</h2><a class="more" href="methods/">Full methods →</a></div>
<ol class="steps">
<li><b>Rubin alerts</b>Public difference-image alerts from the LSST Camera, read through the Fink and ALeRCE brokers.</li>
<li><b>Vetting</b>Light curves, images and catalogue cross-matches are examined; moving objects, stars, known sources and artefacts are dropped.</li>
<li><b>Report</b>Each remaining candidate is reviewed and reported to the Transient Name Server with its photometry and remarks.</li>
<li><b>Follow-up</b>Light curves and official status are updated here. Classifications are credited to the teams who took the spectra.</li>
</ol>
</div></section>

<section class="section"><div class="wrap">
<div class="plain"><p><strong>What this catalogue is, and is not.</strong> An “AT” designation means that an object has been reported, not that its nature is known. Only a spectrum can classify a transient, and I do not take spectra: {c["n_candidates"]} of the {c["n_objects"]} objects are unclassified candidates. Interpretations on this site are labelled as research hypotheses and may be wrong. The catalogue has not been peer reviewed.</p></div>
</div></section>
'''
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": META["name"],
          "description": (f'Catalogue of {c["n_objects"]} astronomical transients found in the public Vera C. Rubin Observatory alert stream and reported to the '
                          'IAU Transient Name Server, with Rubin difference-image photometry, host-galaxy notes and current classification status.'),
          "url": CFG["base_url"].rstrip("/") + "/", "version": META["version"], "dateModified": META["lightcurve_as_of"],
          "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
          "creator": {"@type": "Person", "name": CFG["author"]},
          "keywords": ["supernovae", "astronomical transients", "Vera C. Rubin Observatory", "LSST", "Transient Name Server", "light curves"],
          "temporalCoverage": f'{c["first_discovery"][:10]}/{META["lightcurve_as_of"]}',
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": CFG["base_url"].rstrip("/") + "/data/imtc_catalog.csv"},
                           {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": CFG["base_url"].rstrip("/") + "/data/imtc_catalog.json"},
                           {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": CFG["base_url"].rstrip("/") + "/data/imtc_photometry.csv"}]}
    if CFG.get("orcid"):
        ld["creator"]["sameAs"] = "https://orcid.org/" + CFG["orcid"]
    if DOI_CITE:
        ld["identifier"] = "https://doi.org/" + DOI_CITE
    head = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    desc = (f'{c["n_objects"]} transients found in public Rubin Observatory alerts and reported to the Transient Name Server: positions, light curves, '
            'host galaxies and classification status.')
    write("index.html", layout("index.html", f'{CFG["site_name"]} · {CFG["site_title"]}', desc, body, head=head, scripts=("lightcurve.js",)))


def fmt_z(h, err=True):
    """Host redshift as text, with the number of decimals of the source when it was recorded."""
    nd = h.get("z_decimals")
    z = f'{h["z"]:.{nd}f}' if nd else f'{h["z"]:g}'
    if err and h["z_err"] is not None:
        z += " ± " + (f'{h["z_err"]:.{nd}f}' if nd else f'{h["z_err"]:g}')
    return z


def host_z_cell(o):
    h = o["host"]
    if h["z"] is None:
        return '<td class="num" data-v=""><span class="muted">–</span></td>'
    kind = {"photometric": "phot", "spectroscopic": "spec"}.get(h["z_type"], h["z_type"])
    return f'<td class="num" data-v="{h["z"]}">{fmt_z(h, err=False)} <span class="muted">{esc(kind)}</span></td>'


def build_discoveries():
    c = counts()
    root = "../"
    rows = []
    for o in OBJECTS:
        b = band_of(o["discovery_filter"])
        search = " ".join([o["imtc_id"], o["designation"], o["tns_name"], o["kind"], o["field"], o["classification"], o["internal_name"],
                           " ".join(o["other_names"]), o["host"]["name"], o["at_type"], o["ra_hms"], o["dec_dms"]]).lower()
        peak = (f'<td class="num" data-v="{o["peak_mag"]}">{o["peak_mag"]:.2f} <span class="muted">{esc(o["peak_band"])}</span></td>' if o["peak_mag"] is not None
                else '<td class="num" data-v=""></td>')
        rows.append(
            f'<tr data-status="{o["status"]}" data-nuclear="{int(o["possibly_nuclear"])}" data-hyp="{int(bool(o["hypothesis"]))}" data-field="{esc(o["field"])}" data-search="{esc(search)}">'
            f'<td class="pin" data-v="{esc(o["tns_name"])}"><a class="name" href="{obj_url(root, o)}">{esc(o["designation"])}</a><span class="sub">{esc(o["imtc_id"])}</span></td>'
            f'<td data-v="{esc(o["kind"])}">{badges(o, hyp=False)}<span class="sub" style="margin-top:.25rem">{esc(o["kind"])}</span></td>'
            f'<td class="num" data-v="{o["ra_deg"]}">{esc(o["ra_hms"])}</td><td class="num" data-v="{o["dec_deg"]}">{esc(o["dec_dms"])}</td>'
            f'<td data-v="{esc(o["field"])}">{esc(o["field"])}</td>'
            f'<td class="num" data-v="{o["discovery_mjd"]}">{esc(o["discovery_utc"][:10])}</td>'
            f'<td class="num" data-v="{o["discovery_mag"]}">{o["discovery_mag"]:.2f} <span class="muted">{esc(b)}</span></td>'
            f'{peak}{host_z_cell(o)}'
            f'<td class="num" data-v="{o["n_nights"]}">{o["n_nights"]}</td>'
            f'<td class="spark">{sparkline(o, 100, 28)}</td></tr>')
    fields = sorted({o["field"] for o in OBJECTS})
    opts = "".join(f'<option value="{esc(f)}">{esc(f)} ({sum(1 for o in OBJECTS if o["field"] == f)})</option>' for f in fields)

    def th(label, key=None, num=False, title="", pin=False):
        classes = " ".join(x for x in ("num" if num else "", "pin" if pin else "") if x)
        cls = f' class="{classes}"' if classes else ""
        tt = f' title="{esc(title)}"' if title else ""
        if key is None:
            return f'<th{cls}{tt} scope="col">{label}</th>'
        return f'<th{cls}{tt} scope="col" aria-sort="none"><button class="sort" type="button" data-col="{key}">{label}</button></th>'

    head = "".join([th("Designation", 0, pin=True), th("Status and kind", 1), th("RA (J2000)", 2, True), th("Dec (J2000)", 3, True), th("Field", 4),
                    th("Discovery", 5, True, "UT date of the first Rubin detection"), th("Disc. mag", 6, True, "AB magnitude and band of the first detection"),
                    th("Peak mag", 7, True, "Brightest nightly mean so far (5σ or more), AB magnitude and band"),
                    th("Host z", 8, True, "Redshift of the likely host galaxy: phot = photometric, spec = spectroscopic"),
                    th("Nights", 9, True, "Nights with at least one Rubin alert"), th("Light curve")])
    body = page_head("Catalogue", "Discoveries",
                     f'The {c["n_objects"]} objects reported to the Transient Name Server so far, with their official status as checked on '
                     f'{esc(max(o["status_checked_utc"] for o in OBJECTS)[:10])}.', wide=True) + f'''
<div class="wrap wide">
<div class="toolbar" id="filters">
<div class="search"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m10.5 10.5 3.5 3.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
<label class="visually-hidden" for="q">Search the catalogue</label><input id="q" type="search" placeholder="Name, field, type, host…" autocomplete="off"></div>
<div class="chips" role="group" aria-label="Filter by status">
<button class="chip" type="button" data-filter="all" aria-pressed="true">All<span class="n">{c["n_objects"]}</span></button>
<button class="chip" type="button" data-filter="confirmed" aria-pressed="false">Confirmed<span class="n">{c["n_confirmed"]}</span></button>
<button class="chip" type="button" data-filter="candidate" aria-pressed="false">Candidates<span class="n">{c["n_candidates"]}</span></button>
<button class="chip" type="button" data-filter="nuclear" aria-pressed="false">Possibly nuclear<span class="n">{c["n_nuclear"]}</span></button>
<button class="chip" type="button" data-filter="hyp" aria-pressed="false">With a research hypothesis<span class="n">{c["n_hypothesis"]}</span></button>
</div>
<label class="visually-hidden" for="field">Field</label><select id="field" class="field"><option value="">All fields</option>{opts}</select>
<span class="count" id="count" aria-live="polite">{c["n_objects"]} objects</span>
</div>
<p class="scroll-hint">Scroll the table sideways for coordinates, dates and magnitudes.</p>
<div class="table-scroll" role="region" aria-label="Catalogue table" tabindex="0"><table class="data tight" id="catalog">
<caption class="visually-hidden">Objects of the catalogue; column headers with a button sort the table</caption>
<thead><tr>{head}</tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<p class="empty" id="empty" hidden>No object matches these filters.</p></div>
<p class="note" style="margin-top:1rem;max-width:60rem">Magnitudes are AB, from Rubin difference imaging, not corrected for extinction. “Candidate” means reported and unclassified; “Confirmed” means classified from a spectrum by the team credited on the object page. The kind given under the status of a candidate is my interpretation, not a classification; the three confidence levels are explained in <a href="{root}methods/#status">Data &amp; Methods</a>.</p>
<div class="btn-row" style="margin-top:1.2rem">
<a class="btn small" href="{root}data/imtc_catalog.csv" download>{ICON_DL} Catalogue (CSV)</a>
<a class="btn small" href="{root}data/imtc_catalog.json" download>{ICON_DL} Catalogue (JSON)</a>
<a class="btn small" href="{root}data/imtc_photometry.csv" download>{ICON_DL} Photometry, all visits (CSV)</a>
<a class="btn small" href="{root}data/imtc_photometry_nightly.csv" download>{ICON_DL} Photometry, nightly means (CSV)</a>
</div>
</div>
'''
    desc = f'Table of the {c["n_objects"]} transients of the IMTC: coordinates, discovery date and magnitude, host redshift, status and light curve.'
    write("discoveries/index.html", layout("discoveries/index.html", "Discoveries", desc, body, active="discoveries/", scripts=("catalog.js",)))


def kv(pairs):
    return '<dl class="kv">' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in pairs if v not in ("", None)) + "</dl>"


def copy_btn(text, label):
    return f'<button class="copy" type="button" data-copy="{esc(text)}" aria-label="Copy {esc(label)}">Copy</button>'


def official_block(o):
    checked = (f'Checked on {esc(o["status_checked_utc"])} UT' + (f' ({esc(o["status_source"])})' if o["status_source"] else "") + "."
               if o["status_checked_utc"] else "Status as recorded when the report was accepted.")
    if o["status"] != "confirmed":
        return (f'<div class="card official"><h3>Official status</h3><p>{badges(o, hyp=False)}</p>'
                f'<p>Reported to the Transient Name Server as an astronomical transient (type as reported: <em>{esc(o["at_type"])}</em>). '
                f'No classification has been reported: the nature of this object is not established.</p><p class="muted" style="font-size:.84rem">{checked}</p></div>')
    cc = o.get("classification_credit") or {}
    z = ""
    if o["redshift"]:
        z = f', redshift z = {esc(o["redshift"])}' + (f' ({esc(o["redshift_type"].split("(")[-1].rstrip(")"))})' if "(" in o.get("redshift_type", "") else "")
    parts = [f'<div class="card official"><h3>Official status</h3><p>{badges(o, hyp=False)}</p>',
             f'<p>Classified as <strong>{esc(o["classification"])}</strong>{z}.</p>']
    code = f'<a href="{ads_url(cc["bibcode"])}" rel="noopener">{esc(cc["bibcode"])}</a>' if cc.get("bibcode") else ""
    if cc.get("group") or cc.get("classifiers"):
        who = ": ".join(esc(x) for x in (cc.get("group", ""), cc.get("classifiers", "")) if x)
        parts.append(f'<p><strong>Classification credit:</strong> {who}.'
                     + (f' Spectrum: {esc(cc["spectrum"])}.' if cc.get("spectrum") else "")
                     + (f' {esc(cc["report"])}' + (f" ({code})" if code else "") + "." if cc.get("report") else (f" Classification report: {code}." if code else "")) + "</p>")
        if cc.get("astronote") and cc.get("astronote_url"):
            parts.append(f'<p>See also {ext(cc["astronote_url"], esc(cc["astronote"]))}.</p>')
    else:
        # status refreshed from the TNS catalogue, credits not copied yet: point to the official page rather than guess
        parts.append("<p>The classification is the work of the team that took the spectrum; their names are on the "
                     + ext(o["tns_url"], "TNS object page") + (f" (classification report {code})" if code else "") + ".</p>")
    parts.append(f'<p class="muted" style="font-size:.84rem">{checked}</p></div>')
    return "".join(parts)


def host_block(o):
    h = o["host"]
    z = ""
    if h["z"] is not None:
        z = f'{fmt_z(h)} <small>{esc(h["z_type"])}; {esc(h["z_source"])}</small>'
    pairs = [("Name", esc(h["name"])), ("Offset", f'{h["sep_arcsec"]:g}″ from the transient' if h["sep_arcsec"] is not None else ""),
             ("Redshift", z or ("not known" if (h["name"] or h["sep_arcsec"] is not None) else "")), ("Notes", esc(h["note"]))]
    if not any(v for _, v in pairs):
        return ""
    return f'<div class="card panel"><h2 class="sub">Host galaxy</h2>{kv(pairs)}</div>'


def links_block(o):
    ra, dec = o["ra_deg"], o["dec_deg"]
    coo = f'{ra:.6f}{"+" if dec >= 0 else "-"}{abs(dec):.6f}'
    layer = FINDER_LAYERS.get(o["tns_name"], "ls-dr10")          # DR10 does not cover the Galactic plane
    hips = "CDS%2FP%2FDSS2%2Fcolor" if layer != "ls-dr10" else "CDS%2FP%2FDESI-Legacy-Surveys%2FDR10%2Fcolor"
    items = [(o["tns_url"], "Transient Name Server", "official object page"),
             (o["certificate_url"], "TNS discovery certificate", f'report No. {o["tns_report_id"]}'),
             (f'https://lasair.lsst.ac.uk/objects/{o["dia_object_id"]}/', "Lasair", "Rubin alert broker page"),
             (f'https://www.legacysurvey.org/viewer?ra={ra:.6f}&dec={dec:.6f}&layer={layer}&zoom=16&mark={ra:.6f},{dec:.6f}', "Legacy Surveys sky viewer", "DECaPS2 images" if layer == "decaps2" else "DR10 images"),
             (f'https://aladin.cds.unistra.fr/AladinLite/?target={ra:.6f}%20{dec:.6f}&fov=0.04&survey={hips}', "Aladin Lite", "interactive sky view"),
             (f'https://simbad.cds.unistra.fr/simbad/sim-coo?Coord={coo.replace("+", "%2B")}&CooFrame=ICRS&Radius=10&Radius.unit=arcsec', "SIMBAD", "objects within 10″"),
             (f'https://ned.ipac.caltech.edu/conesearch?search_type=Near%20Position%20Search&in_csys=Equatorial&in_equinox=J2000&ra={ra:.6f}d&dec={dec:.6f}d&radius=0.25', "NED", "objects within 15″")]
    return ('<div class="card panel"><h2 class="sub">Elsewhere</h2><ul class="links">'
            + "".join(f'<li>{ext(u, esc(t))}<small>{esc(s)}</small></li>' for u, t, s in items) + "</ul></div>")


def cite_block(o):
    year = o["tns_received_utc"][:4]
    if o["discovery_bibcode"]:
        m = re.match(r"\d{4}TNSTR(\d+)", o["discovery_bibcode"])
        num = f"{year}-{m.group(1)}" if m else ""
        rep = (f'{esc(CFG["author_citation"])} {year}, Transient Name Server Discovery Report No. {esc(num)} '
               f'(<a href="{ads_url(o["discovery_bibcode"])}" rel="noopener">{esc(o["discovery_bibcode"])}</a>)')
    else:
        rep = (f'{esc(CFG["author_citation"])} {year}, Transient Name Server AT report No. {esc(o["tns_report_id"])} '
               '(no bibliographic code assigned yet)')
    doi = f', doi:{esc(DOI_CITE)}' if DOI_CITE else ""
    cat = f'{esc(CFG["author_citation"])} {META["lightcurve_as_of"][:4]}, {esc(META["name"])}, version {esc(META["version"])}, entry {esc(o["imtc_id"])}{doi}'
    return f'<div class="card panel"><h2 class="sub">How to cite</h2><p class="note" style="margin-bottom:.5rem">Discovery report: {rep}.</p><p class="note" style="margin:0">This entry: {cat}.</p></div>'


def build_object(o, prev, nxt):
    root = "../../"
    b = band_of(o["discovery_filter"])
    deg = f'{o["ra_deg"]:.6f} {o["dec_deg"]:+.6f}'
    cells = [
        ("RA, Dec (J2000)", f'<span class="mono">{esc(o["ra_hms"])} {esc(o["dec_dms"])}</span>{copy_btn(o["ra_hms"] + " " + o["dec_dms"], "sexagesimal coordinates")}'
                            f'<small><span class="mono">{deg}</span>{copy_btn(deg, "decimal coordinates")}</small>'),
        ("Galactic l, b", f'<span class="mono">{o["gal_l_deg"]:.4f} {o["gal_b_deg"]:+.4f}</span><small>{esc(FIELD_LONG.get(o["field"], o["field"]))}</small>'),
        ("Discovery date", f'<span class="mono">{esc(o["discovery_utc"])} UT</span><small>MJD {o["discovery_mjd"]:.5f}; first Rubin detection</small>'),
        ("Discovery magnitude", f'<span class="mono">{b} = {o["discovery_mag"]:.2f} ± {o["discovery_mag_err"]:.2f}</span><small>AB, {esc(o["instrument"])}</small>'),
        ("Reported to the TNS", f'<span class="mono">{esc(o["tns_received_utc"])} UT</span><small>report No. {esc(o["tns_report_id"])}, by {esc(o["reporter"])}</small>'),
        ("Discovery report", (f'<a href="{ads_url(o["discovery_bibcode"])}" rel="noopener" class="mono">{esc(o["discovery_bibcode"])}</a>' if o["discovery_bibcode"]
                              else '<span class="muted">bibliographic code not assigned yet</span>')),
        ("Rubin identifier", f'<span class="mono">{esc(o["internal_name"])}</span>'),
        ("Other names", esc(", ".join(o["other_names"])) or '<span class="muted">none</span>'),
    ]
    facts = '<dl class="card factgrid">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in cells) + "</dl>"
    phot = kv([
        ("Rubin alerts", f'{o["n_alerts"]} on {n_word(o["n_nights"], "night")}'),
        ("Visits", f'{o["n_visits"]} <small>alerts plus forced photometry</small>'),
        ("Bands", esc(" ".join(o["bands"]))),
        ("First alert", f'<span class="mono">{esc(o["first_alert_utc"][:16])}</span>'),
        ("Last alert", f'<span class="mono">{esc(o["last_alert_utc"][:16])}</span>'),
        ("Brightest", (f'<span class="mono">{esc(o["peak_band"])} = {o["peak_mag"]:.2f}</span> <small>nightly mean, {esc(o["peak_utc"][:10])}</small>' if o["peak_mag"] is not None else "")),
        ("Latest", (f'<span class="mono">{esc(o["last_band"])} = {o["last_mag"]:.2f}</span> <small>nightly mean, {esc(o["last_utc"][:10])}</small>' if o["last_mag"] is not None else "")),
    ])
    hyp = ""
    if o["hypothesis"]:
        hyp = (f'<div class="hyp"><div class="hyp-tag">{HYP_ICON}Research hypothesis · not verified</div><p>{esc(o["hypothesis"])}</p>'
               f'<p class="hyp-foot">This is my reading of the data, not a classification. Absolute magnitudes follow the <a href="{root}methods/#absmag">convention given in Data &amp; Methods</a> '
               'and assume the host redshift quoted on this page.</p></div>')
    later = ""
    if o["later_reports"]:
        def later_item(r):
            name = f' ({esc(r["name"])})' if r.get("name") else ""                    # empty when the group kept the Rubin identifier
            number = f', report No. {esc(r["report_id"])}' if r.get("report_id") else ""
            return (f'<li><strong>{esc(r["group"])}</strong>{name}{number}, received {esc(r["received_utc"])} UT'
                    f'<small>{esc(r["note"])}</small></li>')
        later = ('<div class="card panel"><h2 class="sub">Later reports by other groups</h2><ul class="links">'
                 + "".join(later_item(r) for r in o["later_reports"]) + "</ul></div>")
    report = (f'<div class="card panel"><h2 class="sub">Discovery report as submitted</h2><p class="note">Sent to the TNS on {esc(date_long(o["tns_received_utc"]))} and reproduced unedited. '
              'Later data may have superseded some statements.</p>'
              f'<div class="report"><div><h3>Remarks</h3><p class="quote">{esc(o["remarks"])}</p></div>'
              f'<div><h3>Last non-detection</h3><p class="quote">{esc(o["non_detection_remarks"])}</p></div></div></div>')
    finder = finder_figure(o, root)
    host = host_block(o)
    if finder and host:
        field = f'<div class="pair"><div class="card panel"><h2 class="sub">Field</h2>{finder}</div>{host}</div>'
    else:
        field = (f'<div class="card panel" style="max-width:26rem"><h2 class="sub">Field</h2>{finder}</div>' if finder else "") + host
    pager = '<nav class="pager" aria-label="Other objects">'
    if prev:
        pager += f'<a href="{obj_url(root, prev)}"><small>← Previous</small>{esc(prev["designation"])}</a>'
    if nxt:
        pager += f'<a class="next" href="{obj_url(root, nxt)}"><small>Next →</small>{esc(nxt["designation"])}</a>'
    pager += "</nav>"
    body = f'''<div class="wrap obj-head">
<p class="crumbs"><a href="{root}discoveries/">Discoveries</a> / {esc(o["imtc_id"])}</p>
<h1>{esc(o["designation"])}</h1>
<p class="kind">{esc(o["kind"])}</p>
{badges(o)}
<p class="lede">{esc(o["summary"])}</p>
</div>
<div class="wrap">
{facts}
<div class="obj-grid" style="margin-top:1.25rem">
<div class="stack">
{lc_figure(o, root, wide=(640, 340))}
{hyp}
{field}
</div>
<div class="stack">
{official_block(o)}
<div class="card panel"><h2 class="sub">Rubin photometry</h2>{phot}</div>
{links_block(o)}
{cite_block(o)}
</div>
</div>
<div class="stack" style="margin-top:1.25rem">
{report}
{later}
</div>
{pager}
</div>
'''
    desc = f'{o["designation"]}: {o["kind"].lower()} at {o["ra_hms"]} {o["dec_dms"]} (J2000). {o["summary"]}'
    if len(desc) > 300:
        desc = desc[:297].rsplit(" ", 1)[0] + "…"
    path = f'objects/{o["tns_name"]}/index.html'
    write(path, layout(path, f'{o["designation"]} · {o["kind"]}', desc, body, active="discoveries/", scripts=("lightcurve.js",)))


# ------------------------------------------------------------------------------ texts with markers
CATALOG_COLUMNS = [
    ("imtc_id", "Identifier in this catalogue, in order of reception by the TNS"),
    ("designation", "Official TNS designation with its prefix (AT: unclassified; SN: classified supernova)"),
    ("tns_name", "TNS name without prefix"),
    ("status", "confirmed (spectroscopic classification published on the TNS) or candidate"),
    ("classification", "TNS object type, when classified"),
    ("redshift", "Redshift published on the TNS, when classified"),
    ("redshift_type", "How that redshift was obtained"),
    ("kind", "Short description used on the site; for candidates this is an interpretation, not a classification"),
    ("possibly_nuclear", "yes when reported under the TNS type NUC (coincident with a galaxy centre)"),
    ("ra_deg, dec_deg", "J2000 position in decimal degrees, as reported"),
    ("ra_hms, dec_dms", "The same position in sexagesimal form"),
    ("gal_l_deg, gal_b_deg", "Galactic longitude and latitude in degrees"),
    ("field", "Rubin deep-drilling field, or Wide survey"),
    ("discovery_utc, discovery_mjd", "Time of the first Rubin detection (UTC, and MJD in UTC)"),
    ("discovery_mag, discovery_mag_err", "AB magnitude of the first detection and its 1-sigma error"),
    ("discovery_filter", "Band of the first detection"),
    ("instrument", "Instrument, as named by the TNS"),
    ("at_type", "Type under which the object was reported (PSN: possible supernova; NUC: possibly nuclear)"),
    ("reporter, data_source", "Reporter and discovery data source, as recorded by the TNS"),
    ("tns_report_id, tns_received_utc", "Number of the TNS discovery report and time of reception (UTC)"),
    ("discovery_bibcode", "Bibliographic code of the TNS discovery report, when assigned"),
    ("internal_name, dia_object_id", "Rubin designation (LSST-AP-DO-…) and the diaObjectId it contains"),
    ("other_names", "Names given by other groups who reported the same object later"),
    ("n_alerts", "Number of Rubin alerts (detections) in the photometry file"),
    ("n_visits", "Number of exposures with a measurement (alerts plus forced photometry)"),
    ("n_nights", "Number of nights with at least one alert"),
    ("bands", "Bands with at least one measurement"),
    ("first_alert_utc, last_alert_utc", "Times of the first and last alerts (UTC)"),
    ("peak_mag, peak_band, peak_utc", "Brightest nightly mean so far, among those at 5σ or more: AB magnitude, band and time"),
    ("host_name", "Catalogued name of the likely host galaxy, when it has one"),
    ("host_sep_arcsec", "Angular offset between the transient and the host centre"),
    ("host_z, host_z_err, host_z_type, host_z_source", "Host redshift, its error, its kind (photometric or spectroscopic) and its source"),
    ("hypothesis", "Research hypothesis: an unverified interpretation"),
    ("tns_url, certificate_url", "Official TNS object page and discovery certificate"),
    ("status_checked_utc", "When the official status was last read from the TNS"),
    ("photometry_file", "Path of the per-visit photometry of this object"),
    ("lightcurve_as_of", "Date at which the photometry was downloaded"),
]
PHOTOMETRY_COLUMNS = [
    ("tns_name, dia_object_id", "TNS name and Rubin diaObjectId"),
    ("visit", "Rubin visit (exposure) identifier"),
    ("band", "LSST band: u, g, r, i, z or y"),
    ("mjd_tai", "Mid-exposure time, MJD in TAI as distributed by Rubin"),
    ("utc", "The same time in UTC (TAI − 37 s)"),
    ("flux_njy, flux_err_njy", "Difference-image PSF flux and its 1-sigma error, in nJy"),
    ("snr", "Signal-to-noise ratio"),
    ("mag_ab, mag_err", "AB magnitude and error, when the signal-to-noise ratio is at least 3"),
    ("limit_3sigma_mag", "3-sigma upper limit (AB), when it is below 3"),
    ("kind", "alert (the measurement triggered an alert) or forced (forced photometry at the object position)"),
    ("reliability", "Real/bogus score of the detection given by the Rubin pipeline, between 0 and 1 (alerts only)"),
    ("outlier", "1 when the measurement is set aside as an outlier (see Methods): more than 5σ from the median of its night and band (nights of five visits or more), or a forced measurement more than five times brighter than any alert of the object in a visit that issued no alert; it is left out of the nightly mean"),
]
NIGHTLY_COLUMNS = [
    ("tns_name", "TNS name"),
    ("night", "Date of the night (UTC date of its start in Chile)"),
    ("band", "LSST band"),
    ("mjd_utc, utc", "Weighted mean time of the measurements"),
    ("n_visits, n_alerts", "Number of exposures averaged, and how many of them triggered an alert"),
    ("n_rejected", "Number of exposures of that night and band left out of the mean as outliers"),
    ("flux_njy, flux_err_njy", "Inverse-variance weighted mean flux and its error, in nJy"),
    ("snr", "Signal-to-noise ratio of the mean"),
    ("mag_ab, mag_err", "AB magnitude and error, when the signal-to-noise ratio is at least 3"),
    ("limit_3sigma_mag", "3-sigma upper limit (AB), when it is below 3"),
]


def dict_table(which):
    cols, path = {"catalog": (CATALOG_COLUMNS, "imtc_catalog.csv"), "photometry": (PHOTOMETRY_COLUMNS, "imtc_photometry.csv"),
                  "nightly": (NIGHTLY_COLUMNS, "imtc_photometry_nightly.csv")}[which]
    with open(os.path.join(ROOT, "data", path), encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    documented = [c.strip() for names, _ in cols for c in names.split(",")]
    if documented != header:
        sys.exit(f"data dictionary of {path} is out of date: {sorted(set(header) ^ set(documented))} / order differs")
    rows = "".join(f'<tr><td class="mono">{esc(names)}</td><td class="wrapok">{esc(text)}</td></tr>' for names, text in cols)
    return (f'<div class="table-scroll" style="max-width:52rem"><table class="data"><caption class="visually-hidden">Columns of {esc(path)}</caption>'
            f'<thead><tr><th scope="col">Column</th><th scope="col">Meaning</th></tr></thead><tbody>{rows}</tbody></table></div>')


def file_info(rel):
    full = os.path.join(ROOT, rel)
    size = os.path.getsize(full)
    txt = f"{size / 1024:.0f} kB" if size < 1024 * 1024 else f"{size / 1024 / 1024:.1f} MB"
    if rel.endswith(".csv"):
        with open(full, encoding="utf-8") as fh:
            txt = f"{sum(1 for _ in fh) - 1} rows, {txt}"
    return txt


def downloads_block(root):
    files = [("data/imtc_catalog.csv", "Catalogue (CSV)", "one row per object"),
             ("data/imtc_catalog.json", "Catalogue (JSON)", "the same, with the report remarks, host notes and classification credits"),
             ("data/imtc_photometry.csv", "Photometry, per visit (CSV)", "every Rubin measurement of every object"),
             ("data/imtc_photometry_nightly.csv", "Photometry, nightly means (CSV)", "the points plotted on this site")]
    items = "".join(f'<li><a href="{root}{rel}" download>{esc(label)}</a><small>{esc(what)} · {esc(file_info(rel))}</small></li>' for rel, label, what in files)
    return (f'<ul class="links" style="max-width:40rem">{items}<li>Per-object photometry<small>data/photometry/&lt;name&gt;.csv, linked from each object page</small></li></ul>'
            '<p class="note" style="margin-top:.8rem">CSV files are UTF-8 with a header row and empty cells for missing values.</p>')


def cite_text():
    doi = DOI_CITE
    where = f"doi:{doi}" if doi else CFG["base_url"].rstrip("/") + "/"
    year = META["lightcurve_as_of"][:4]
    first, last = CFG["author"].split(" ", 1)
    plain = f'{CFG["author_citation"]} {year}, The {CFG["site_title"]} (IMTC), version {META["version"]}, {where}'
    bib = ("@misc{imtc_" + year + ",\n" f"  author  = {{{last}, {first}}},\n" f"  title   = {{The {CFG['site_title']} (IMTC)}},\n"
           f"  year    = {{{year}}},\n" f"  version = {{{META['version']}}},\n"
           + (f"  doi     = {{{doi}}},\n" if doi else f"  url     = {{{CFG['base_url'].rstrip('/')}/}},\n") + "}")
    nodoi = "" if doi else '<p class="note">The catalogue has no DOI yet; one will be added when a version is archived.</p>'
    if DOI_VERSION and DOI_ALL and DOI_VERSION != DOI_ALL:
        nodoi = (f'<p class="note">This DOI is the one of version {esc(META["version"])}, archived on Zenodo. To refer to the catalogue whatever its version, use '
                 f'<a href="https://doi.org/{esc(DOI_ALL)}">doi:{esc(DOI_ALL)}</a>, which always leads to the latest version.</p>')
    return (f'<p>If you use the catalogue, please cite it as:</p><p class="quote">{esc(plain)}</p><pre class="quote">{esc(bib)}</pre>{nodoi}'
            '<p>For an individual object, please cite its TNS discovery report as well (given on the object page), and the classification report '
            'of the team who classified it when there is one. The photometry is Rubin Observatory data: please also cite the Rubin references listed in the credits below.</p>')


def strip_comments(text):
    return re.sub(r"<!--.*?-->\s*", "", text, flags=re.S)


def photometry_check():
    """Sentence of the Methods page comparing the scatter of repeated visits with the quoted errors."""
    groups, far, total = {}, 0, 0
    with open(os.path.join(ROOT, "data", "imtc_photometry.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            total += 1
            if r["outlier"]:
                far += 1                      # flagged by build_catalog.py and left out of the nightly means
                continue
            night = int(round(float(r["mjd_tai"]) - 0.2))
            groups.setdefault((r["tns_name"], night, r["band"]), []).append((float(r["flux_njy"]), float(r["flux_err_njy"])))
    chi = []
    for g in groups.values():
        if len(g) >= 5:
            w = [1 / e ** 2 for _, e in g]
            mean = sum(wi * f for wi, (f, _) in zip(w, g)) / sum(w)
            chi.append(sum(((f - mean) / e) ** 2 for f, e in g) / (len(g) - 1))
    if not chi:
        return ""
    chi.sort()
    median = chi[len(chi) // 2] if len(chi) % 2 else (chi[len(chi) // 2 - 1] + chi[len(chi) // 2]) / 2
    outliers = ("No measurement was flagged as an outlier." if far == 0
                else f"{'One measurement' if far == 1 else n_word(far, 'measurement')} out of {total} {'was' if far == 1 else 'were'} flagged as "
                     f"{'an outlier' if far == 1 else 'outliers'} and left out.")
    return (f"<p>As a consistency check, in the {len(chi)} night-and-band groups with five visits or more the scatter of the single measurements "
            f"{'agrees with' if 0.7 <= median <= 1.5 else 'can be compared with'} the quoted errors (median reduced χ² = {median:.2f}). {outliers}</p>")


def fill(text, root, extra=None):
    c = counts()
    values = {"root": root, "hyp_icon": HYP_ICON, "as_of": META["lightcurve_as_of"], "version": META["version"], "photometry_check": photometry_check()}
    values.update({k: str(v) for k, v in c.items()})
    values.update(extra or {})

    def rep(m):
        key = m.group(1)
        if key.startswith("lc:"):
            o = BY_NAME[key[3:]]
            return lc_figure(o, root, more=True)
        if key.startswith("link:"):
            o = BY_NAME[key[5:]]
            return f'<a href="{obj_url(root, o)}">{esc(o["designation"])}</a>'
        if key.startswith("badges:"):
            return badges(BY_NAME[key[7:]])
        if key.startswith("dict:"):
            return dict_table(key[5:])
        if key not in values:
            sys.exit(f"unknown marker {{{{{key}}}}}")
        return values[key]

    return re.sub(r"\{\{([A-Za-z0-9_:]+)\}\}", rep, strip_comments(text))


def content(name):
    with open(os.path.join(TOOLS, "content", name), encoding="utf-8") as fh:
        return fh.read()


REFERENCES = [
    ("Firth, R. E., et al. 2015, MNRAS, 446, 3895", "https://doi.org/10.1093/mnras/stu2314"),
    ("Miller, A. A., et al. 2020, ApJ, 902, 47", "https://doi.org/10.3847/1538-4357/abb13b"),
    ("Zou, F., et al. 2022, ApJS, 262, 15", "https://doi.org/10.3847/1538-4365/ac7bdf"),
]


def build_research():
    root = "../"
    text = fill(content("research.html"), root)
    toc = []

    def header(m):
        attrs = m.group(1)
        aid = re.search(r'id="([^"]+)"', attrs).group(1)
        title = html.unescape(re.search(r'data-title="([^"]+)"', attrs).group(1))
        obj = re.search(r'data-object="([^"]+)"', attrs)
        b = badges(BY_NAME[obj.group(1)]) if obj else ""
        toc.append(f'<li><a href="#{aid}">{esc(title)}</a>{b}</li>')
        return f'<article class="article" id="{aid}"><header>{b}<h2>{esc(title)}</h2></header>'

    text = re.sub(r"<article([^>]*)>", header, text)
    refs = "".join(f'<li>{ext(u, esc(t))}</li>' for t, u in REFERENCES)
    body = page_head("Research", "Research notes",
                     "Short notes on the most interesting objects of the catalogue. Each one separates what has been measured, what is official, and what is only my hypothesis.") + f'''
<div class="wrap">
<div class="card panel" style="max-width:52rem"><h2 class="sub">Contents</h2><ul class="toc">{"".join(toc)}</ul></div>
{text}
<div class="prose"><h2 id="references">References</h2><ul>{refs}</ul>
<p class="note">Sources of the catalogues and services used are listed in <a href="{root}methods/#credits">Data &amp; Methods</a>.</p></div>
</div>
'''
    desc = "Research notes on the objects of the IMTC: an early Type Ia supernova, nuclear transient candidates, long-lived and very blue transients."
    write("research/index.html", layout("research/index.html", "Research notes", desc, body, active="research/", scripts=("lightcurve.js",)))


def build_methods():
    root = "../"
    text = fill(content("methods.html"), root, {"downloads": downloads_block(root), "cite": cite_text()})
    body = page_head("Data & Methods", "Data and methods",
                     "Where the data come from, how candidates are selected and reported, what the files contain, and what the catalogue cannot tell you.") + f'<div class="wrap">{text}</div>'
    desc = "Sources, selection, photometry conventions, limitations, data dictionary, downloads and credits of the Idov Mamane Transient Catalog."
    write("methods/index.html", layout("methods/index.html", "Data and methods", desc, body, active="methods/"))


def build_certificates():
    root = "../"
    rows = []
    for o in OBJECTS:
        bib = (f'<a href="{ads_url(o["discovery_bibcode"])}" rel="noopener">{esc(o["discovery_bibcode"])}</a>' if o["discovery_bibcode"] else '<span class="muted">not assigned yet</span>')
        rows.append(f'<tr><td><a class="name" href="{obj_url(root, o)}">{esc(o["designation"])}</a></td>'
                    f'<td class="num">{esc(o["tns_report_id"])}</td><td class="num">{esc(o["tns_received_utc"])}</td>'
                    f'<td class="num">{esc(o["discovery_utc"])}</td><td class="mono">{bib}</td>'
                    f'<td>{ext(o["certificate_url"], "Certificate")}</td></tr>')
    body = page_head("Certificates", "TNS discovery certificates",
                     "For each accepted report, the Transient Name Server issues a discovery certificate. The links below open the official ones, on the TNS itself.") + f'''
<div class="wrap">
<div class="prose"><p>A certificate records who reported an object first, when, and with what data. It does not say what the object is: classification is a separate step that requires a spectrum. All {len(OBJECTS)} reports below were submitted under the name {esc(CFG["author"])}, with Rubin as the discovery data source.</p></div>
<div class="table-scroll" style="margin-top:1.25rem"><table class="data">
<caption class="visually-hidden">Discovery reports and certificates</caption>
<thead><tr><th scope="col">Designation</th><th scope="col" class="num">TNS report No.</th><th scope="col" class="num">Received (UT)</th><th scope="col" class="num">Discovery date (UT)</th><th scope="col">Discovery report</th><th scope="col">Official certificate</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="note" style="margin-top:1rem">Bibliographic codes are assigned by the TNS and indexed by the NASA Astrophysics Data System some time after a report; the reports of December 2026 did not have one yet when this page was built.</p>
</div>
'''
    desc = f'Links to the official Transient Name Server discovery certificates of the {len(OBJECTS)} objects of the IMTC, with report numbers and dates.'
    write("certificates/index.html", layout("certificates/index.html", "TNS discovery certificates", desc, body, active="certificates/"))


def build_about():
    root = "../"
    if CFG.get("contact_email"):
        contact = f'<p>Write to <a href="mailto:{esc(CFG["contact_email"])}">{esc(CFG["contact_email"])}</a>.</p>'
    elif CFG.get("repo_url"):
        contact = (f'<p>The simplest way to reach me is to open an issue on the {ext(CFG["repo_url"].rstrip("/") + "/issues", "repository of this catalogue")}; '
                   'corrections to the data are tracked there as well.</p>')
    else:
        contact = ""
    ids = [f'<li>Transient Name Server reporter name: <span class="mono">{esc(CFG["author"])}</span></li>']
    if CFG.get("orcid"):
        ids.append(f'<li>ORCID: {ext("https://orcid.org/" + CFG["orcid"], esc(CFG["orcid"]))}</li>')
    if CFG.get("github_profile"):
        ids.append(f'<li>GitHub: {ext(CFG["github_profile"], esc(CFG["github_profile"].split("//")[-1]))}</li>')
    if DOI_CITE:
        ids.append(f'<li>Catalogue DOI: {ext("https://doi.org/" + (DOI_ALL or DOI_CITE), esc(DOI_ALL or DOI_CITE))}</li>')
    text = fill(content("about.html"), root, {"contact": contact, "identifiers": "<ul>" + "".join(ids) + "</ul>"})
    body = page_head("About", "About this catalogue", f'An independent project by {esc(CFG["author"])}.') + f'<div class="wrap">{text}</div>'
    desc = f'About the Idov Mamane Transient Catalog and its author, {CFG["author"]}, an independent researcher reporting Rubin Observatory transients.'
    write("about/index.html", layout("about/index.html", "About", desc, body, active="about/"))


def build_atlas():
    root = "../"
    data = [{"name": o["tns_name"], "designation": o["designation"], "ra": o["ra_deg"], "dec": o["dec_deg"], "cls": status_class(o), "kind": o["kind"],
             "field": o["field"], "url": obj_url(root, o)} for o in OBJECTS]
    items = "".join(f'<li><button type="button" data-name="{esc(o["tns_name"])}">{shape_icon(status_class(o))}{esc(o["designation"])}<span class="f">{esc(o["field"])}</span></button></li>'
                    for o in sorted(OBJECTS, key=lambda o: o["tns_name"]))
    panels = []
    for f in FIELDS:
        members = [o for o in OBJECTS if o["field"] == f["name"]]
        if members:
            panels.append('<div class="card">' + charts.field_panel(members, f["name"], size=300, link=lambda o: obj_url(root, o)) + "</div>")
    body = page_head("Sky Atlas", "Sky Atlas", "Where the objects are, on an interactive map of the sky and field by field.") + f'''
<div class="wrap">
<section aria-label="Interactive sky map">
<div class="card atlas-live">
<div id="aladin" data-script="{esc(CFG["aladin_script"])}" data-survey="{esc(CFG["aladin_survey"])}" data-survey-wide="{esc(CFG["aladin_survey_wide"])}"><p class="atlas-msg" id="aladin-msg">The interactive map needs JavaScript and a connection to the CDS servers. The static maps below show the same positions.</p></div>
<div class="atlas-side"><h2>Objects</h2><ul class="atlas-list" id="atlas-list"><li><button type="button" data-home>Whole sky</button></li>{items}</ul></div>
</div>
<p class="fig-cap">Interactive map: Aladin Lite (CDS, Strasbourg). The whole-sky view uses DSS2 colour images; choosing an object in the list centres the map on it and switches to the deeper DESI Legacy Surveys DR10 images. All these images predate the transients, which are therefore not visible: the markers show their positions.</p>
</section>
<section class="section" aria-label="Static maps">
<div class="section-head"><h2>All sky</h2>{map_legend()}</div>
<figure class="card fig" style="margin:0">{sky_map()}
<figcaption class="fig-cap">Equatorial coordinates (J2000), plate carrée projection centred on RA 4 h. Rings group the objects of one field.</figcaption></figure>
</section>
<section class="section" aria-label="Fields">
<div class="section-head"><h2>Field by field</h2><p>North is up and east to the left. Each name is a link.</p></div>
<div class="fields">{"".join(panels)}</div>
<p class="note" style="margin-top:1rem">Coordinates of every object are in the <a href="{root}discoveries/">catalogue table</a> and in the <a href="{root}methods/#downloads">data files</a>.</p>
</section>
</div>
<script type="application/json" id="atlas-data">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>
'''
    desc = f'Interactive sky map (Aladin Lite) and field charts of the {len(OBJECTS)} transients of the IMTC.'
    write("atlas/index.html", layout("atlas/index.html", "Sky Atlas", desc, body, active="atlas/", scripts=("atlas.js",)))


RUBIN_REFS = [
    ("NSF-DOE Vera C. Rubin Observatory (2026), Legacy Survey of Space and Time Prompt Products", "10.71929/rubin/3020138", "isDerivedFrom"),
    ("NSF-DOE Vera C. Rubin Observatory (2026), Alert Production with the Vera C. Rubin Observatory", "10.71929/rubin/3019817", "cites"),
    ("SLAC National Accelerator Laboratory & NSF-DOE Vera C. Rubin Observatory (2025), The LSST Camera (LSSTCam)", "10.71929/rubin/2571927", "cites"),
]
KEYWORDS = ["transients", "supernovae", "time-domain astronomy", "light curves", "Vera C. Rubin Observatory", "LSST", "Transient Name Server"]


def catalogue_abstract():
    """One paragraph describing the release, with its counts taken from the data."""
    c = counts()
    full = lambda d: f"{int(d[8:10])} {datetime.date(int(d[:4]), int(d[5:7]), 1):%B} {d[:4]}"
    conf = [o for o in OBJECTS if o["status"] == "confirmed"]
    conf_txt = ""
    if len(conf) == 1:
        conf_txt = (f' One of them, {conf[0]["designation"]}, has been classified from a spectrum by another team ({conf[0]["classification"]}); '
                    f'the other {c["n_candidates"]} are unclassified candidates.')
    elif conf:
        named = ", ".join(f'{o["designation"]}: {o["classification"]}' for o in conf)
        conf_txt = f' {len(conf)} of them have been classified from spectra by other teams ({named}); the other {c["n_candidates"]} are unclassified candidates.'
    else:
        conf_txt = " None has been classified yet: all are unclassified candidates."
    return (f'The {CFG["site_title"]} (IMTC) lists the astronomical transients found by {CFG["author"]} in the public alert stream of the '
            f'NSF-DOE Vera C. Rubin Observatory and reported to the IAU Transient Name Server (TNS) between {full(c["first_report"])} and '
            f'{full(c["last_report"])}: {c["n_objects"]} objects in version {META["version"]}.{conf_txt} '
            'For each object the catalogue gives the TNS designation and report number, the position, the discovery date and magnitude, '
            'the Rubin light curve (per visit and nightly means; AB magnitudes from difference-image PSF fluxes), what is known of the host galaxy, '
            'and the discovery report as submitted. Three levels of confidence are kept apart: confirmed (classified from a spectrum, with credit to '
            'the classifiers), candidate (reported, unclassified) and research hypothesis (an unverified interpretation by the author). '
            'The catalogue has not been peer reviewed.')


def md_table(cols):
    return "| Column | Meaning |\n|---|---|\n" + "\n".join(f"| `{names.replace(', ', '`, `')}` | {text} |" for names, text in cols) + "\n"


def yaml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build_repo_files():
    """Files of the repository that must agree with the data: data/README.md, CITATION.cff and .zenodo.json."""
    base = CFG["base_url"].rstrip("/") + "/"
    doi, orcid = DOI_CITE, CFG.get("orcid", "")
    first, last = CFG["author"].split(" ", 1)
    abstract = catalogue_abstract()

    readme = f'''# IMTC data files

{META["title"]}

Version {META["version"]} ({META["release_date"]}) · {n_word(META["n_objects"], "object")} · light curves as of {META["lightcurve_as_of"]}

This file is written by `tools/build_site.py`; the same column descriptions appear on the
[Data & Methods]({base}methods/#downloads) page.

| File | Content |
|---|---|
| `imtc_catalog.csv` | one row per object |
| `imtc_catalog.json` | the same, with the report remarks, host notes and classification credits |
| `imtc_photometry.csv` | every Rubin measurement of every object, one row per visit |
| `imtc_photometry_nightly.csv` | nightly inverse-variance weighted means per band: the points plotted on the site |
| `photometry/<tns_name>.csv` | per-object copy of the per-visit rows |

CSV files are UTF-8 with a header row and empty cells for missing values. Times are UTC unless a column name
says TAI. Magnitudes are AB, from difference-image PSF fluxes, and are not corrected for Galactic extinction.
Errors are 1-sigma and statistical only.

## Three levels of confidence

- **confirmed**: the object has a spectroscopic classification published on the TNS. The classification is the
  work of the team credited in `imtc_catalog.json` (`classification_credit`), not of this catalogue.
- **candidate**: the object was reported to the TNS and has no classification. Its `kind` is a short description,
  not a classification.
- **research hypothesis**: the `hypothesis` column is an unverified interpretation by the author.

## Columns of `imtc_catalog.csv`

{md_table(CATALOG_COLUMNS)}
## Columns of `imtc_photometry.csv` and `photometry/<tns_name>.csv`

{md_table(PHOTOMETRY_COLUMNS)}
## Columns of `imtc_photometry_nightly.csv`

{md_table(NIGHTLY_COLUMNS)}
## Sources and licence

The measurements come from the public alert stream of the NSF-DOE Vera C. Rubin Observatory, downloaded from
the ALeRCE broker; the official names, types and report numbers come from the Transient Name Server. Please
credit them as described on the [Data & Methods]({base}methods/#credits) page, in particular:

{"".join(f"- {text}, https://doi.org/{d}" + chr(10) for text, d, _ in RUBIN_REFS)}
The catalogue compilation, the notes and the derived tables are released under the
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) licence. The underlying
measurements remain under the terms of their providers. How to cite: see `CITATION.cff` at the root of the
repository, or the [Data & Methods]({base}methods/#cite) page.
'''
    write("data/README.md", readme)

    cff = ["# Written by tools/build_site.py from tools/site_config.json and tools/sources/release.json. Do not edit by hand.",
           "cff-version: 1.2.0",
           'message: "If you use this catalogue, please cite it as below, together with the TNS discovery report of each object you use."',
           f"title: {yaml_str(META['title'])}", "type: dataset", "authors:",
           f"  - family-names: {yaml_str(last)}", f"    given-names: {yaml_str(first)}", f"    affiliation: {yaml_str(CFG['author_status'])}"]
    if orcid:
        cff.append(f'    orcid: "https://orcid.org/{orcid}"')
    cff += [f"version: {yaml_str(META['version'])}", f"date-released: {yaml_str(META['release_date'])}"]
    if doi:
        cff.append(f"doi: {yaml_str(doi)}")
    if DOI_VERSION and DOI_ALL and DOI_VERSION != DOI_ALL:
        cff += ["identifiers:", "  - type: doi", f"    value: {yaml_str(DOI_VERSION)}", f"    description: {yaml_str('Version ' + META['version'])}",
                "  - type: doi", f"    value: {yaml_str(DOI_ALL)}", '    description: "All versions; resolves to the latest one"']
    cff += ["license: CC-BY-4.0", f"url: {yaml_str(base)}"]
    if CFG.get("repo_url"):
        cff.append(f"repository-code: {yaml_str(CFG['repo_url'])}")
    cff += [f"abstract: {yaml_str(abstract)}", "keywords:"] + [f"  - {yaml_str(k)}" for k in KEYWORDS]
    write("CITATION.cff", "\n".join(cff) + "\n")

    creator = {"name": f"{last}, {first}", "affiliation": CFG["author_status"]}
    if orcid:
        creator["orcid"] = orcid
    zen = {"title": META["title"], "upload_type": "dataset", "version": META["version"], "creators": [creator],
           "description": "<p>" + esc(abstract) + "</p><p>Website, with light curves, sky maps and methods: " + f'<a href="{esc(base)}">{esc(base)}</a>.</p>',
           "access_right": "open", "license": "cc-by-4.0", "language": "eng", "keywords": KEYWORDS,
           "notes": ("Not peer reviewed. The search method and the checks made before each report are described on the "
                     "Data & Methods page of the website."),
           "related_identifiers": [{"identifier": base, "relation": "isDocumentedBy", "scheme": "url"}]
                                  + [{"identifier": d, "relation": rel, "scheme": "doi"} for _, d, rel in RUBIN_REFS],
           "references": [f"{text}, https://doi.org/{d}" for text, d, _ in RUBIN_REFS]}
    write(".zenodo.json", json.dumps(zen, indent=2, ensure_ascii=False) + "\n")

    # the figures quoted at the top of README.md, between two markers
    readme_path = os.path.join(ROOT, "README.md")
    if os.path.exists(readme_path):
        with open(readme_path, encoding="utf-8") as fh:
            text = fh.read()
        a, b = "<!-- status:start -->", "<!-- status:end -->"
        if a in text and b in text:
            c = counts()
            conf = [o for o in OBJECTS if o["status"] == "confirmed"]
            line = (f'Version {META["version"]} ({META["release_date"]}): **{n_word(c["n_objects"], "object")}** reported, '
                    f'**{c["n_confirmed"]} classified** from a spectrum'
                    + (" (" + ", ".join(f'{o["designation"]}, {o["classification"]}' for o in conf) + ")" if conf else "")
                    + f', **{c["n_candidates"]} unclassified** {"candidate" if c["n_candidates"] == 1 else "candidates"}. '
                    f'Light curves as of {META["lightcurve_as_of"]}.'
                    + (f' DOI: [{doi}](https://doi.org/{doi}).' if doi else ""))
            text = text[:text.index(a) + len(a)] + "\n" + line + "\n" + text[text.index(b):]
            write("README.md", text)


def build_misc():
    body = page_head("Error 404", "Page not found", "This address does not exist. The catalogue is one click away.",
                     '<div class="btn-row" style="margin-top:1.4rem"><a class="btn primary" href="/discoveries/">Browse the catalogue</a><a class="btn" href="/">Home</a></div>')
    write("404.html", layout("404.html", "Page not found", "Page not found.", body, absolute=True, index=False))
    redirect = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Objects · IMTC</title><meta name="robots" content="noindex">'
                '<meta http-equiv="refresh" content="0; url=../discoveries/"><link rel="canonical" href="' + esc(CFG["base_url"].rstrip("/")) + '/discoveries/"></head>'
                '<body><p>The list of objects is on the <a href="../discoveries/">Discoveries</a> page.</p></body></html>\n')
    write("objects/index.html", redirect)
    base = CFG["base_url"].rstrip("/")
    urls = [p for p in WRITTEN if p.endswith("index.html") and p != "objects/index.html"]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in urls:
        sm.append(f'<url><loc>{esc(base + "/" + p[:-10])}</loc><lastmod>{META["lightcurve_as_of"]}</lastmod></url>')
    sm.append("</urlset>")
    write("sitemap.xml", "\n".join(sm) + "\n")
    # tools/ holds the scripts and the page templates: nothing there is meant to be found by a search engine
    write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /tools/\n\nSitemap: {base}/sitemap.xml\n")
    write(".nojekyll", "")
    if CFG.get("custom_domain"):
        write("CNAME", CFG["custom_domain"].strip().strip("/") + "\n")
    build_og_card()


def build_og_card():
    """og.html: the 1200 x 630 card whose screenshot is assets/img/og.png (see the README). Not linked, not indexed."""
    sn = BY_NAME.get("2026ajpf") or OBJECTS[0]
    fig = lc_figure(sn, "", title=sn["designation"], sub=f'{sn["kind"]} · Rubin LSSTCam', wide=(480, 300), table=False, cls="card fig hero-fig",
                    caption=f'Rubin photometry, nightly means in the {", ".join(sn["bands"])} bands.')
    host = CFG["base_url"].split("//", 1)[-1].rstrip("/")
    page = f'''<!doctype html>
<html lang="en" data-theme="light"><head><meta charset="utf-8"><title>Preview card · {esc(CFG["site_name"])}</title><meta name="robots" content="noindex">
<link rel="icon" href="assets/img/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="assets/css/site.css">
<style>
html, body {{ margin: 0; }} body {{ width: 1200px; height: 630px; overflow: hidden; background: var(--bg); }}
.og {{ display: grid; grid-template-columns: 1fr 520px; gap: 48px; align-items: center; height: 630px; padding: 0 64px; box-sizing: border-box; }}
.og h1 {{ font: 600 62px/1.06 var(--serif); letter-spacing: -.01em; margin: 14px 0 22px; }}
.og .eyebrow {{ font-size: 15px; }} .og p.lede {{ font-size: 23px; line-height: 1.42; margin: 0; max-width: 30ch; }}
.og .where {{ font: 500 19px var(--mono); color: var(--ink-2); margin-top: 34px; }}
.og .lc-narrow, .og .tip {{ display: none !important; }} .og figure {{ box-shadow: none; }}
</style></head>
<body><div class="og"><div><p class="eyebrow">Independent astronomical research</p><h1>{esc(CFG["site_title"])}</h1>
<p class="lede">Supernova candidates and other transients from Vera C. Rubin Observatory alerts, reported to the IAU Transient Name Server.</p>
<p class="where">{esc(host)}</p></div>{fig}</div></body></html>
'''
    write("og.html", page)


def main():
    build_home()
    build_discoveries()
    for k, o in enumerate(OBJECTS):
        build_object(o, OBJECTS[k - 1] if k > 0 else None, OBJECTS[k + 1] if k + 1 < len(OBJECTS) else None)
    build_atlas()
    build_research()
    build_methods()
    build_certificates()
    build_about()
    build_misc()
    build_repo_files()
    total = sum(os.path.getsize(os.path.join(ROOT, p)) for p in WRITTEN)
    print(f"{len(WRITTEN)} files written ({total / 1024:.0f} kB of HTML and text) for {len(OBJECTS)} objects; base URL {CFG['base_url']}")


if __name__ == "__main__":
    main()
