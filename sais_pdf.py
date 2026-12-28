"""Parser for the official SAIS report PDF (https://www.sais.gov.uk/_pdf/<report_id>/).
Written against one real sample (forecast period 6pm 18/12/2026 to 6pm 19/12/2026). The PDF is made by the SAIS site
(mPDF) and, in that sample, holds the FORECAST part only: no observed hazard, observations or comments. Whatever is not
in the PDF is left None and the record is flagged pdf_only so the page says so.
Not interpreted: the aspect compass and the distribution/size bars are graphics; they are not read.
Untested: PDFs with more than one avalanche problem, and PDFs that include an Observations section."""
import io, math, re, unicodedata
import pdfplumber
from sais_parser import ParseError, CATEGORIES, WEDGES, COMPASS, format_elevation, PARSER_VERSION

_CAT = "(" + "|".join(CATEGORIES) + ")"
HEADINGS = {  # lower-case heading -> field
    "forecast snow stability & avalanche hazard": "forecast_stability",
    "forecast weather influences": "forecast_weather",
    "comments": "forecast_comments",
    "observed weather influences": "observed_weather",
    "observed snow stability & avalanche hazard": "observed_stability",
    "mountain conditions": "mountain_conditions",
}
FOOTER = "view the latest avalanche report"


def _norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s or "")).strip()


def _page_lines(page):
    return [l for l in (_norm(x) for x in (page.extract_text() or "").splitlines()) if l]


def _rows(words, tol=3):
    rows = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if rows and abs(rows[-1][0] - w["top"]) <= tol:
            rows[-1][1].append(w)
        else:
            rows.append([w["top"], [w]])
    return [sorted(ws, key=lambda w: w["x0"]) for _, ws in rows]


BEAR = [315, 270, 225, 180, 135, 90, 45, 0]     # NW W SW S SE E NE N


def _tone(col):
    """'sel' = blue (selected) fill, 'grey' = light grey (unselected); anything else (black, white, red) is ignored."""
    if not col or len(col) != 3:
        return None
    r, g, b = col
    if min(r, g, b) >= 0.92 or max(r, g, b) <= 0.16:
        return None
    if max(r, g, b) - min(r, g, b) <= 0.1:
        return "grey" if 0.6 <= r <= 0.95 else None
    return "sel" if b >= r + 0.15 else None


def _rose(page, x_lo, x_hi, y_lo, y_hi, name, warnings):
    """The compass is 8 filled wedges drawn in a fixed order, then (checked by geometry) each must sit in its own direction."""
    shapes = [(c, _tone(c.get("non_stroking_color"))) for c in page.curves if c["x0"] >= x_lo and c["x1"] <= x_hi and c["top"] >= y_lo and c["bottom"] <= y_hi]
    shapes = [(c, t) for c, t in shapes if t]
    info = f"{len(shapes)} blue/grey shapes ({sum(1 for _, t in shapes if t == 'sel')} blue)"
    if len(shapes) < 8:
        warnings.append(f"Aspect compass not read for problem {name!r}: found {info}; need at least 8.")
        return None
    w = shapes[-8:]                      # the mountain icon (2 more fills) is drawn before the wedges
    ctr = [((c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2) for c, _ in w]
    cx, cy = sum(x for x, _ in ctr) / 8, sum(y for _, y in ctr) / 8
    for (x, y), b in zip(ctr, BEAR):
        d = abs(math.degrees(math.atan2(x - cx, -(y - cy))) % 360 - b)
        if min(d, 360 - d) > 25:
            warnings.append(f"Aspect compass not read for problem {name!r}: the last 8 shapes are not arranged as a compass ({info}).")
            return None
    sel = {a for (c, t), a in zip(w, WEDGES) if t == "sel"}
    return [a for a in COMPASS if a in sel]


def _problems(page, warnings):
    ap, hf = page.search(r"Avalanche Problems"), page.search(r"Avalanche Hazard Forecast")
    if not ap or not hf:
        return []
    region = page.crop((0, ap[0]["bottom"], page.width, hf[0]["top"]))
    rows = _rows(region.extract_words())
    heads = [i for i, r in enumerate(rows) if any(_norm(w["text"]) == "Aspect/Elevation" for w in r)]
    out = []
    for k, h in enumerate(heads):
        pos = {}
        for w in rows[h]:
            t = _norm(w["text"])
            if t in ("Aspect/Elevation", "Trend", "Distribution") or (t == "Avalanche" and "Avalanche" not in pos):
                pos[t] = w["x0"]
        if len(pos) < 4 or h == 0:
            warnings.append("Avalanche problem block layout not recognised; problem left empty.")
            continue
        bounds = [pos[c] - 6 for c in ("Aspect/Elevation", "Trend", "Distribution", "Avalanche")]
        end = (heads[k + 1] - 1) if k + 1 < len(heads) else len(rows)
        cols = [[], [], [], []]
        for r in rows[h + 1:end]:
            line = [[], [], [], []]
            for w in r:
                j = max((j for j in range(4) if w["x0"] >= bounds[j]), default=None)
                if j is not None:
                    line[j].append(_norm(w["text"]))
            for j in range(4):
                if line[j]:
                    cols[j].append(" ".join(line[j]))
        elevs = [m.group(0) for t in cols[0] for m in re.finditer(r"\d{3,4}\s?m\b", t)]      # a range shows two labels, top to bottom
        elev, band = format_elevation(elevs)
        y_hi = rows[heads[k + 1] - 1][0]["top"] if k + 1 < len(heads) else hf[0]["top"]
        name = _norm(" ".join(w["text"] for w in rows[h - 1]))
        aspects = _rose(page, bounds[0], bounds[1], rows[h][0]["top"] - 2, y_hi, name, warnings)
        out.append({"name": name, "elevation_text": elev, "elevations": elevs, "elevation_band_m": band, "aspects": aspects,
                    "trend": cols[1][0] if cols[1] else None, "trend_note": " ".join(cols[1][1:]) or None,
                    "likely_locations": [], "distribution_raw": None, "size_raw": None})
    return out


def parse_lines(lines, problems=None, source_url=None, retrieved_at=None, warnings=None):
    warnings = [] if warnings is None else warnings
    if not lines or not lines[0].startswith("Avalanche forecast for"):
        raise ParseError("Not a SAIS avalanche report PDF (title line missing; layout changed?).")
    area = lines[0].replace("Avalanche forecast for", "").strip()
    text = " ".join(lines)
    m = re.search(r"Forecast for the period:\s*(\d{1,2})\.(\d{2})(am|pm)\s+\w+\s+(\d{2})/(\d{2})/(\d{4})\s+to:\s*(\d{1,2})\.(\d{2})(am|pm)\s+\w+\s+(\d{2})/(\d{2})/(\d{4})", text)
    def iso(h, mi, ap, d, mo, y):
        return f"{y}-{mo}-{d}T{int(h) % 12 + (12 if ap == 'pm' else 0):02d}:{mi}:00"
    vfrom = vto = None
    if m:
        g = m.groups()
        vfrom, vto = iso(g[0], g[1], g[2], g[3], g[4], g[5]), iso(g[6], g[7], g[8], g[9], g[10], g[11])
    else:
        warnings.append("Forecast period line not recognised.")
    hz_i = next((i for i, l in enumerate(lines) if re.fullmatch(_CAT + r" Avalanche Hazard", l, re.I)), None)
    hazard = next(c for c in CATEGORIES if c.lower() == re.match(_CAT, lines[hz_i], re.I).group(1).lower()) if hz_i is not None else None
    if hazard is None:
        warnings.append("Forecast hazard category not recognised; left empty.")
    stops = ("Avalanche Problems", "Avalanche Hazard Forecast")
    head_end = next((i for i, l in enumerate(lines) if l in stops), len(lines))
    headline = " ".join(lines[hz_i + 1:head_end]) if hz_i is not None else None
    fields, cur, obs_date = {}, None, None
    start = next((i for i, l in enumerate(lines) if l == "Avalanche Hazard Forecast"), None)
    if start is None:
        warnings.append("'Avalanche Hazard Forecast' section not found.")
    for l in lines[(start or len(lines)) + 1:]:
        mo = re.match(r"Observations\s*-\s*(\d{2})/(\d{2})/(\d{4})", l)
        if l.lower() == FOOTER:
            break
        if mo:
            obs_date, cur = f"{mo.group(3)}-{mo.group(2)}-{mo.group(1)}", None
        elif l.lower() in HEADINGS:
            cur = HEADINGS[l.lower()]
            fields[cur] = []
        elif cur:
            fields[cur].append(l)
    f = {k: " ".join(v) or None for k, v in fields.items()}
    mh = re.search(r"avalanche hazard is\s+" + _CAT, f.get("observed_stability") or "", re.I)
    return {"source": "SAIS", "parser_version": PARSER_VERSION, "source_type": "pdf", "pdf_only": True, "area": area, "report_id": None,
            "source_url": source_url, "retrieved_at": retrieved_at, "pdf_urls": [],
            "forecast_valid_from": vfrom, "forecast_valid_to": vto, "forecast_hazard": hazard, "forecast_headline": headline or None,
            "problems": problems or [], "forecast_stability": f.get("forecast_stability"), "forecast_weather": f.get("forecast_weather"),
            "forecast_comments": f.get("forecast_comments"), "observations_date": obs_date,
            "observed_hazard": next(c for c in CATEGORIES if c.lower() == mh.group(1).lower()) if mh else None,
            "observed_weather": f.get("observed_weather"), "observed_stability": f.get("observed_stability"),
            "mountain_conditions": f.get("mountain_conditions"), "snow_profiles": [], "warnings": warnings}


def parse_report_pdf(data, source_url=None, retrieved_at=None):
    warnings, lines, problems = [], [], []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = list(pdf.pages)
            for pg in pages:
                lines += _page_lines(pg)
            for pg in pages:
                if pg.search(r"Avalanche Problems"):
                    problems = _problems(pg, warnings)
                    break
    except ParseError:
        raise
    except Exception as e:  # corrupt / not a PDF
        raise ParseError(f"Could not read PDF: {type(e).__name__}: {e}") from e
    return parse_lines(lines, problems, source_url, retrieved_at, warnings)
