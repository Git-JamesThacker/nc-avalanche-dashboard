"""Latest RECORDED conditions at Cairn Gorm Summit, read from the public Met Office observations page.
Written against the page markup returned to the GitHub runner on 1 Jan 2027 (see diagnose_sources.py): one block of rows per day
(tr.step-time, tr.step-temp, tr.step-wind, and a 'Wind gust' row), day tabs as li.day-tab[data-date].
Values are copied as published: temperature from data-c, wind and gust in mph from data-mph, direction as the page prints it
(16-point, e.g. WNW; it is NOT rounded to 8 points). A cell with no value stays None. Nothing is estimated.
Hours are as labelled on the Met Office page; this tool does not convert time zones.
Read-only, one request per run, identifying User-Agent, no attempt to get round any block. Writes data/met_obs.json."""
import json, pathlib, re, sys, urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

URL = "https://weather.metoffice.gov.uk/observations/gfjkvjeuz"
STATION = "Cairn Gorm Summit (Moray)"
UA = "NCAvalancheDashboard/0.1 (internal forecaster support tool)"
POINTS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


class ObsError(Exception):
    pass


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def _num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s or "")
    return float(m.group()) if m else None


def _cells(tr):
    return tr.find_all("td", recursive=False)


def parse_observations(html):
    soup = BeautifulSoup(html, "lxml")
    dates = [li.get("data-date") for li in soup.select("li.day-tab[data-date]")]
    blocks = []                                   # one per tr.step-time, in page order; later rows belong to the latest block
    for tr in soup.find_all("tr"):
        cls = tr.get("class") or []
        label = tr.select_one("th.screen-reader-only span")
        label = label.get_text(strip=True) if label else ""
        if "step-time" in cls:
            blocks.append({"times": [c.get_text(strip=True) for c in _cells(tr)], "temp": None, "wind": None, "gust": None})
        elif not blocks or not _cells(tr):
            continue
        elif "step-temp" in cls:
            blocks[-1]["temp"] = _cells(tr)
        elif "step-wind" in cls:
            blocks[-1]["wind"] = _cells(tr)
        elif label == "Wind gust":
            blocks[-1]["gust"] = _cells(tr)
    if not blocks or len(blocks) != len(dates):
        raise ObsError(f"found {len(blocks)} day tables but {len(dates)} day tabs; cannot match days (page structure changed?)")
    rows = []
    for date, b in zip(dates, blocks):
        n = len(b["times"])
        for key in ("temp", "wind", "gust"):
            if b[key] is None or len(b[key]) != n:
                raise ObsError(f"{date}: {key} row has {'no cells' if b[key] is None else len(b[key])} cells for {n} hours (page structure changed?)")
        last = -1
        for i, t in enumerate(b["times"]):
            m = re.fullmatch(r"(\d{2}):(\d{2})", t)
            if not m or int(m.group(1)) * 60 + int(m.group(2)) <= last:
                raise ObsError(f"{date}: hour labels not in order ({b['times']})")
            last = int(m.group(1)) * 60 + int(m.group(2))
            tdiv = b["temp"][i].find("div", attrs={"data-c": True})
            wdiv = b["wind"][i].find("div", attrs={"data-mph": True})
            gdiv = b["gust"][i].find("div", attrs={"data-mph": True})
            icon = b["wind"][i].select_one("span.icon[data-type=wind]")
            d = icon.get("data-value") if icon else None
            rows.append({"date": date, "time": t, "temp_c": _num(tdiv["data-c"]) if tdiv else None,
                         "wind_mph": _num(wdiv["data-mph"]) if wdiv else None, "gust_mph": _num(gdiv["data-mph"]) if gdiv else None,
                         "dir": d if d in POINTS else None})
    return rows


def summarise(rows):
    """Latest value of each measure, each with its own time. Wind speed, gust and direction are taken from the same latest hour that has speed and gust."""
    temp = next((r for r in reversed(rows) if r["temp_c"] is not None), None)
    wind = next((r for r in reversed(rows) if r["wind_mph"] is not None and r["gust_mph"] is not None), None)
    return {"temp": {"c": temp["temp_c"], "date": temp["date"], "time": temp["time"]} if temp else None,
            "wind": {"mph": wind["wind_mph"], "gust_mph": wind["gust_mph"], "dir": wind["dir"], "date": wind["date"], "time": wind["time"]} if wind else None}


def run(out="data/met_obs.json", get=http_get, now=None):
    now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = pathlib.Path(out)
    res = {"ok": False, "checked_at": now, "station": STATION, "source_url": URL, "error": None}
    try:
        rows = parse_observations(get(URL))
        res.update(summarise(rows))
        res["recent"] = rows[-8:]
        if res["temp"] is None and res["wind"] is None:
            raise ObsError("page read, but no recorded values in it (all 'No data')")
        res["ok"] = True
    except Exception as e:  # noqa: BLE001
        res["error"] = f"{type(e).__name__}: {e}"
        if out.exists():                                   # keep the last good reading, clearly marked stale, never replace it with a guess
            try:
                prev = json.loads(out.read_text())
                if prev.get("ok") or prev.get("last_good"):
                    res["last_good"] = prev if prev.get("ok") else prev["last_good"]
            except Exception:  # noqa: BLE001
                pass
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    r = run()
    print("OK" if r["ok"] else "FAILED", r.get("temp"), r.get("wind"), r.get("error") or "")
    sys.exit(0 if r["ok"] else 1)
