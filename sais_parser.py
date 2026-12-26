"""Parser for SAIS area report pages (e.g. /northern-cairngorms/?report_id=N).

Written against the page markup supplied for report 13561 (16 Dec 2026).
Rules: never invent a hazard category; return None when a value is not published;
raise ParseError if the page no longer looks like a report so a structure
change is visible instead of silently producing empty data.
"""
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
_BLUE, _GREY = "#0670b8", "#d6d6d6"


def _problems(soup, warnings):
    res = []
    for prob in soup.select("div.problem"):
        h3 = prob.find("h3")
        item = {"name": _text(h3), "elevation_text": None, "trend": None, "trend_note": None,
                "likely_locations": [_text(x) for x in prob.select(".likelylocation")],
                # Meter bars are drawn with colour classes only; kept raw, NOT interpreted.
                "distribution_raw": None, "size_raw": None, "aspects": None}
        for it in prob.select(".problem__item"):
            title = _text(it.select_one(".problem__title"))
            if title == "Aspect/Elevation":
                t = [x.get_text(strip=True) for x in it.find_all("text") if re.search(r"\d+\s*m", x.get_text())]
                item["elevation_text"] = t[0] if t else None
                fills = []
                for pth in it.select("svg path[style]"):
                    m = re.search(r"fill:\s*(#[0-9a-fA-F]{6})", pth.get("style", ""))
                    if m and m.group(1).lower() in (_BLUE, _GREY):
                        fills.append(m.group(1).lower())
                if len(fills) == 8:
                    sel = {n for n, f in zip(WEDGES, fills) if f == _BLUE}
                    item["aspects"] = [a for a in COMPASS if a in sel]
                else:
                    warnings.append(f"Aspect compass not read for problem {item['name']!r}: found {len(fills)} wedge fills, expected 8.")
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
        "source": "SAIS", "area": area, "report_id": rid, "source_url": source_url,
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
