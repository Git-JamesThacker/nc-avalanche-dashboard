import json, pytest
import sticky_check as sc

# SYNTHETIC home page markup (the real page source has not been seen). The notice text is the real one recorded in
# the monitor's state file, so extraction and hashing can be compared with what the monitor stored.
REAL_TEXT = ("Forecast provision in Torridon\nFor operational reasons, we will be delaying the start of forecasting services in Torridon. "
             "Where possible, we will try to keep the Blog up to date with images.\nNew forecast format\nClick here\n"
             "to watch a short video explaining the new forecast layout.")
REAL_HASH = "d0e6cfdd450230b46966725c3725e09d64dc802a5468c77a9726d1920b91fced"
LIVE = ('<html><body><div class="alert alert-info alert-dismissible"><button type="button" class="close" data-dismiss="alert">\u00d7</button>'
        '<h4>Forecast provision in Torridon</h4><p>For operational reasons, we will be delaying the start of forecasting services in Torridon. '
        'Where possible, we will try to keep the Blog up to date with images.</p><h4>New forecast format</h4>'
        '<p><a href="#">Click here</a>\nto watch a short video explaining the new forecast layout.</p></div><p>Rest of page</p></body></html>')
NONE = "<html><body><p>Home page, no notice</p></body></html>"

def test_extraction_matches_monitor_state_and_hash():
    n = sc.extract_notice(LIVE)
    assert n["title"] == "Forecast provision in Torridon" and n["text"] == REAL_TEXT
    assert sc.fingerprint(n["text"]) == REAL_HASH            # same hash the monitor stored

def test_live_written(tmp_path):
    d = sc.check(out=tmp_path / "s.json", get=lambda u: LIVE, now="T1")
    assert d["ok"] and d["live"] and d["hash"] == REAL_HASH and d["first_seen"] == "T1" and d["checked_at"] == "T1"

def test_first_seen_kept_while_unchanged_and_reset_after_gap(tmp_path):
    out = tmp_path / "s.json"
    sc.check(out=out, get=lambda u: LIVE, now="T1")
    assert sc.check(out=out, get=lambda u: LIVE, now="T2")["first_seen"] == "T1"
    sc.check(out=out, get=lambda u: NONE, now="T3")
    assert sc.check(out=out, get=lambda u: LIVE, now="T4")["first_seen"] == "T4"

def test_not_live_clears_old_text(tmp_path):
    out = tmp_path / "s.json"
    sc.check(out=out, get=lambda u: LIVE, now="T1")
    d = sc.check(out=out, get=lambda u: NONE, now="T2")
    assert d["ok"] and d["live"] is False and d["text"] is None and d["title"] is None   # never leaves an old notice behind

def test_failed_check_is_unknown_not_off(tmp_path):
    out = tmp_path / "s.json"
    sc.check(out=out, get=lambda u: LIVE, now="T1")
    def boom(u): raise OSError("timeout")
    d = sc.check(out=out, get=boom, now="T2")
    assert d["ok"] is False and d["live"] is None and d["last_success_at"] == "T1" and "timeout" in d["error"]

def test_fallback_climb_from_close_button():
    html = '<div class="x"><a class="close">x</a><h3>Notice</h3><p>Body text</p></div>'
    assert sc.extract_notice(html) == {"title": "Notice", "text": "Notice\nBody text"}
