import json, pathlib, pytest
import fetch_reports as fr, build_site

FIX = pathlib.Path(__file__).parent / "fixtures"
RSS = (FIX / "rss_trimmed.xml").read_text()
PROF = (FIX / "profile_21182_trimmed.html").read_text()
PDFBYTES = (FIX / "report_sample_18dec.pdf").read_bytes()    # REAL report PDF (period 18-19 Dec); reused for every id in these mocked tests
PAGE = (FIX / "report_13561_trimmed.html").read_text()    # trimmed REAL markup, report 13561 (16 Dec)
# SYNTHETIC "next day" report and feed: same markup, edited ids/dates
PAGE2 = PAGE.replace("13561", "13563").replace("Observations - 16/12/2026", "Observations - 17/12/2026")
RSS2 = RSS.replace("<item>", '<item><title>Thu, 17 Dec 2026 00:00:00 +0000 - Northern Cairngorms</title><description><![CDATA[]]></description><link>https://www.sais.gov.uk/northern-cairngorms/?report_id=13563</link></item>\n<item>', 1)

def site(latest=PAGE, rss=RSS, bad=()):
    def get(url):
        if any(b in url for b in bad): raise OSError("down")
        if "feed" in url: return rss
        if "snow_profile" in url: return PROF
        if "report_id" in url: raise AssertionError("report ?report_id= pages must never be requested (SAIS bot challenge)")
        return latest
    return get

def pdf_ok(url):
    assert "_pdf/" in url
    return PDFBYTES

def pdf_down(url):
    raise OSError("pdf down")

def run(tmp, get, now="T1", get_bytes=pdf_ok, n=5, **kw):
    return fr.run(out=tmp / "r.json", pause=0, get=get, now=now, saved_dir=tmp / "saved", get_bytes=get_bytes, n=n, **kw)

def test_latest_report_full_and_earlier_days_from_pdf(tmp_path):
    d = run(tmp_path, site())
    assert [r["report_id"] for r in d["reports"]] == [13561, 13559, 13557, 13555, 13553]
    full = d["reports"][0]
    assert full["forecast_hazard"] == "Low" and full["observed_hazard"] == "Low" and not full.get("pdf_only")
    p = d["reports"][1]
    assert p["pdf_only"] and p["observed_hazard"] is None and p["pdf_urls"] == ["https://www.sais.gov.uk/_pdf/13559/"] and p["forecast_hazard"] == "Low"
    assert d["failures"] == []

def test_pdf_failure_leaves_visible_placeholder_and_failure(tmp_path):
    d = run(tmp_path, site(), get_bytes=pdf_down)
    ph = d["reports"][1]
    assert ph["not_retrieved"] and ph["source_url"].endswith("report_id=13559") and ph["pdf_urls"] == ["https://www.sais.gov.uk/_pdf/13559/"]
    assert any(f["source"] == "report PDF 13559" for f in d["failures"])

def test_pdf_period_mismatch_with_feed_date_is_warned(tmp_path):
    d = run(tmp_path, site())
    assert any("feed date" in w for w in d["reports"][1]["warnings"])     # sample PDF starts 18 Dec, feed says 15 Dec

def test_history_accumulates_across_runs(tmp_path):
    run(tmp_path, site(), now="T1")
    d = run(tmp_path, site(PAGE2, RSS2), now="T2")
    assert [r["report_id"] for r in d["reports"]] == [13563, 13561, 13559, 13557, 13555]
    kept = [r for r in d["reports"] if r["report_id"] == 13561][0]
    assert not kept.get("not_retrieved") and kept["retrieved_at"] == "T1"      # earlier report keeps its ORIGINAL retrieval time

def test_latest_page_failure_is_reported_and_old_data_kept(tmp_path):
    run(tmp_path, site(), now="T1")
    d = run(tmp_path, site(bad=("northern-cairngorms/",)), now="T2")
    assert d["failures"][0]["source"] == "latest report page"
    assert [r for r in d["reports"] if r["report_id"] == 13561][0]["retrieved_at"] == "T1"

def test_rss_down_is_a_failure_but_stored_reports_remain(tmp_path):
    run(tmp_path, site(), now="T1")
    d = run(tmp_path, site(bad=("feed",)), now="T2")
    assert d["failures"][0]["source"] == "rss" and d["reports"][0]["report_id"] == 13561

def test_empty_rss_is_a_failure_not_silence(tmp_path):
    d = run(tmp_path, site(rss="<rss></rss>"))
    assert d["failures"][0]["source"] == "rss"

def test_report_pages_by_id_are_never_requested(tmp_path):
    run(tmp_path, site())          # the mock raises AssertionError if a ?report_id= URL is requested

def test_saved_page_uploaded_by_user_is_imported_once(tmp_path):
    (tmp_path / "saved").mkdir()
    (tmp_path / "saved" / "report_13559.html").write_text(PAGE.replace("13561", "13559").replace("Observations - 16/12/2026", "Observations - 15/12/2026"))
    d = run(tmp_path, site(), now="T1")
    r = [x for x in d["reports"] if x["report_id"] == 13559][0]
    assert r["manual_upload"] and not r.get("not_retrieved") and r["observations_date"] == "2026-12-15"
    d2 = run(tmp_path, site(), now="T2")
    assert [x for x in d2["reports"] if x["report_id"] == 13559][0]["retrieved_at"] == "T1"

def test_profiles_from_newest_report_list(tmp_path):
    d = run(tmp_path, site())
    assert [p["profile_id"] for p in d["profiles"]] == [21189, 21187, 21186, 21183, 21182]
    assert d["profiles"][0]["location"] == "Marquis well" and d["failures"] == []

def test_failed_profile_placeholder_then_stale(tmp_path):
    def g(bad):
        base = site()
        return lambda u: (_ for _ in ()).throw(OSError("blocked")) if bad in u else base(u)
    d = run(tmp_path, g("21183"), now="T1")
    ph = [p for p in d["profiles"] if p["profile_id"] == 21183][0]
    assert ph["not_retrieved"] and ph["observed_at"] == "2026-12-13T11:45"
    run(tmp_path, site(), now="T2")
    st = [p for p in run(tmp_path, g("21183"), now="T3")["profiles"] if p["profile_id"] == 21183][0]
    assert st["stale"] and st["retrieved_at"] == "T2"

def test_site_escapes_script_end_and_shows_placeholders(tmp_path):
    out = tmp_path / "r.json"
    d = fr.run(out=out, pause=0, get=site(), now="T1", saved_dir=tmp_path / "s", get_bytes=pdf_down)
    d["reports"][0]["forecast_comments"] = "</script><b>x</b>"
    out.write_text(json.dumps(d))
    build_site.build(out, tmp_path / "i.html", tmp_path / "none.json")
    html = (tmp_path / "i.html").read_text()
    assert "</script><b>" not in html and "Low" in html and "not_retrieved" in html and "NOT RETRIEVED" in html

def test_site_embeds_sticky_state(tmp_path):
    fr.run(out=tmp_path / "r.json", pause=0, get=site(), now="T1", saved_dir=tmp_path / "s", get_bytes=pdf_ok)
    (tmp_path / "s.json").write_text(json.dumps({"ok": True, "live": True, "checked_at": "2026-12-18T12:00:00+00:00", "title": "T", "text": "T\nBody", "source_url": "https://www.sais.gov.uk/"}))
    build_site.build(tmp_path / "r.json", tmp_path / "i.html", tmp_path / "s.json")
    assert "STICKY IS LIVE" in (tmp_path / "i.html").read_text()

def test_site_builds_before_any_data_exists(tmp_path):
    build_site.build(tmp_path / "missing.json", tmp_path / "i.html", tmp_path / "none.json")
    assert "no report collection has run yet" in (tmp_path / "i.html").read_text()

def test_http_403_error_carries_diagnostics(monkeypatch):
    import io, urllib.error, email.message
    h = email.message.Message(); h["server"] = "cloudflare"; h["cf-mitigated"] = "challenge"
    def fake(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", h, io.BytesIO(b"<html>Just a moment...</html>"))
    monkeypatch.setattr(fr.urllib.request, "urlopen", fake)
    with pytest.raises(fr.FetchError) as e:
        fr.http_get("https://example.invalid/x")
    assert "HTTP 403" in str(e.value) and "challenge" in str(e.value)


def test_history_keeps_all_retrieved_reports_beyond_the_five_shown(tmp_path):
    d = run(tmp_path, site())
    assert len(d["reports"]) == 5 and [r["report_id"] for r in d["history"]] == [13561, 13559, 13557, 13555, 13553, 13551]
    assert all(not r.get("not_retrieved") for r in d["history"])

def test_copilot_link_must_be_a_microsoft_365_address(tmp_path, monkeypatch):
    run(tmp_path, site())
    for bad in ("https://evil.example/x", "https://copilot.microsoft.com/", "http://m365.cloud.microsoft/chat", "https://m365.cloud.microsoft.evil.com/", "javascript:alert(1)"):
        monkeypatch.setenv("COPILOT_URL", bad)
        build_site.build(tmp_path / "r.json", tmp_path / "i.html", tmp_path / "none.json")
        assert '"copilot_url": "https://m365.cloud.microsoft/chat"' in (tmp_path / "i.html").read_text(), bad
    monkeypatch.setenv("COPILOT_URL", "https://m365.cloud.microsoft/chat/?x=1")
    build_site.build(tmp_path / "r.json", tmp_path / "i.html", tmp_path / "none.json")
    assert '"copilot_url": "https://m365.cloud.microsoft/chat/?x=1"' in (tmp_path / "i.html").read_text()


def broken_compass(html):
    return html.replace(html[html.index("<!--wedge:NW-->"):html.index("<!--wedge:W-->")], "")          # drop one wedge: the position check must refuse to guess

def test_aspects_the_page_cannot_give_are_read_from_the_pdf_once(tmp_path):
    calls = []
    def counting(url):
        calls.append(url)
        return pdf_ok(url)
    d = run(tmp_path, site(broken_compass(PAGE)), get_bytes=counting)
    r = d["reports"][0]
    assert r["report_id"] == 13561 and r["problems"][0]["aspects"] == ["N", "NE", "E", "NW"]
    assert any("Aspects read from the report PDF" in w for w in r["warnings"]) and not any("compass not read" in w for w in r["warnings"])
    n = len([u for u in calls if "13561" in u])
    d2 = run(tmp_path, site(broken_compass(PAGE)), get_bytes=counting, now="T2")                       # the next run: no further PDF request for it
    assert len([u for u in calls if "13561" in u]) == n and d2["reports"][0]["problems"][0]["aspects"] == ["N", "NE", "E", "NW"]

def test_stored_pdf_only_report_without_aspects_is_repaired_once(tmp_path):
    d = run(tmp_path, site())
    data = json.loads((tmp_path / "r.json").read_text())
    for r in data["reports"]:
        if r.get("pdf_only"):
            r.pop("aspects_pdf_try", None)
            for p in r["problems"]:
                p["aspects"] = None                                                                    # as stored by the version before the fix
    (tmp_path / "r.json").write_text(json.dumps(data))
    d2 = run(tmp_path, site(), now="T2")
    pdf_only = [r for r in d2["reports"] if r.get("pdf_only")]
    assert pdf_only and all(r["problems"][0]["aspects"] == ["N", "NE", "E", "NW"] for r in pdf_only)

def test_unreadable_compass_is_left_unread_not_guessed(tmp_path):
    d = run(tmp_path, site(broken_compass(PAGE)), get_bytes=pdf_down)
    r = d["reports"][0]
    assert r["problems"][0]["aspects"] is None and any("compass not read" in w for w in r["warnings"])


def test_old_stored_report_gets_its_elevation_band_from_the_pdf_once(tmp_path, monkeypatch):
    run(tmp_path, site())
    data = json.loads((tmp_path / "r.json").read_text())
    full = [r for r in data["reports"] if r.get("pdf_only")][0]          # an older stored report: only the latest page is re-read each run
    full["problems"][0].pop("elevations"); full["problems"][0]["elevation_text"] = "1200m"; full.pop("aspects_pdf_try", None)      # as stored before bands were read
    (tmp_path / "r.json").write_text(json.dumps(data))
    real = fr.parse_report_pdf
    calls = []
    def fake(b, **kw):
        q = real(b, **kw)
        calls.append(1)
        q["problems"][0].update(elevations=["1200m", "900m"], elevation_text="900m\u20131200m", elevation_band_m=[900, 1200])
        return q
    monkeypatch.setattr(fr, "parse_report_pdf", fake)
    d = run(tmp_path, site(), now="T2")
    r = [x for x in d["reports"] if x["report_id"] == full["report_id"]][0]
    assert r["problems"][0]["elevation_text"] == "900m\u20131200m" and r["problems"][0]["elevation_band_m"] == [900, 1200]
    assert any("Elevation read from the report PDF" in w for w in r["warnings"])
    n = len(calls)
    run(tmp_path, site(), now="T3")
    assert len(calls) == n                                               # tried once, not on every run


def test_reports_older_than_the_five_shown_are_not_fetched_again_every_run(tmp_path):
    calls = []
    def counting(url):
        calls.append(url)
        return pdf_ok(url)
    run(tmp_path, site(), get_bytes=counting)
    first = len(calls)
    run(tmp_path, site(), get_bytes=counting, now="T2")
    assert first == 5 and len(calls) == first                      # nothing new to fetch on the second run (6 reports in the feed, 5 shown)


def test_stored_one_thousand_and_zero_is_re_derived_and_reread_from_the_pdf_once(tmp_path):
    run(tmp_path, site())
    data = json.loads((tmp_path / "r.json").read_text())
    old = [r for r in data["reports"] if r.get("pdf_only")][0]
    p = old["problems"][0]
    p["elevations"], p["elevation_text"], p["elevation_band_m"] = ["1000m", "0m"], "1000m / 0m", None        # as stored by the earlier version
    old["parser_version"] = 2
    old.pop("aspects_pdf_try", None)
    (tmp_path / "r.json").write_text(json.dumps(data))
    calls = []
    def counting(url):
        calls.append(url)
        return pdf_ok(url)
    d = run(tmp_path, site(), get_bytes=counting, now="T2")
    r = [x for x in d["reports"] if x["report_id"] == old["report_id"]][0]
    assert r["problems"][0]["elevation_text"] == "1000m" and r["problems"][0]["elevation_band_m"] is None         # 0m is not a band edge
    assert len([u for u in calls if str(old["report_id"]) in u]) == 1
    run(tmp_path, site(), get_bytes=counting, now="T3")
    assert len([u for u in calls if str(old["report_id"]) in u]) == 1                                            # once per parser version


def test_profiles_seen_on_earlier_runs_are_kept_and_the_newest_eight_are_shown(tmp_path):
    """SYNTHETIC earlier profiles: the report page lists only ~5, so older ones must build up in the stored data."""
    old = [{"profile_id": 9000 + i, "source_url": "https://x", "observed_at": f"2026-12-{10 + i:02d}T11:30", "location": "Old"} for i in range(9)]
    (tmp_path / "r.json").write_text(json.dumps({"reports": [], "history": [], "profiles": old[:4], "profile_history": old, "failures": []}))
    d = run(tmp_path, site(), n=8)
    ids = [p["profile_id"] for p in d["profiles"]]
    assert len(ids) == 8 and [p.get("observed_at") for p in d["profiles"]] == sorted((p.get("observed_at") for p in d["profiles"]), reverse=True)
    assert len(d["profile_history"]) >= 9 and {9000 + i for i in range(9)} <= {p["profile_id"] for p in d["profile_history"]}
