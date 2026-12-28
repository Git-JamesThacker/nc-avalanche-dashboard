"""Parser for SAIS area report pages (e.g. /northern-cairngorms/?report_id=N).

Written against the page markup supplied for report 13561 (16 Dec 2026).
Rules: never invent a hazard category; return None when a value is not published;
raise ParseError if the page no longer looks like a report so a structure
change is visible instead of silently producing empty data.
"""
import math
import re
from datetime import datetime
from bs4 import BeautifulSoup

CATEGORIES = ["Very High", "High", "Considerable", "Moderate", "Low"]  # official scale
_CAT_RE = "(" + "|".join(CATEGORIES) + ")"


class ParseError(Exception):
    pass


def _text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).replace(" .", ".").replace(" ,", ",") if el else None


def _category(text):
    if not text:
        return None
    m = re.search(_CAT_RE, text, re.I)
    if not m:
        return None
    return next(c for c in CATEGORIES if c.lower() == m.group(1).lower())


def _valid_dt(label, soup):
    txt = re.sub(r"\s+", " ", soup.get_text(" "))
    m = re.search(label + r":\s*(\d{1,2})\.(\d{2})(am|pm)\s+\w+\s+(\d{2})/(\d{2})/(\d{4})", txt)
    if not m:
        return None
    h, mi, ap, d, mo, y = m.groups()
    h = int(h) % 12 + (12 if ap == "pm" else 0)
    return datetime(int(y), int(mo), int(d), h, int(mi)).isoformat()  # UK local time, naive


def _sections(start_h2):
    """Collect {h3 title: paragraph text} following an h2, until the next h2."""
    out, current = {}, None
    for el in start_h2.find_all_next(["h2", "h3", "p"]):
        if el.name == "h2":
            break
        if el.name == "h3":
            current = _text(el)
            out[current] = []
        elif el.name == "p" and current:
            out[current].append(_text(el))
    return {k: " ".join(v) or None for k, v in out.items()}


WEDGES = ["NW", "W", "SW", "S", "SE", "E", "NE", "N"]     # drawing order of the 8 wedges in the SAIS compass graphic
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
BEAR = [315, 270, 225, 180, 135, 90, 45, 0]            # compass bearing of each wedge in WEDGES order
PARSER_VERSION = 4                                      # bump when problem/aspect reading changes (triggers a one-off re-read from the PDF)


def format_elevation(tokens):
    """One label is shown as drawn (its arrow, above or below, is not read). Two labels mark a narrow band, shown low to high.
    A label of 0m is how an unused end is drawn (an assumption, see README), so it is not shown as a band: the other label stays."""
    nums = [int(re.sub(r"\D", "", t)) for t in tokens if re.search(r"\d", t)]
    if len(tokens) == 2 and len(nums) == 2:
        if 0 in nums:
            return tokens[nums.index(max(nums))], None
        lo, hi = sorted(nums)
        return f"{lo}m\u2013{hi}m", [lo, hi]
    return (" / ".join(tokens) if tokens else None), None


def _vertices(d):
    """Corner points of an SVG path (arc and curve end points only: enough to find which way a wedge points)."""
    t = re.findall(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d or "")
    need = {"M": 2, "L": 2, "T": 2, "H": 1, "V": 1, "A": 7, "C": 6, "S": 4, "Q": 4}
    pts, i, cmd, x, y, sx, sy = [], 0, None, 0.0, 0.0, 0.0, 0.0
    while i < len(t):
        if t[i].isalpha():
            cmd = t[i]
            i += 1
            if cmd in "Zz":
                x, y = sx, sy
                continue
        if cmd is None or cmd.upper() not in need or i + need[cmd.upper()] > len(t):
            break
        c, rel = cmd.upper(), cmd.islower()
        a = [float(v) for v in t[i:i + need[c]]]
        i += need[c]
        if c == "H":
            x = x + a[0] if rel else a[0]
        elif c == "V":
            y = y + a[0] if rel else a[0]
        else:
            ex, ey = a[-2], a[-1]
            x, y = (x + ex, y + ey) if rel else (ex, ey)
        if c == "M":
            sx, sy = x, y
            cmd = "l" if rel else "L"
        pts.append((x, y))
    return pts


def _tone(colour):
    """'sel' for a blue (selected) fill, 'grey' for a light grey (unselected) fill, None for anything else (white outline, black, red arrow)."""
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", (colour or "").strip())
    if not m:
        return None
    h = m.group(1)
    h = "".join(ch * 2 for ch in h) if len(h) == 3 else h
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    if min(r, g, b) >= 235 or max(r, g, b) <= 40:
        return None
    if max(r, g, b) - min(r, g, b) <= 24:
        return "grey"
    return "sel" if b >= r + 40 else None


def _fill(el, classmap):
    m = re.search(r"fill:\s*(#[0-9a-fA-F]{3,6})", el.get("style") or "")
    if m:
        return m.group(1)
    f = el.get("fill")
    if f and f.startswith("#"):
        return f
    for c in el.get("class") or []:
        if c in classmap:
            return classmap[c]
    return None


def _aspects(svg, name, warnings):
    """Read the compass: the last 8 blue/grey shapes are the wedges (NW W SW S SE E NE N). Each must sit in its own
    direction relative to the others; if anything is off the result is None with a reason, never a guess."""
    classmap = {}
    for st in svg.find_all("style"):
        for cls, body in re.findall(r"\.([\w-]+)\s*\{([^}]*)\}", st.get_text()):
            m = re.search(r"fill:\s*(#[0-9a-fA-F]{3,6})", body)
            if m:
                classmap[cls] = m.group(1)
    shapes = []
    for el in svg.find_all(["path", "polygon"]):
        tone = _tone(_fill(el, classmap))
        if tone:
            shapes.append((el, tone))
    info = f"{len(shapes)} blue/grey shapes ({sum(1 for _, t in shapes if t == 'sel')} blue), {len(svg.find_all('path'))} paths, {len(svg.find_all('polygon'))} polygons"
    if len(shapes) < 8:
        warnings.append(f"Aspect compass not read for problem {name!r}: found {info}; need at least 8.")
        return None
    w = shapes[-8:]
    ctr = []
    for el, _ in w:
        v = _vertices(el.get("d")) if el.name == "path" else [tuple(map(float, p)) for p in zip(*[iter(re.findall(r"-?\d*\.?\d+", el.get("points", "")))] * 2)]
        if not v:
            warnings.append(f"Aspect compass not read for problem {name!r}: a wedge shape had no readable outline ({info}).")
            return None
        xs, ys = [p[0] for p in v], [p[1] for p in v]
        ctr.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    cx, cy = sum(x for x, _ in ctr) / 8, sum(y for _, y in ctr) / 8
    for (x, y), b in zip(ctr, BEAR):
        d = abs(math.degrees(math.atan2(x - cx, -(y - cy))) % 360 - b)
        if min(d, 360 - d) > 25:
            warnings.append(f"Aspect compass not read for problem {name!r}: the last 8 shapes are not arranged as a compass ({info}).")
            return None
    sel = {n for (_, t), n in zip(w, WEDGES) if t == "sel"}
    return [a for a in COMPASS if a in sel]


def _problems(soup, warnings):
    res = []
    for prob in soup.select("div.problem"):
        h3 = prob.find("h3")
        item = {"name": _text(h3), "elevation_text": None, "elevations": [], "elevation_band_m": None, "trend": None, "trend_note": None,
                "likely_locations": [_text(x) for x in prob.select(".likelylocation")],
                # Meter bars are drawn with colour classes only; kept raw, NOT interpreted.
                "distribution_raw": None, "size_raw": None, "aspects": None}
        for it in prob.select(".problem__item"):
            title = _text(it.select_one(".problem__title"))
            if title == "Aspect/Elevation":
                t = [x.get_text(strip=True) for x in it.find_all("text") if re.search(r"\d+\s*m", x.get_text())]
                item["elevations"] = t
                item["elevation_text"], item["elevation_band_m"] = format_elevation(t)      # two labels = a narrow band, e.g. 900m\u20131200m
                svg = it.find("svg")
                if svg is not None:
                    item["aspects"] = _aspects(svg, item["name"], warnings)
                else:
                    warnings.append(f"Aspect compass not read for problem {item['name']!r}: no drawing found (images: {len(it.find_all('img'))}).")
            elif title == "Trend":
                b = it.find("b")
                item["trend"] = _text(b)
                if b:
                    rest = _text(b.parent).replace(_text(b), "", 1).strip()
                    item["trend_note"] = rest or None
            elif title in ("Distribution", "Avalanche size"):
                segs = [(s.get("class", [""])[-1]) for s in it.select(".meterobj__segment")]
                labs = [_text(s) for s in it.select(".meterobj__label, .meterobj__label-empty")]
                raw = list(zip(labs, segs))
                item["distribution_raw" if title == "Distribution" else "size_raw"] = raw
        res.append(item)
    return res


def parse_report(html, source_url=None, retrieved_at=None):
    soup = BeautifulSoup(html, "lxml")
    h1 = soup.find("h1")
    top = soup.select_one(".reporttopbox__content")
    if not (h1 and "Avalanche Forecast" in h1.get_text() and top and top.find("h2")):
        raise ParseError("Page does not look like a SAIS report (structure changed or wrong page).")
    warnings = []
    area = re.sub(r"^.*Forecast for\s+", "", _text(h1))
    forecast_hazard = _category(_text(top.find("h2")))
    if forecast_hazard is None:
        warnings.append("Forecast hazard category not recognised; left empty.")
    top_p = top.find("p")

    pdfs = [a["href"] for a in soup.select("#pdf-links a[href*='_pdf']")]
    rid = None
    for u in pdfs:
        m = re.search(r"_pdf/(\d+)", u)
        if m:
            rid = int(m.group(1)); break

    fc_h2 = next((h for h in soup.find_all("h2") if _text(h) == "Avalanche Hazard Forecast"), None)
    fc = _sections(fc_h2) if fc_h2 else {}
    obs_h2 = next((h for h in soup.find_all("h2") if (_text(h) or "").startswith("Observations")), None)
    obs, obs_date = {}, None
    if obs_h2:
        obs = _sections(obs_h2)
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})", _text(obs_h2))
        obs_date = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None
    else:
        warnings.append("No Observations section found.")
    stab = obs.get("Observed snow stability and avalanche hazard")
    m = re.search(r"avalanche hazard is\s+" + _CAT_RE, stab or "", re.I)
    observed_hazard = _category(m.group(1)) if m else None
    if stab and observed_hazard is None:
        warnings.append("Observed hazard sentence not found; observed hazard left empty.")

    profiles = []
    for o in soup.select("option[value*='snow_profile/']"):
        mm = re.search(r"(\d{2})/(\d{2})/(\d{4}) (\d{2}):(\d{2})", o.get_text())
        pid = re.search(r"snow_profile/(\d+)", o["value"]).group(1)
        profiles.append({"profile_id": int(pid), "url": o["value"],
                         "observed_at": f"{mm.group(3)}-{mm.group(2)}-{mm.group(1)}T{mm.group(4)}:{mm.group(5)}" if mm else None})

    return {
        "source": "SAIS", "parser_version": PARSER_VERSION, "area": area, "report_id": rid, "source_url": source_url,
        "retrieved_at": retrieved_at, "pdf_urls": pdfs,
        "forecast_valid_from": _valid_dt("Valid from", soup), "forecast_valid_to": _valid_dt("Valid to", soup),
        "forecast_hazard": forecast_hazard,            # as published (heading)
        "forecast_headline": _text(top_p),
        "problems": _problems(soup, warnings),
        "forecast_stability": fc.get("Forecast snow stability & avalanche hazard"),
        "forecast_weather": fc.get("Forecast weather influences"),
        "forecast_comments": fc.get("Comments"),
        "observations_date": obs_date,
        "observed_hazard": observed_hazard,             # parsed from the sentence "The avalanche hazard is X"
        "observed_weather": obs.get("Observed weather influences"),
        "observed_stability": stab,
        "mountain_conditions": obs.get("Mountain conditions"),
        "snow_profiles": profiles,
        "warnings": warnings,
    }
