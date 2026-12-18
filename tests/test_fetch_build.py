import json, pathlib, pytest
import fetch_reports as fr, build_site

FIX = pathlib.Path(__file__).parent / "fixtures"
RSS = (FIX / "rss_trimmed.xml").read_text()
PROF = (FIX / "profile_21182_trimmed.html").read_text()
PAGE = (FIX / "report_13561_trimmed.html").read_text()   # same page reused for every id in these mocked tests

def good(url):
    return RSS if "feed" in url else PROF if "snow_profile" in url else PAGE

def test_five_reports_from_feed(tmp_path):
    d = fr.run(out=tmp_path / "r.json", pause=0, get=good, now="T1")
    assert [r["report_id"] for r in d["reports"]] == [13561, 13559, 13557, 13555, 13553][:5] or len(d["reports"]) == 5
    assert len(d["reports"]) == 5 and d["failures"] == []
    assert {r["report_id"] for r in d["reports"]} == {13561, 13559, 13557, 13555, 13553}

def test_failed_report_keeps_old_copy_marked_stale(tmp_path):
    out = tmp_path / "r.json"
    fr.run(out=out, pause=0, get=good, now="T1")
    def flaky(url):
        if "13559" in url: raise OSError("boom")
        return good(url)
    d = fr.run(out=out, pause=0, get=flaky, now="T2")
    stale = [r for r in d["reports"] if r.get("stale")]
    assert len(stale) == 1 and stale[0]["report_id"] == 13559 and stale[0]["retrieved_at"] == "T1"
    assert d["failures"][0]["report_id"] == 13559

def test_rss_down_falls_back_to_stored_ids_and_reports_it(tmp_path):
    out = tmp_path / "r.json"
    fr.run(out=out, pause=0, get=good, now="T1")
    def rss_down(url):
        if "feed" in url: raise OSError("no feed")
        return good(url)
    d = fr.run(out=out, pause=0, get=rss_down, now="T2")
    assert d["failures"][0]["source"] == "rss" and len(d["reports"]) == 5

def test_empty_rss_is_a_failure_not_silence(tmp_path):
    d = fr.run(out=tmp_path / "r.json", pause=0, get=lambda u: "<rss></rss>" if "feed" in u else PAGE, now="T")
    assert d["failures"] and d["failures"][0]["source"] == "rss" and d["reports"] == []

def test_build_site_escapes_script_end_and_keeps_hazard(tmp_path):
    out = tmp_path / "r.json"
    fr.run(out=out, pause=0, get=good, now="T1")
    data = json.loads(out.read_text()); data["reports"][0]["forecast_comments"] = "</script><b>x</b>"
    out.write_text(json.dumps(data))
    build_site.build(out, tmp_path / "i.html")
    html = (tmp_path / "i.html").read_text()
    assert "</script><b>" not in html and "Low" in html and "NOT PUBLISHED" in html

def test_profiles_fetched_from_newest_report_list(tmp_path):
    d = fr.run(out=tmp_path / "r.json", pause=0, get=good, now="T1")
    assert [p["profile_id"] for p in d["profiles"]] == [21189, 21187, 21186, 21183, 21182]
    assert d["profiles"][0]["location"] == "Marquis well" and d["profiles"][0]["max_temp_gradient_c_per_10cm"] == 0.0
    assert d["failures"] == []

def test_failed_profile_becomes_visible_placeholder_then_stale(tmp_path):
    out = tmp_path / "r.json"
    def flaky(url):
        if "21183" in url: raise OSError("blocked")
        return good(url)
    d = fr.run(out=out, pause=0, get=flaky, now="T1")
    ph = [p for p in d["profiles"] if p["profile_id"] == 21183][0]
    assert ph["not_retrieved"] is True and ph["observed_at"] == "2026-12-13T11:45" and any(f.get("profile_id") == 21183 for f in d["failures"])
    fr.run(out=out, pause=0, get=good, now="T2")                      # recovers
    d3 = fr.run(out=out, pause=0, get=flaky, now="T3")                # fails again: keeps T2 copy, marked stale
    st = [p for p in d3["profiles"] if p["profile_id"] == 21183][0]
    assert st["stale"] is True and st["retrieved_at"] == "T2"

def test_site_includes_profile_details_and_placeholders(tmp_path):
    out = tmp_path / "r.json"
    def flaky(url):
        if "21183" in url: raise OSError("blocked")
        return good(url)
    fr.run(out=out, pause=0, get=flaky, now="T1")
    build_site.build(out, tmp_path / "i.html")
    html = (tmp_path / "i.html").read_text()
    assert "Marquis well" in html and "not_retrieved" in html

def test_site_embeds_sticky_state(tmp_path):
    out = tmp_path / "r.json"
    fr.run(out=out, pause=0, get=good, now="T1")
    (tmp_path / "s.json").write_text(json.dumps({"ok": True, "live": True, "checked_at": "2026-12-18T12:00:00+00:00", "title": "T", "text": "T\nBody", "source_url": "https://www.sais.gov.uk/"}))
    build_site.build(out, tmp_path / "i.html", tmp_path / "s.json")
    html = (tmp_path / "i.html").read_text()
    assert "STICKY IS LIVE" in html and '"live": true' in html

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
    msg = str(e.value)
    assert "HTTP 403" in msg and "cloudflare" in msg and "challenge" in msg and "Just a moment" in msg
