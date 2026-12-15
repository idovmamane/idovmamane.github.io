"""SVG figures for the IMTC site: light curves and sky maps. Standard library only.

Colours are never written here: every mark carries a class (b-u, b-g ... for bands, s-candidate ... for
statuses) and the stylesheet supplies the validated light and dark values.
"""
import datetime, html, json, math

BAND_ORDER = "ugrizy"
SHAPE = {"u": "diamond", "g": "circle", "r": "square", "i": "tri_up", "z": "tri_down", "y": "hexagon"}
MJD0 = datetime.datetime(1858, 11, 17)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def esc(s):
    return html.escape(str(s), quote=True)


def mjd_dt(mjd):
    return MJD0 + datetime.timedelta(days=mjd)


def utc_mjd(s):
    return (datetime.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S") - MJD0).total_seconds() / 86400.0


def marker_path(shape, x, y, r):
    """SVG path of a marker centred on (x, y); every shape has about the same visual area as a circle of radius r."""
    if shape == "circle":
        return f"M{x - r:.1f},{y:.1f}a{r:.1f},{r:.1f} 0 1,0 {2 * r:.1f},0a{r:.1f},{r:.1f} 0 1,0 {-2 * r:.1f},0Z"
    if shape == "square":
        s = r * 0.89
        return f"M{x - s:.1f},{y - s:.1f}h{2 * s:.1f}v{2 * s:.1f}h{-2 * s:.1f}Z"
    if shape == "diamond":
        s = r * 1.25
        return f"M{x:.1f},{y - s:.1f}L{x + s:.1f},{y:.1f}L{x:.1f},{y + s:.1f}L{x - s:.1f},{y:.1f}Z"
    if shape in ("tri_up", "tri_down"):
        s, k = r * 1.35, (1 if shape == "tri_up" else -1)
        return f"M{x:.1f},{y - k * s:.1f}L{x + s * 0.92:.1f},{y + k * s * 0.72:.1f}L{x - s * 0.92:.1f},{y + k * s * 0.72:.1f}Z"
    pts = [(x + r * 1.08 * math.cos(math.radians(60 * k)), y + r * 1.08 * math.sin(math.radians(60 * k))) for k in range(6)]
    return "M" + "L".join(f"{px:.1f},{py:.1f}" for px, py in pts) + "Z"


def nice_step(span, target, steps):
    for s in steps:
        if span / s <= target:
            return s
    return steps[-1]


def lightcurve(points, *, width=760, height=360, compact=False, refs=(), uid="lc"):
    """Light curve as an inline SVG.

    points: dicts with band, mjd_utc, utc, mag_ab / mag_err (or limit_3sigma_mag), n_visits, snr.
    refs:   reference dates [(mjd_utc, label)], drawn as dashed lines when they fall inside the plot.
    Returns (svg_markup, hover_points) where hover_points carries pixel positions for the script.
    """
    det = [p for p in points if p.get("mag_ab") is not None]
    lim = [p for p in points if p.get("mag_ab") is None and p.get("limit_3sigma_mag") is not None]
    if not det:
        return "", []
    bands = [b for b in BAND_ORDER if any(p["band"] == b for p in det)]
    L, R, T, B = (6, 6, 6, 6) if compact else ((40, 20, 26, 38) if width < 500 else (50, 30, 26, 40))
    pw = width - L - R
    xs = [p["mjd_utc"] for p in det + lim]
    x0, x1 = min(xs), max(xs)
    span = x1 - x0
    intraday = span < 0.75
    pad = max(span * 0.05, (4.0 / 1440.0) if intraday else 0.6)
    x0, x1 = x0 - pad, x1 + pad
    X = lambda m: L + (m - x0) / (x1 - x0) * pw
    # reference dates: their labels sit in a band above the plot, on as many rows as needed to avoid overlaps
    marks_ref, rows = [], []
    if not compact:
        for mjd, label in sorted(refs):
            if x0 < mjd < x1:
                xx = X(mjd)
                tw = 5.9 * len(label) + 4                # estimated width of an 11 px label
                anchor = "end" if xx + 6 + tw > L + pw else "start"
                xa = xx - 6 - tw if anchor == "end" else xx + 6
                row = next((k for k, boxes in enumerate(rows) if all(xa > b1 + 6 or xa + tw < b0 - 6 for b0, b1 in boxes)), len(rows))
                if row == len(rows):
                    rows.append([])
                rows[row].append((xa, xa + tw))
                marks_ref.append((xx, label, anchor, 27 + 14 * row))
        if rows:
            T = 22 + 14 * len(rows)
    ph = height - T - B
    ys = [p["mag_ab"] - p["mag_err"] for p in det] + [p["mag_ab"] + p["mag_err"] for p in det] + [p["limit_3sigma_mag"] for p in lim]
    y0, y1 = min(ys), max(ys)
    ypad = max((y1 - y0) * 0.08, 0.12)
    y0, y1 = y0 - ypad, y1 + ypad
    Y = lambda g: T + (g - y0) / (y1 - y0) * ph          # brighter (smaller magnitude) is up

    o = [f'<svg class="lc-svg{" lc-compact" if compact else ""}" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
         f'preserveAspectRatio="xMidYMid meet"{" aria-hidden=\"true\"" if compact else ""} xmlns="http://www.w3.org/2000/svg">']
    hover = []
    if not compact:
        # horizontal grid and magnitude ticks
        ystep = nice_step(y1 - y0, 6, [0.1, 0.2, 0.5, 1.0, 2.0, 5.0])
        g = math.ceil(y0 / ystep) * ystep
        while g <= y1 + 1e-9:
            yy = Y(g)
            o.append(f'<line class="grid" x1="{L}" x2="{L + pw}" y1="{yy:.1f}" y2="{yy:.1f}"/>')
            o.append(f'<text class="tick" x="{L - 8}" y="{yy + 4:.1f}" text-anchor="end">{g:.1f}</text>')
            g += ystep
        o.append(f'<line class="axis" x1="{L}" x2="{L + pw}" y1="{T + ph}" y2="{T + ph}"/>')
        # time ticks
        if intraday:
            step = nice_step(span * 1440.0, 6, [1, 2, 5, 10, 15, 30, 60, 120]) / 1440.0
            t = math.ceil(x0 / step) * step
            while t <= x1 + 1e-9:
                d = mjd_dt(t + 1e-7)
                o.append(f'<line class="tickmark" x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T + ph}" y2="{T + ph + 5}"/>')
                o.append(f'<text class="tick" x="{X(t):.1f}" y="{T + ph + 19}" text-anchor="middle">{d:%H:%M}</text>')
                t += step
            xtitle = f"{mjd_dt(x0 + pad):%Y-%m-%d}, time (UT)"
        else:
            step = nice_step(span, 6 if width >= 500 else 4, [1, 2, 5, 7, 14, 28, 56])
            t = math.ceil(x0 / step) * step
            while t <= x1 + 1e-9:
                d = mjd_dt(t)
                o.append(f'<line class="tickmark" x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T + ph}" y2="{T + ph + 5}"/>')
                o.append(f'<text class="tick" x="{X(t):.1f}" y="{T + ph + 19}" text-anchor="middle">{MONTHS[d.month - 1]} {d.day}</text>')
                t += step
            ya, yb = mjd_dt(x0 + pad).year, mjd_dt(x1 - pad).year
            xtitle = f"Date (UT), {ya}" if ya == yb else f"Date (UT), {ya}–{yb}"
        o.append(f'<text class="axis-title" x="{L + pw}" y="{height - 4}" text-anchor="end">{esc(xtitle)}</text>')
        o.append(f'<text class="axis-title" x="{L - 38 if width >= 500 else L - 32}" y="12" text-anchor="start">AB magnitude (brighter is up)</text>')
        # reference dates
        for xx, label, anchor, yb in marks_ref:
            o.append(f'<line class="refline" x1="{xx:.1f}" x2="{xx:.1f}" y1="{yb - 9}" y2="{T + ph}"/>')
            o.append(f'<text class="reflabel" x="{xx + (-6 if anchor == "end" else 6):.1f}" y="{yb}" text-anchor="{anchor}">{esc(label)}</text>')
    # one series per band: line, error bars, limits, markers (markers last so that they sit on top)
    lines, bars, marks, ends = [], [], [], []
    for b in bands:
        s = sorted((p for p in det if p["band"] == b), key=lambda p: p["mjd_utc"])
        if len(s) > 1:
            lines.append(f'<polyline class="ln b-{b}" points="' + " ".join(f"{X(p['mjd_utc']):.1f},{Y(p['mag_ab']):.1f}" for p in s) + '"/>')
        if compact:
            if len(s) == 1:
                marks.append(f'<circle class="dot b-{b}" cx="{X(s[0]["mjd_utc"]):.1f}" cy="{Y(s[0]["mag_ab"]):.1f}" r="2"/>')
            continue
        for p in s:
            px, py = X(p["mjd_utc"]), Y(p["mag_ab"])
            if p["mag_err"] * ph / (y1 - y0) > 3.0:
                bars.append(f'<line class="eb b-{b}" x1="{px:.1f}" x2="{px:.1f}" y1="{Y(p["mag_ab"] - p["mag_err"]):.1f}" y2="{Y(p["mag_ab"] + p["mag_err"]):.1f}"/>')
            marks.append(f'<path class="mk b-{b}" d="{marker_path(SHAPE[b], px, py, 4.2)}"/>')
            nd = 3 if p["mag_err"] < 0.005 else 2        # same rule as the table under the figure
            hover.append({"x": round(px, 1), "y": round(py, 1), "band": b, "utc": p["utc"][:16], "mjd": round(p["mjd_utc"], 4),
                          "mag": f"{p['mag_ab']:.{nd}f}", "err": f"{p['mag_err']:.{nd}f}", "n": p.get("n_visits", 1), "snr": round(p["snr"], 1)})
        ends.append((b, X(s[-1]["mjd_utc"]), Y(s[-1]["mag_ab"])))
    for p in lim:
        px, py, b = X(p["mjd_utc"]), Y(p["limit_3sigma_mag"]), p["band"]
        if not compact:
            marks.append(f'<path class="lim b-{b}" d="M{px - 4:.1f},{py - 3:.1f}L{px:.1f},{py + 2:.1f}L{px + 4:.1f},{py - 3:.1f}"/>')
            hover.append({"x": round(px, 1), "y": round(py, 1), "band": b, "utc": p["utc"][:16], "mjd": round(p["mjd_utc"], 4),
                          "mag": f"> {p['limit_3sigma_mag']:.2f}", "err": "", "n": p.get("n_visits", 1), "snr": round(p["snr"], 1), "limit": 1})
    o += lines + bars + marks
    if not compact:
        # band letters at the line ends, only when they do not collide with each other
        ends.sort(key=lambda e: e[2])
        if all(ends[k + 1][2] - ends[k][2] >= 13 for k in range(len(ends) - 1)) and all(e[1] + 22 <= width for e in ends):
            for b, ex, ey in ends:
                o.append(f'<text class="endlabel" x="{ex + 9:.1f}" y="{ey + 4:.1f}">{b}</text>')
        o.append('<circle class="lc-focus" r="8" cx="0" cy="0"/>')
    o.append("</svg>")
    hover.sort(key=lambda h: (h["mjd"], BAND_ORDER.index(h["band"])))
    return "".join(o), hover


def legend(bands, has_limits=False, limit_only=()):
    """Legend of a light curve. limit_only: bands that have upper limits but no detection; they get their own
    entry (a chevron in the colour of the band), otherwise their chevrons could not be told apart."""
    items = []
    for b in bands:
        items.append(f'<span class="key"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path class="mk b-{b}" d="{marker_path(SHAPE[b], 8, 8, 4.2)}"/></svg>{b}</span>')
    for b in limit_only:
        items.append(f'<span class="key"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path class="lim b-{b}" d="M4,5L8,10L12,5"/></svg>{b} (limits only)</span>')
    if has_limits:
        items.append('<span class="key"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path class="lim" d="M4,5L8,10L12,5"/></svg>3σ upper limit</span>')
    return '<div class="legend" aria-label="Bands">' + "".join(items) + "</div>"


# ---------------------------------------------------------------------------------------------- sky maps
GAL_TO_EQ = ((-0.0548755604162154, 0.4941094278755837, -0.8676661490190047),
             (-0.8734370902348850, -0.4448296299600112, -0.1980763734312015),
             (-0.4838350155487132, 0.7469822444972189, 0.4559837761750669))

STATUS_SHAPE = {"candidate": "circle", "confirmed": "square", "nuclear": "diamond"}


def status_class(o):
    return "confirmed" if o["status"] == "confirmed" else ("nuclear" if o["possibly_nuclear"] else "candidate")


def gal_to_eq(l_deg, b_deg):
    l, b = math.radians(l_deg), math.radians(b_deg)
    v = (math.cos(b) * math.cos(l), math.cos(b) * math.sin(l), math.sin(b))
    x, y, z = (sum(GAL_TO_EQ[i][j] * v[j] for j in range(3)) for i in range(3))
    return math.degrees(math.atan2(y, x)) % 360.0, math.degrees(math.asin(max(-1.0, min(1.0, z))))


def allsky(objects, fields, *, width=760, height=400, ra_centre=60.0, cls=""):
    """Whole sky in equatorial coordinates (plate carree), east to the left, centred on ra_centre.

    Below 500 px of width the map is drawn for a phone screen: fewer ticks, shorter titles, same text size.
    """
    narrow = width < 500
    L, R, T, B = (36, 6, 8, 34) if narrow else (36, 10, 10, 36)
    pw, ph = width - L - R, height - T - B
    X = lambda ra: L + ((ra_centre - ra + 180.0) % 360.0) / 360.0 * pw
    Y = lambda dec: T + (90.0 - dec) / 180.0 * ph
    o = [f'<svg class="sky-svg{" " + cls if cls else ""}" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
         f'aria-label="Sky map of the {len(objects)} objects of the catalogue in equatorial coordinates" xmlns="http://www.w3.org/2000/svg">']
    o.append(f'<rect class="sky-bg" x="{L}" y="{T}" width="{pw}" height="{ph}" rx="4"/>')
    for dec in (-60, -30, 0, 30, 60):
        o.append(f'<line class="grid" x1="{L}" x2="{L + pw}" y1="{Y(dec):.1f}" y2="{Y(dec):.1f}"/>')
        o.append(f'<text class="tick" x="{L - 6}" y="{Y(dec) + 4:.1f}" text-anchor="end">{f"{dec:+d}" if dec else "0"}°</text>')
    for h in range(0, 24, 4 if narrow else 2):
        xx = X(h * 15.0)
        if L + 2 < xx < L + pw - 2:
            o.append(f'<line class="grid" x1="{xx:.1f}" x2="{xx:.1f}" y1="{T}" y2="{T + ph}"/>')
            o.append(f'<text class="tick" x="{xx:.1f}" y="{T + ph + 16}" text-anchor="middle">{h}h</text>')
    o.append(f'<text class="axis-title" x="{L + pw}" y="{height - 3}" text-anchor="end">{"RA (J2000), east to the left" if narrow else "Right ascension (J2000), east to the left"}</text>')
    # Galactic plane
    seg, prev = [], None
    for k in range(0, 361, 2):
        ra, dec = gal_to_eq(k, 0.0)
        px, py = X(ra), Y(dec)
        if prev is not None and abs(px - prev) > pw / 2:
            o.append('<polyline class="galplane" points="' + " ".join(seg) + '"/>')
            seg = []
        seg.append(f"{px:.1f},{py:.1f}")
        prev = px
    if seg:
        o.append('<polyline class="galplane" points="' + " ".join(seg) + '"/>')
    gra, gdec = gal_to_eq(122.93, 0.0)                   # northernmost point of the plane: the label sits just above it
    o.append(f'<text class="sky-note" x="{X(gra):.1f}" y="{Y(gdec) - 7:.1f}" text-anchor="middle">Galactic plane</text>')
    # fields: a ring, a name and a count
    for f in fields:
        members = [x for x in objects if x["field"] == f["name"]]
        if not members:
            continue
        cx = sum(X(m["ra_deg"]) for m in members) / len(members)
        cy = sum(Y(m["dec_deg"]) for m in members) / len(members)
        rad = max([math.hypot(X(m["ra_deg"]) - cx, Y(m["dec_deg"]) - cy) for m in members] + [0]) + 9
        o.append(f'<circle class="field-ring" cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}"/>')
        dx, dy, anchor = f.get("label", (0, -1, "middle"))
        o.append(f'<text class="sky-label" x="{cx + dx * (rad + 6):.1f}" y="{cy + dy * (rad + 6) + (4 if dy == 0 else (11 if dy > 0 else -1)):.1f}" text-anchor="{anchor}">{esc(f["name"])} · {len(members)}</text>')
    for m in objects:
        px, py = X(m["ra_deg"]), Y(m["dec_deg"])
        sc = status_class(m)
        o.append(f'<path class="obj s-{sc}" d="{marker_path(STATUS_SHAPE[sc], px, py, 3.4)}"/>')
    o.append("</svg>")
    return "".join(o)


def field_panel(members, field, *, size=250, link=lambda o: "#", fov_centres=()):
    """Tangent-plane map of one field: north up, east left, labelled objects linking to their pages."""
    ra0 = math.degrees(math.atan2(sum(math.sin(math.radians(m["ra_deg"])) for m in members), sum(math.cos(math.radians(m["ra_deg"])) for m in members))) % 360.0
    dec0 = sum(m["dec_deg"] for m in members) / len(members)

    def proj(ra, dec):
        a, d, a0, d0 = map(math.radians, (ra, dec, ra0, dec0))
        c = math.sin(d0) * math.sin(d) + math.cos(d0) * math.cos(d) * math.cos(a - a0)
        xi = math.cos(d) * math.sin(a - a0) / c
        eta = (math.cos(d0) * math.sin(d) - math.sin(d0) * math.cos(d) * math.cos(a - a0)) / c
        return math.degrees(xi), math.degrees(eta)

    pts = [(m, *proj(m["ra_deg"], m["dec_deg"])) for m in members]
    half = max([max(abs(x), abs(y)) for _, x, y in pts] + [0.9]) * 1.32
    pad, top = 12, 12
    inner = size - 2 * pad
    PX = lambda xi: pad + (half - xi) / (2 * half) * inner
    PY = lambda eta: top + (half - eta) / (2 * half) * inner
    h = size + 26
    o = [f'<svg class="sky-svg field-svg" viewBox="0 0 {size} {h}" width="{size}" height="{h}" role="img" aria-label="Map of the {esc(field)} objects" xmlns="http://www.w3.org/2000/svg">']
    o.append(f'<rect class="sky-bg" x="{pad}" y="{top}" width="{inner}" height="{inner}" rx="4"/>')
    o.append(f'<clipPath id="clip-{esc(field).replace(" ", "-")}"><rect x="{pad}" y="{top}" width="{inner}" height="{inner}" rx="4"/></clipPath>')
    clip = f' clip-path="url(#clip-{esc(field).replace(" ", "-")})"'
    for ra, dec in fov_centres:
        cx, cy = proj(ra, dec)
        o.append(f'<circle class="fov"{clip} cx="{PX(cx):.1f}" cy="{PY(cy):.1f}" r="{1.75 / (2 * half) * inner:.1f}"/>')
    # scale bar: a round number of degrees, about a quarter of the panel
    bar = next(b for b in (5, 2, 1, 0.5, 0.2) if b <= half * 0.6)
    bx1 = pad + 8
    bx2 = bx1 + bar / (2 * half) * inner
    o.append(f'<line class="scalebar" x1="{bx1:.1f}" x2="{bx2:.1f}" y1="{top + inner - 10}" y2="{top + inner - 10}"/>')
    o.append(f'<text class="sky-note" x="{bx1:.1f}" y="{top + inner - 15}">{bar:g}°</text>')
    o.append(f'<text class="sky-note" x="{pad + inner - 8}" y="{top + 15}" text-anchor="end">N ↑  E ←</text>')
    # labels: first position, among eight around the marker, that hits neither a marker nor an earlier label
    screen = [(m, PX(xi), PY(eta)) for m, xi, eta in sorted(pts, key=lambda t: -t[2])]
    marker_boxes = [(px - 7, py - 7, px + 7, py + 7) for _, px, py in screen]
    label_boxes = []

    def overlaps(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    for k, (m, px, py) in enumerate(screen):
        short = m["tns_name"][4:]
        w = len(short) * 6.3 + 2
        choice = None
        for lx, ly, anchor in ((px + 9, py + 4, "start"), (px - 9, py + 4, "end"), (px, py - 10, "middle"), (px, py + 19, "middle"),
                               (px + 8, py - 8, "start"), (px + 8, py + 16, "start"), (px - 8, py - 8, "end"), (px - 8, py + 16, "end")):
            bx = lx if anchor == "start" else (lx - w if anchor == "end" else lx - w / 2)
            box = (bx, ly - 10, bx + w, ly + 3)
            if box[0] < pad + 2 or box[2] > pad + inner - 2 or box[1] < top + 2 or box[3] > top + inner - 2:
                continue
            if any(overlaps(box, mb) for q, mb in enumerate(marker_boxes) if q != k) or any(overlaps(box, lb) for lb in label_boxes):
                continue
            choice = (lx, ly, anchor, box)
            break
        if choice is None:
            right = px + 9 + w < pad + inner - 2
            choice = (px + 9, py + 4, "start", (px + 9, py - 6, px + 9 + w, py + 7)) if right else (px - 9, py + 4, "end", (px - 9 - w, py - 6, px - 9, py + 7))
        label_boxes.append(choice[3])
        sc = status_class(m)
        o.append(f'<a href="{esc(link(m))}" class="obj-link"><title>{esc(m["designation"])} · {esc(m["kind"])}</title>'
                 f'<circle class="hit" cx="{px:.1f}" cy="{py:.1f}" r="13"/>'
                 f'<path class="obj s-{sc}" d="{marker_path(STATUS_SHAPE[sc], px, py, 4.2)}"/>'
                 f'<text class="sky-label" x="{choice[0]:.1f}" y="{choice[1]:.1f}" text-anchor="{choice[2]}">{esc(short)}</text></a>')
    o.append(f'<text class="panel-title" x="{pad}" y="{size + 14}">{esc(field)}</text>')
    o.append(f'<text class="sky-note" x="{pad + inner}" y="{size + 14}" text-anchor="end">{len(members)} object{"s" if len(members) != 1 else ""} · {2 * half:.1f}° wide</text>')
    o.append("</svg>")
    return "".join(o)
