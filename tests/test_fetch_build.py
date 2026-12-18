import json, pathlib, pytest
import fetch_reports as fr, build_site

FIX = pathlib.Path(__file__).parent / "fixtures"
RSS = (FIX / "rss_trimmed.xml").read_text()
PROF = (FIX / "profile_21182_trimmed.html").read_text()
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

def run(tmp, get, now="T1", **kw):
    return fr.run(out=tmp / "r.json", pause=0, get=get, now=now, saved_dir=tmp / "saved", **kw)

def test_latest_report_read_others_listed_as_not_retrieved(tmp_path):
    d = run(tmp_path, site())
    assert [r["report_id"] for r in d["reports"]] == [13561, 13559, 13557, 13555, 13553]
    assert d["reports"][0]["forecast_hazard"] == "Low" and not d["reports"][0].get("not_retrieved")
    ph = d["reports"][1]
    assert ph["not_retrieved"] and ph["source_url"].endswith("report_id=13559") and ph["pdf_urls"] == ["https://www.sais.gov.uk/_pdf/13559/"]
    assert d["failures"] == []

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
    d = fr.run(out=out, pause=0, get=site(), now="T1", saved_dir=tmp_path / "s")
    d["reports"][0]["forecast_comments"] = "</script><b>x</b>"
    out.write_text(json.dumps(d))
    build_site.build(out, tmp_path / "i.html", tmp_path / "none.json")
    html = (tmp_path / "i.html").read_text()
    assert "</script><b>" not in html and "Low" in html and "not_retrieved" in html and "NOT RETRIEVED" in html

def test_site_embeds_sticky_state(tmp_path):
    fr.run(out=tmp_path / "r.json", pause=0, get=site(), now="T1", saved_dir=tmp_path / "s")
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
