"""Read-only check for the SAIS home page notice (the "sticky").
The extraction functions are copied from the existing sais-monitor repo (monitor.py) so both find the same block.
Unlike that monitor this sends no email and writes data/sticky.json with the CURRENT state:
  live true/false (ok) or null (the check itself failed), plus when it was checked.
The page shows the banner only when live is true AND the check is recent."""
import hashlib, json, os, pathlib, re, sys, urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

URL = "https://www.sais.gov.uk/"
UA = "NCAvalancheDashboard/0.1 (internal forecaster support tool)"


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def find_notice(soup):
    override = os.environ.get("NOTICE_SELECTOR")
    if override:
        return soup.select_one(override)
    for sel in ("div.alert-dismissible", "div.alert", "[role=alert]"):
        el = soup.select_one(sel)
        if el:
            return el
    btn = soup.select_one("[data-dismiss=alert], [data-bs-dismiss=alert], button.close, a.close")
    el = btn.parent if btn else None
    for _ in range(5):
        if el is None:
            break
        if el.find(re.compile(r"^h[1-6]$")):
            return el
        el = el.parent
    return None


def extract_notice(html):
    soup = BeautifulSoup(html, "html.parser")
    el = find_notice(soup)
    if el is None:
        return None
    for b in el.select("button, .close, [data-dismiss], [data-bs-dismiss]"):
        b.decompose()
    heading = el.find(re.compile(r"^h[1-6]$"))
    title = heading.get_text(" ", strip=True) if heading else ""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in el.get_text("\n").splitlines()]
    lines = [ln for ln in lines if ln and ln not in ("\u00d7", "Close", "\u00d7Close")]
    return {"title": title, "text": "\n".join(lines)}


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check(out="data/sticky.json", get=http_get, now=None):
    out = pathlib.Path(out)
    prev = json.loads(out.read_text()) if out.exists() else {}
    now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        n = extract_notice(get(URL))
        live = bool(n and n["text"])
        h = fingerprint(n["text"]) if live else None
        data = {"ok": True, "live": live, "checked_at": now, "last_success_at": now, "source_url": URL,
                "title": n["title"] if live else None, "text": n["text"] if live else None, "hash": h,
                "first_seen": (prev.get("first_seen") if live and prev.get("hash") == h and prev.get("first_seen") else now) if live else None}
    except Exception as e:
        data = {"ok": False, "live": None, "checked_at": now, "last_success_at": prev.get("last_success_at"),
                "source_url": URL, "error": f"{type(e).__name__}: {e}"}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    return data


if __name__ == "__main__":
    d = check()
    print("sticky:", "check FAILED: " + d["error"] if not d["ok"] else ("LIVE: " + d["title"] if d["live"] else "none live"))
    sys.exit(0 if d["ok"] else 1)
