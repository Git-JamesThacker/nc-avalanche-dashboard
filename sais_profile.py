"""Parser for SAIS snow profile pages (/snow_profile/N/). Written against profile 21182 (12 Dec 2026).
Values are kept exactly as published; N/A or missing -> None. Layer codes (F, F2, E, R, e) are kept raw:
this parser does not interpret them. Max temperature gradient is the figure SAIS publishes, not recalculated."""
import re
from bs4 import BeautifulSoup
from sais_parser import ParseError, CATEGORIES


def _num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s or "")
    return float(m.group()) if m else None


def parse_profile(html, source_url=None, retrieved_at=None):
    soup = BeautifulSoup(html, "lxml")
    h1 = soup.find("h1")
    m = re.search(r"Snow Profile - (.+?) (\d{2})/(\d{2})/(\d{4}) (\d{2}):(\d{2})", h1.get_text(" ", strip=True)) if h1 else None
    if not m:
        raise ParseError("Page does not look like a SAIS snow profile (structure changed or wrong page).")
    area, d, mo, y, hh, mi = m.groups()
    pairs = {}
    for b in soup.select("td > b"):
        nxt = b.parent.find_next_sibling("td")
        if nxt is not None:
            pairs[b.get_text(strip=True).rstrip(":")] = nxt.get_text(" ", strip=True)

    def f(k):
        v = pairs.get(k)
        return None if v in (None, "", "N/A") else v

    warnings = []
    def hazard(k):
        v = f(k)
        if not v:
            return None
        m = re.fullmatch(r"(" + "|".join(CATEGORIES) + r")\s*([+\-\u2212\u2013]?)", v.strip(), re.I)
        if not m:
            warnings.append(f"{k}: unrecognised category {v!r}; left empty")
            return None
        base = next(c for c in CATEGORIES if c.lower() == m.group(1).lower())
        return base + (" " + m.group(2).replace("\u2212", "-").replace("\u2013", "-") if m.group(2) else "")   # "Considerable -" / "Considerable +" kept as published

    g = re.search(r"Max temp gradient:\s*(-?[\d.]+)", soup.get_text(" "))
    pid = re.search(r"snow_profile/(\d+)", source_url or "")
    layers = []
    for tr in soup.select("#sp_details tr")[1:]:
        td = tr.find_all("td")
        if len(td) < 7:
            continue
        title = lambda c: (c.find("img").get("title") if c.find("img") else None)
        layers.append({"depth_cm": _num(td[0].get_text()), "comments": td[1].get_text(strip=True) or None,
                       "F": title(td[2]), "F2": title(td[3]), "E": _num(td[4].get_text()),
                       "R": td[5].get("data-r"), "e": title(td[6])})
    temps = []
    for tr in soup.select("#sp_temps tr")[1:]:
        td = tr.find_all("td")
        if len(td) == 2 and _num(td[0].get_text()) is not None and _num(td[1].get_text()) is not None:
            temps.append({"depth_cm": _num(td[0].get_text()), "temp_c": _num(td[1].get_text())})
    if not temps:
        warnings.append("No snow temperature readings found.")
    return {
        "source": "SAIS", "profile_id": int(pid.group(1)) if pid else None, "source_url": source_url, "retrieved_at": retrieved_at,
        "area": area, "observed_at": f"{y}-{mo}-{d}T{hh}:{mi}", "observer": f("Obs"),
        "grid": f("Grid"), "altitude_m": _num(f("Alt")), "aspect_deg": _num(f("Aspect")), "incline_deg": _num(f("Incline")),
        "location": f("Location"),
        "air_temp_c": _num(f("Air Temp")), "wind_dir_deg": _num(f("Wind Dir")), "wind_speed_mph": _num(f("Wind Speed")),
        "cloud_pct": _num(f("Cloud")), "precip_code": f("Precip Code"), "drift": f("Drift(Y/N)"),
        "snow_depth_cm": _num(f("Total Snow Depth")), "rain_at_900": f("Rain at 900(Y/N)"),
        "summit_air_temp_c": _num(f("Summit Air Temp")), "summit_wind_speed_mph": _num(f("Summit Wind Speed")),
        "observed_hazard": hazard("Observed aval. hazard"), "forecast_hazard": hazard("Forecast aval. hazard"),
        "max_temp_gradient_c_per_10cm": float(g.group(1)) if g else None,
        "layers": layers, "snow_temps": temps, "warnings": warnings,
    }
