"""Fetch the latest Northern Cairngorms SAIS reports (via the SAIS RSS index), parse them, save data/reports.json.
Polite: identifies itself, pauses between requests, never retries aggressively. A failed report keeps its previous
stored copy, marked stale, with its ORIGINAL retrieval time, so nothing old is passed off as current."""
import json, pathlib, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from sais_parser import parse_report
from sais_profile import parse_profile

UA = "NCAvalancheDashboard/0.1 (internal forecaster support tool)"
RSS = "https://www.sais.gov.uk/feed/rss/?area=2"
BASE = "https://www.sais.gov.uk/northern-cairngorms/?report_id={}"
PROF = "https://www.sais.gov.uk/snow_profile/{}/"


class FetchError(Exception):
    """HTTP failure with enough detail (status, server headers, start of body) to diagnose a block."""


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        hdrs = {k: e.headers.get(k) for k in ("server", "cf-ray", "cf-mitigated", "retry-after") if e.headers.get(k)}
        body = " ".join(e.read(400).decode("utf-8", "replace").split())[:160]
        raise FetchError(f"HTTP {e.code} {e.reason}; headers={hdrs}; body starts: {body!r}") from e


def feed_items(xml, n):
    found = re.findall(r"<title>([^<]*)</title>\s*<description>.*?</description>\s*<link>[^<]*report_id=(\d+)</link>", xml, re.S)
    out = []
    for title, rid in found[:n]:
        m = re.search(r"(\d{1,2} \w{3} \d{4})", title)
        date = datetime.strptime(m.group(1), "%d %b %Y").date().isoformat() if m else None
        out.append({"id": int(rid), "feed_date": date})
    return out


def run(n=5, out="data/reports.json", pause=2.0, get=http_get, now=None):
    out = pathlib.Path(out)
    old = json.loads(out.read_text()) if out.exists() else {}
    prev = {r["report_id"]: r for r in old.get("reports", [])}
    prev_p = {p["profile_id"]: p for p in old.get("profiles", [])}
    now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    failures, reports = [], []
    try:
        items = feed_items(get(RSS), n)
        if not items:
            raise ValueError("RSS contained no report items (format change?)")
    except Exception as e:
        failures.append({"source": "rss", "error": f"{type(e).__name__}: {e}"})
        items = [{"id": i, "feed_date": prev[i].get("feed_date")} for i in sorted(prev, reverse=True)[:n]]
    for k, it in enumerate(items):
        if k:
            time.sleep(pause)
        url = BASE.format(it["id"])
        try:
            r = parse_report(get(url), source_url=url, retrieved_at=now)
            if r["report_id"] not in (None, it["id"]):
                r["warnings"].append(f"PDF link id {r['report_id']} differs from feed id {it['id']}")
            r["report_id"], r["feed_date"] = it["id"], it["feed_date"]
            reports.append(r)
        except Exception as e:
            failures.append({"report_id": it["id"], "error": f"{type(e).__name__}: {e}"})
            if it["id"] in prev:
                reports.append(dict(prev[it["id"]], stale=True))
    reports.sort(key=lambda r: (r.get("observations_date") or r.get("feed_date") or ""), reverse=True)
    # Snow profiles: the five listed on the newest report's page. A failed profile keeps its previous copy (stale)
    # or becomes a visible "not retrieved" placeholder; nothing is estimated.
    plist = list(reports[0].get("snow_profiles", []))[:n] if reports else []
    if not plist:
        plist = [{"profile_id": i, "url": PROF.format(i), "observed_at": prev_p[i].get("observed_at")} for i in sorted(prev_p, reverse=True)[:n]]
    profiles = []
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
    data = {"generated_at": now, "source": "SAIS RSS + report pages", "reports": reports, "profiles": profiles, "failures": failures}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    return data


if __name__ == "__main__":
    d = run()
    print(f"{len(d['reports'])} reports, {len(d['profiles'])} profiles, {len(d['failures'])} failures")
    for f in d["failures"]:
        print("FAILED:", f)
    sys.exit(0 if d["reports"] and not d["failures"] else 1)
