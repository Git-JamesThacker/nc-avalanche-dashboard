"""Fetch the latest Northern Cairngorms SAIS reports (via the SAIS RSS index), parse them, save data/reports.json.
Polite: identifies itself, pauses between requests, never retries aggressively. A failed report keeps its previous
stored copy, marked stale, with its ORIGINAL retrieval time, so nothing old is passed off as current."""
import json, pathlib, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from sais_parser import parse_report, PARSER_VERSION, format_elevation
from sais_profile import parse_profile
from sais_pdf import parse_report_pdf

UA = "NCAvalancheDashboard/0.1 (internal forecaster support tool)"
RSS = "https://www.sais.gov.uk/feed/rss/?area=2"
BASE = "https://www.sais.gov.uk/northern-cairngorms/?report_id={}"
PROF = "https://www.sais.gov.uk/snow_profile/{}/"
PDF = "https://www.sais.gov.uk/_pdf/{}/"
AREA = "https://www.sais.gov.uk/northern-cairngorms/"


class FetchError(Exception):
    """HTTP failure with enough detail (status, server headers, start of body) to diagnose a block."""


def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        hdrs = {k: e.headers.get(k) for k in ("server", "cf-ray", "cf-mitigated", "retry-after") if e.headers.get(k)}
        body = " ".join(e.read(400).decode("utf-8", "replace").split())[:160]
        raise FetchError(f"HTTP {e.code} {e.reason}; headers={hdrs}; body starts: {body!r}") from e


def http_get(url):
    return _fetch(url).decode("utf-8", "replace")


http_get_bytes = _fetch


def feed_items(xml, n):
    found = re.findall(r"<title>([^<]*)</title>\s*<description>.*?</description>\s*<link>[^<]*report_id=(\d+)</link>", xml, re.S)
    out = []
    for title, rid in found[:n]:
        m = re.search(r"(\d{1,2} \w{3} \d{4})", title)
        date = datetime.strptime(m.group(1), "%d %b %Y").date().isoformat() if m else None
        out.append({"id": int(rid), "feed_date": date})
    return out


def _needs_pdf_repair(r):
    """Aspects missing, or stored by an older parser version (so labels may be incomplete): one PDF re-read per parser version."""
    return (not r.get("not_retrieved") and r.get("aspects_pdf_try") != PARSER_VERSION
            and (r.get("parser_version") != PARSER_VERSION
                 or any((p.get("aspects") is None and not re.search(r"no distinct", p.get("name") or "", re.I)) or "elevations" not in p for p in r.get("problems", []))))


def _refresh_elevation(r):
    """Re-derive the elevation text from the labels as stored, with the current rules (no request needed)."""
    for p in r.get("problems", []):
        if p.get("elevations"):
            p["elevation_text"], p["elevation_band_m"] = format_elevation(p["elevations"])


def _by_name(problems, name):
    return next((x for x in problems if (x.get("name") or "").lower() == (name or "").lower()), None)


def _fix_warnings(r, got):
    r["warnings"] = [w for w in r.get("warnings", []) if not any(w.startswith(f"Aspect compass not read for problem {n!r}") for n in got)]


def _merge_pdf(r, q):
    """Fill what the report page could not give (aspects) or older versions did not read (elevation band) from the PDF of the same report."""
    asp, ele = [], []
    for p in r.get("problems", []):
        m = _by_name(q["problems"], p.get("name"))
        if not m:
            continue
        if p.get("aspects") is None and m.get("aspects") is not None:
            p["aspects"] = m["aspects"]
            asp.append(p["name"])
        qe = m.get("elevations") or []
        if qe and ("elevations" not in p or len(qe) > len(p.get("elevations") or [])):
            p["elevations"], p["elevation_text"], p["elevation_band_m"] = qe, m.get("elevation_text"), m.get("elevation_band_m")
            ele.append(p["name"])
    if asp:
        _fix_warnings(r, asp)
        r["warnings"].append("Aspects read from the report PDF: " + ", ".join(asp) + ".")
    if ele:
        r["warnings"].append("Elevation read from the report PDF: " + ", ".join(ele) + ".")
    return asp, ele


def _carry(r, prev):
    """A fresh parse of the latest page keeps what was already recovered from the PDF, and the 'tried' marker, so the PDF is not asked for again."""
    if not prev:
        return
    r["aspects_pdf_try"] = prev.get("aspects_pdf_try")
    got = []
    for p in r.get("problems", []):
        m = _by_name(prev.get("problems", []), p.get("name"))
        if not m:
            continue
        if p.get("aspects") is None and m.get("aspects") is not None:
            p["aspects"] = m["aspects"]
            got.append(p["name"])
        if len(m.get("elevations") or []) > len(p.get("elevations") or []):
            p["elevations"], p["elevation_text"], p["elevation_band_m"] = m["elevations"], m.get("elevation_text"), m.get("elevation_band_m")
    if got:
        _fix_warnings(r, got)
        r["warnings"].append("Aspects read from the report PDF: " + ", ".join(got) + ".")


def _day(r):
    return r.get("observations_date") or r.get("feed_date") or (r.get("forecast_valid_from") or "")[:10]


def run(n=8, out="data/reports.json", pause=2.0, get=http_get, now=None, saved_dir="data/saved", get_bytes=http_get_bytes, keep=8):
    """SAIS serves only the LATEST report page to automated clients (individual ?report_id= pages get a Cloudflare bot
    challenge, which this tool does not try to get round). So: read the latest report each run and keep every report
    already collected, so the five-day history builds up. Days not collected show as NOT RETRIEVED with links."""
    out = pathlib.Path(out)
    old = json.loads(out.read_text()) if out.exists() else {}
    stored = {}                                                    # everything already collected: the shown reports AND the older history
    for r in old.get("history", []) + old.get("reports", []):
        if not r.get("not_retrieved"):
            stored[r["report_id"]] = r
    prev_p = {p["profile_id"]: p for p in old.get("profile_history", []) + old.get("profiles", []) if not p.get("not_retrieved")}
    now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    failures = []
    try:
        items = feed_items(get(RSS), max(n, keep))
        if not items:
            raise ValueError("RSS contained no report items (format change?)")
    except Exception as e:
        failures.append({"source": "rss", "error": f"{type(e).__name__}: {e}"})
        items = []
    feed_dates = {it["id"]: it["feed_date"] for it in items}
    try:
        r = parse_report(get(AREA), retrieved_at=now)
        if r["report_id"] is None:
            raise ValueError("no report id (PDF link) found on the latest-report page")
        r["source_url"], r["feed_date"] = BASE.format(r["report_id"]), feed_dates.get(r["report_id"])
        _carry(r, stored.get(r["report_id"]))
        stored[r["report_id"]] = r
    except Exception as e:
        failures.append({"source": "latest report page", "error": f"{type(e).__name__}: {e}"})
    # Pages the user saved from their own browser (data/saved/*.html) are imported once.
    for f in sorted(pathlib.Path(saved_dir).glob("*.html")) if pathlib.Path(saved_dir).exists() else []:
        try:
            r = parse_report(f.read_text(encoding="utf-8", errors="replace"), retrieved_at=now)
            rid = r["report_id"]
            if rid and not stored.get(rid, {}).get("manual_upload"):
                r.update(source_url=BASE.format(rid), feed_date=feed_dates.get(rid), manual_upload=True)
                stored[rid] = r
        except Exception as e:
            failures.append({"source": f"saved file {f.name}", "error": f"{type(e).__name__}: {e}"})
    # Earlier days: the official report PDF IS served to automated clients. It holds the forecast part only.
    for it in items:
        rid = it["id"]
        if rid in stored:
            continue
        time.sleep(pause)
        try:
            r = parse_report_pdf(get_bytes(PDF.format(rid)), source_url=BASE.format(rid), retrieved_at=now)
            r.update(report_id=rid, feed_date=it["feed_date"], pdf_urls=[PDF.format(rid)])
            if r["forecast_valid_from"] and it["feed_date"] and r["forecast_valid_from"][:10] != it["feed_date"]:
                r["warnings"].append(f"PDF forecast period starts {r['forecast_valid_from'][:10]} but the feed date is {it['feed_date']}")
            stored[rid] = r
        except Exception as e:
            failures.append({"source": f"report PDF {rid}", "error": f"{type(e).__name__}: {e}"})
    # Aspects the report page could not give (and older stored reports read before the compass fix): one try per parser version from the PDF.
    for rid, r in list(stored.items()):
        if not _needs_pdf_repair(r):
            continue
        time.sleep(pause)
        r["aspects_pdf_try"] = PARSER_VERSION
        try:
            _merge_pdf(r, parse_report_pdf(get_bytes(PDF.format(rid)), retrieved_at=now))
        except Exception as e:
            failures.append({"source": f"report PDF {rid} (aspects)", "error": f"{type(e).__name__}: {e}"})
    for r in stored.values():
        _refresh_elevation(r)
    reports = list(stored.values())
    history = sorted(stored.values(), key=_day, reverse=True)[:14]      # every retrieved report kept, for the weekly summary
    for it in items[:n]:
        if it["id"] not in stored:
            reports.append({"report_id": it["id"], "feed_date": it["feed_date"], "not_retrieved": True, "problems": [], "warnings": [],
                            "source_url": BASE.format(it["id"]), "pdf_urls": [PDF.format(it["id"])]})
    reports.sort(key=_day, reverse=True)
    reports = reports[:n]
    # Snow profiles: the five listed on the newest retrieved report. A failed profile keeps its previous copy (stale)
    # or becomes a visible "not retrieved" placeholder; nothing is estimated.
    src = next((r for r in reports if r.get("snow_profiles")), None)
    plist = list(src["snow_profiles"])[:n] if src else []
    if not plist:
        plist = [{"profile_id": i, "url": PROF.format(i), "observed_at": prev_p[i].get("observed_at")} for i in sorted(prev_p, reverse=True)[:5]]
    listed = {it["profile_id"] for it in plist}
    profiles = [dict(q) for i, q in prev_p.items() if i not in listed]        # profiles seen on earlier runs that the report page no longer lists
    for it in plist:
        time.sleep(pause)
        try:
            p = parse_profile(get(it["url"]), source_url=it["url"], retrieved_at=now)
            p["profile_id"] = it["profile_id"]
            profiles.append(p)
        except Exception as e:
            failures.append({"profile_id": it["profile_id"], "error": f"{type(e).__name__}: {e}"})
            profiles.append(dict(prev_p[it["profile_id"]], stale=True) if it["profile_id"] in prev_p else
                            {"profile_id": it["profile_id"], "source_url": it["url"], "observed_at": it.get("observed_at"), "not_retrieved": True})
    profiles.sort(key=lambda p: p.get("observed_at") or "", reverse=True)
    profile_history, profiles = profiles[:40], profiles[:n]           # everything collected is kept; the newest n are shown
    data = {"generated_at": now, "source": "SAIS RSS, latest report page, report PDFs, snow profile pages", "reports": reports, "history": history, "profiles": profiles, "profile_history": profile_history, "failures": failures}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    return data


if __name__ == "__main__":
    d = run()
    print(f"{len(d['reports'])} reports, {len(d['profiles'])} profiles, {len(d['failures'])} failures")
    for f in d["failures"]:
        print("FAILED:", f)
    sys.exit(0 if any(not r.get("not_retrieved") for r in d["reports"]) and not d["failures"] else 1)
