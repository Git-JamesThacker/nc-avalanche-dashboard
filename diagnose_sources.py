"""One-off diagnostic (run from the 'diagnose-sources' workflow). Makes ONE request to each SAIS address with the
same honest, identifying User-Agent as the dashboard and prints what came back. It does not try to get round any block."""
import time, urllib.error, urllib.request

UA = "NCAvalancheDashboard/0.1 (internal forecaster support tool)"
B = "https://www.sais.gov.uk"
TARGETS = [("home page", B + "/"), ("RSS feed", B + "/feed/rss/?area=2"), ("area page (latest report)", B + "/northern-cairngorms/"),
           ("report page by id", B + "/northern-cairngorms/?report_id=13571"), ("report PDF", B + "/_pdf/13571/"),
           ("JSON forecast endpoint", B + "/api?action=getForecast"), ("snow profile page", B + "/snow_profile/21189/")]
MO = "https://weather.metoffice.gov.uk/observations/gfjkvjeuz"      # Cairn Gorm Summit, last 24 hours (recorded, not forecast)


def probe(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read(400000)
            return r.status, r.headers, len(body), body[:100]
    except urllib.error.HTTPError as e:
        return e.code, e.headers, 0, e.read(200)
    except Exception as e:  # noqa: BLE001
        return "ERR", {}, 0, str(e).encode()


if __name__ == "__main__":
    for k, (label, url) in enumerate(TARGETS):
        if k:
            time.sleep(3)
        st, h, n, start = probe(url)
        keep = {x: h.get(x) for x in ("server", "content-type", "cf-mitigated", "cf-ray") if h and h.get(x)}
        print(f"[{st}] {label}: {url}\n      {keep} bytes={n} start={' '.join(start.decode('utf-8', 'replace').split())[:90]!r}")

    # Met Office observations page: is it readable, and what does the table look like? (first rows only, for writing a parser)
    import re
    time.sleep(3)
    st, h, n, start = probe(MO)
    print(f"\n[{st}] Met Office Cairn Gorm Summit observations: {MO} bytes={n}")
    if st == 200:
        req = urllib.request.Request(MO, headers={"User-Agent": UA})
        html = urllib.request.urlopen(req, timeout=30).read(900000).decode("utf-8", "replace")
        rows = re.findall(r"<tr[\s\S]*?</tr>", html)
        print(f"      table rows found: {len(rows)}")
        for i, r in enumerate(rows[:60]):
            print(f"      ROW {i}:", " ".join(r.split())[:450])
        for t in re.findall(r"<[^>]*date=[^>]*>[^<]{0,40}", html)[:15]:          # how the day tabs / dates are marked up
            print("      DATE TAG:", " ".join(t.split())[:300])
        for t in re.findall(r"<(?:h2|h3)[^>]*>[\s\S]{0,120}?</(?:h2|h3)>", html)[:12]:
            print("      HEADING:", " ".join(t.split())[:200])
