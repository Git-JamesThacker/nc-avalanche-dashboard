"""Runs the generated page's script under Node with a stub DOM (skipped if node is not installed), using REAL fixtures:
the 16 Dec report page, two real report PDFs and a real snow profile. Catches script errors before anything is deployed."""
import json, pathlib, re, shutil, subprocess
import pytest
import fetch_reports as fr, build_site

FIX = pathlib.Path(__file__).parent / "fixtures"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")

def build(tmp_path, pdf_ok=True):
    rss = (FIX / "rss_trimmed.xml").read_text()
    rss = rss.replace("<item>", '<item><title>Thu, 17 Dec 2026 00:00:00 +0000 - NC</title><description><![CDATA[]]></description><link>https://www.sais.gov.uk/northern-cairngorms/?report_id=13563</link></item>\n<item>', 1)
    page, prof = (FIX / "report_13561_trimmed.html").read_text(), (FIX / "profile_21182_trimmed.html").read_text()
    pdfs = {"13563": (FIX / "report_13563.pdf").read_bytes(), "13559": (FIX / "report_13561.pdf").read_bytes()}
    def get(u): return rss if "feed" in u else prof if "snow_profile" in u else page
    def gb(u):
        for k, v in pdfs.items():
            if k in u and pdf_ok: return v
        raise OSError("no pdf")
    d = fr.run(out=tmp_path / "r.json", pause=0, get=get, get_bytes=gb, now="2026-12-18T22:00:00+00:00", saved_dir=tmp_path / "none", n=5)
    build_site.build(tmp_path / "r.json", tmp_path / "i.html", tmp_path / "none.json")
    return d, (tmp_path / "i.html").read_text()

def run_js(html, extra="null"):
    code = re.findall(r"<script>(.*?)</script>", html, re.S)[0]
    data = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</")
    stub = "var __test={};var els={};global.document={getElementById:function(i){if(i==='data')return{textContent:%s};return els[i]=els[i]||{innerHTML:'',textContent:''}}};\n" % json.dumps(data)
    tail = "\nconsole.log(JSON.stringify({cards:els.cards.innerHTML,sticky:els.sticky.innerHTML,detail:els.detail.innerHTML,sp:els.sp.innerHTML,dlog:(els.dlog||{}).innerHTML,panels:[(els.panel_data||{}).hidden,(els.panel_tools||{}).hidden],links:els.links.innerHTML,dq:els.dq.innerHTML,summary:els.summary.innerHTML,extra:(function(){return " + extra + "})()}));"
    r = subprocess.run(["node", "-e", stub + code + tail], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-700:]
    return json.loads(r.stdout)

def test_page_script_runs_and_draws_roses_and_labels(tmp_path):
    d, html = build(tmp_path)
    o = run_js(html)
    assert o["cards"].count("<svg") == 3                      # one rose per problem on the three collected reports
    assert o["cards"].count("Forecast for the next period") == 3 and o["cards"].count("Published ") == 5
    assert o["cards"].count("NOT RETRIEVED") == 2 and o["cards"].count("SAIS graphic") == 3
    assert "Wind slab" in o["cards"] and "NOT IN PDF" in o["cards"]

def test_page_script_runs_when_nothing_could_be_read(tmp_path):
    d, html = build(tmp_path, pdf_ok=False)
    o = run_js(html)
    assert o["cards"].count("NOT RETRIEVED") == 4 and "Published" in o["cards"]


def test_links_panel(tmp_path):
    d, html = build(tmp_path)
    links = run_js(html)["links"]
    hrefs = re.findall(r'href="([^"]+)"', links)
    assert len(hrefs) == 12 and links.count('target="_blank" rel="noopener noreferrer"') == 12
    assert any(h.startswith("https://browser.dataspace.copernicus.eu/?zoom=11&amp;lat=57.1169&amp;lng=-3.6439") for h in hrefs)    # centred on Cairn Gorm, not Poland
    assert any(h.startswith("https://weather.metoffice.gov.uk/forecast/gfjkvjeuz#?date=20") for h in hrefs)
    assert "https://observation-viewer.metoffice.cloud/" in hrefs and "client_id" not in links and "nonce" not in links   # no one-time login URL
    assert "https://www.cairngormmountain.co.uk/mountain-report/" in hrefs and "https://mavis.metoffice.gov.uk/" in hrefs
    assert "https://simba.sams-enterprise.com/data/sncrgme" in hrefs and "https://www.sams-enterprise.com/simba/" in hrefs
    assert links.count("Sign-in required") == 3 and "May need a login" not in links      # Observation Viewer, MAVIS, SIMBA
    assert "Snow Ice Mass Balance Apparatus" in links

def test_summary_prompt_is_goal_context_source_expectations_with_trend_and_no_hazard_words(tmp_path):
    d, html = build(tmp_path)
    p = run_js(html, "__test.prompt('2026-12-10','2026-12-18')")["extra"]
    for h in ("GOAL", "CONTEXT", "SOURCE", "EXPECTATIONS", "STYLE GUIDE", "OUTPUT FORMAT", "EVIDENCE", "TREND SUMMARY FOR THIS PERIOD"):
        assert h in p, h
    assert "maximum 500 characters including spaces. Aim for 300 to 400." in p and "pithy, 2 to 6 words" in p
    assert "Do not state or imply any avalanche hazard level" in p and "Do not say that no avalanches occurred" in p
    assert "Wind slab listed in 3 of 3 reports (trend: Increasing x3)" in p and "NE 3" in p        # the trend summary information
    assert p.count("--- REPORT PUBLISHED") == 3 and "FORECAST ONLY" in p and "Observed weather: Light overnight showers" in p
    assert "avalanche hazard will be" not in p.lower() and "avalanche hazard is" not in p.lower()
    assert "Observed hazard" not in p and "Forecast hazard" not in p and "TITLE:" in p and "REMEMBER: no hazard level" in p
    assert "Marquis well" in p and "max temperature gradient 0.0" in p
    gaps = [l for l in p.splitlines() if l.startswith("DAYS WITH NO REPORT COLLECTED:")][0]
    assert "Thu 10 Dec" in gaps and "Wed 16 Dec" not in gaps

def test_summary_window_defaults_follow_thursday_to_thursday(tmp_path):
    d, html = build(tmp_path)
    r = run_js(html, "[__test.defaults('2026-12-17'),__test.defaults('2026-12-18'),__test.defaults('2026-12-16')]")["extra"]
    assert r[0] == {"start": "2026-12-10", "end": "2026-12-17"} and r[1] == {"start": "2026-12-17", "end": "2026-12-18"} and r[2] == {"start": "2026-12-10", "end": "2026-12-16"}

def test_summary_empty_window_is_all_gaps_and_still_safe(tmp_path):
    d, html = build(tmp_path)
    p = run_js(html, "__test.prompt('2026-11-01','2026-11-03')")["extra"]
    assert "REPORTS COLLECTED: 0" in p and "SNOW PROFILES IN THE PERIOD: none retrieved" in p and "Sun 1 Nov" in p

def test_summary_panel_renders_for_copilot(tmp_path):
    d, html = build(tmp_path)
    s = run_js(html)["summary"]
    assert "Copy Prompt" in s and 'href="https://m365.cloud.microsoft/chat"' in s and "Open Copilot" in s and 'rel="noopener noreferrer"' in s
    assert "Download as file" in s and "claude" not in s.lower()
    assert "Check your draft" not in s and "Paste Copilot" not in s and "sm_draft" not in html

def synthetic_week(tmp_path, band=False):
    """SYNTHETIC: eight long reports and five profiles, to force the prompt to shorten itself."""
    reports = []
    for i in range(8):
        day, pdf = f"2026-12-{10 + i}", i % 2 == 1
        reports.append({"report_id": 13550 + i, "feed_date": day, "source_url": "https://x", "pdf_urls": [], "pdf_only": pdf, "warnings": [],
                        "forecast_valid_from": f"{day}T18:00:00", "forecast_valid_to": f"2026-12-{11 + i}T18:00:00",
                        "problems": [{"name": "Wet snow" if band else "Wind slab", "elevation_text": "900m\u20131200m" if band else "1000m", "elevation_band_m": [900, 1200] if band else None, "trend": "Increasing", "trend_note": "Windslab will develop.", "likely_locations": [], "aspects": ["N", "NE"]}],
                        "forecast_stability": "Windslab will form on lee slopes. " * 20, "forecast_weather": "Winds will back southerly and ease. " * 18, "forecast_comments": "Accumulations should be avoidable. " * 10,
                        "observed_weather": None if pdf else "Strong winds and snow showers at all levels. " * 16, "observed_stability": None if pdf else "Snowpack stable and well bonded. " * 18,
                        "mountain_conditions": None if pdf else "Limited patchy snow. Winds 40 mph. " * 12})
    profiles = [{"profile_id": 100 + i, "source_url": "https://x", "observed_at": f"2026-12-{11 + i}T12:00", "location": "Marquis well", "altitude_m": 1150, "aspect_deg": 10, "snow_depth_cm": 55, "air_temp_c": 1.6,
                 "snow_temps": [{"depth_cm": d, "temp_c": -0.5} for d in range(0, 50, 10)], "max_temp_gradient_c_per_10cm": 0.5} for i in range(5)]
    f = tmp_path / "syn.json"
    f.write_text(json.dumps({"generated_at": "2026-12-17T06:00:00+00:00", "reports": reports[:5], "history": reports, "profiles": profiles, "failures": []}))
    build_site.build(f, tmp_path / "syn.html", tmp_path / "none.json")
    return (tmp_path / "syn.html").read_text()

def test_prompt_shortens_to_fit_the_chosen_limit(tmp_path):
    html = synthetic_week(tmp_path)
    r = run_js(html, "[__test.compose('2026-12-10','2026-12-17',100000),__test.compose('2026-12-10','2026-12-17',16000),__test.compose('2026-12-10','2026-12-17',8000),__test.compose('2026-12-10','2026-12-17',4000)]")["extra"]
    full, big, mid, small = r
    assert full["level"] == 0 and not full["over"] and "shortened to fit" not in full["text"]
    assert big["level"] >= 1 and big["chars"] <= 16000 and not big["over"]
    assert mid["level"] >= 1 and mid["chars"] <= 8000 and not mid["over"] and "shortened to fit the prompt length" in mid["text"]      # a normal full week fits 8,000
    assert (small["chars"] <= 4000) == (not small["over"])                       # the flag is honest about whether it fits
    for x in r:
        assert "avalanche hazard will be" not in x["text"].lower() and "maximum 500 characters" in x["text"] and "REMEMBER: no hazard level" in x["text"]
        assert "TREND SUMMARY FOR THIS PERIOD" in x["text"]                        # trend information survives shortening


def test_elevation_band_is_shown_as_a_band_on_cards_detail_and_in_the_prompt(tmp_path):
    html = synthetic_week(tmp_path, band=True)
    o = run_js(html, "__test.compose('2026-12-10','2026-12-17',100000).text")
    assert "900m\u20131200m band" in o["cards"] and "900m\u20131200m (elevation band)" in o["detail"]
    assert "(elevation band 900m\u20131200m)" in o["extra"]


def test_no_distinct_problem_gets_a_blank_placeholder_rose_like_every_other_card(tmp_path):
    rep = {"report_id": 1, "feed_date": "2026-12-24", "source_url": "https://x", "pdf_urls": [], "pdf_only": False, "warnings": [],
           "forecast_valid_from": "2026-12-24T18:00:00", "forecast_valid_to": "2026-12-25T18:00:00", "observed_hazard": "Low", "forecast_hazard": "Low",
           "problems": [{"name": "No distinct avalanche problem", "elevation_text": None, "trend": None, "trend_note": None, "likely_locations": [], "aspects": None}]}
    f = tmp_path / "np.json"
    f.write_text(json.dumps({"generated_at": "2026-12-27T06:00:00+00:00", "reports": [rep], "history": [rep], "profiles": [], "failures": []}))
    build_site.build(f, tmp_path / "np.html", tmp_path / "none.json")
    c = run_js((tmp_path / "np.html").read_text())["cards"]
    assert c.count("<svg") == 1 and "No aspects apply" in c and "aspects not read" not in c
    assert "opacity:.55" in c and "fill:var(--ok)" not in c                      # an outline with no sector shaded, dimmed as a placeholder
    assert 'aria-label="No aspects apply"' in c


def _many(tmp_path, n_reports=8, n_profiles=8, fh=None):
    """SYNTHETIC: eight reports and eight profiles, to check ordering, the accordion and the Considerable +/- label."""
    reps = [{"report_id": 100 + i, "feed_date": f"2026-12-{10 + i:02d}", "source_url": "https://x", "pdf_urls": [], "pdf_only": False, "warnings": [],
             "forecast_valid_from": f"2026-12-{10 + i:02d}T18:00:00", "forecast_valid_to": f"2026-12-{11 + i:02d}T18:00:00", "observed_hazard": "Low", "forecast_hazard": "Low",
             "problems": []} for i in range(n_reports)]
    profs = [{"profile_id": 200 + i, "source_url": "https://y", "observed_at": f"2026-12-{10 + i:02d}T11:30", "location": "Coire Cas", "altitude_m": 1150, "aspect_deg": 10,
              "snow_depth_cm": 50, "air_temp_c": 1.0, "summit_air_temp_c": -1.0, "observed_hazard": "Moderate", "forecast_hazard": fh if i == n_profiles - 1 else "Low",
              "snow_temps": [{"depth_cm": 0, "temp_c": -1.0}, {"depth_cm": 10, "temp_c": -2.0}]} for i in range(n_profiles)]
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"generated_at": "2026-12-30T06:00:00+00:00", "reports": reps, "history": reps, "profiles": profs, "failures": []}))
    build_site.build(f, tmp_path / "m.html", tmp_path / "none.json")
    return run_js((tmp_path / "m.html").read_text())

def test_eight_days_newest_first_with_the_second_four_in_an_accordion(tmp_path):
    o = _many(tmp_path)
    c, sp = o["cards"], o["sp"]
    for html in (c, sp):
        head, _, rest = html.partition('<details class="more">')
        assert "See the next four" in rest and head.count('class="card') == 4 and rest.count('class="card') == 4
    # newest first: 17 Dec report is top-left, the 10 Dec report is last; same for profiles
    assert c.index("Published Thu 17 Dec") < c.index("Published Wed 16 Dec") < c.index("Published Fri 11 Dec") < c.index("Published Thu 10 Dec")
    assert sp.index("Original profile 207") < sp.index("Original profile 206") < sp.index("Original profile 201") < sp.index("Original profile 200")
    assert c.index("Published Mon 14 Dec") < c.index('<details class="more">') < c.index("Published Sun 13 Dec")   # first four visible, 13 Dec and older inside

def test_fewer_than_five_days_has_no_accordion(tmp_path):
    o = _many(tmp_path, 3, 3)
    assert "<details" not in o["cards"] and "<details" not in o["sp"]

@pytest.mark.parametrize("fh,cls", [("Considerable -", "h-considerable"), ("Considerable +", "h-considerable"), ("Moderate", "h-moderate")])
def test_forecast_hazard_suffix_is_shown_and_coloured_by_the_base_category(tmp_path, fh, cls):
    sp = _many(tmp_path, fh=fh)["sp"]
    assert f'<span class="b {cls}">\u25cf {fh.upper()}</span>' in sp and "NOT PUBLISHED" not in sp


def test_tabs_split_data_from_tools_and_daily_log_comes_first_in_tools():
    h = (pathlib.Path(__file__).parent.parent / "build_site.py").read_text()
    data_part, tools_part = h.split('<div id="panel_tools"')
    for sec in ("Timeline", "Daily detail", "Snow profiles", "Source and data quality"):
        assert f"<h2>{sec}</h2>" in data_part and f"<h2>{sec}</h2>" not in tools_part
    order = [tools_part.index(x) for x in ("Information for the Daily Log", "Forecaster links", "Weekly snowpack summary")]
    assert order == sorted(order)

def test_daily_log_fields_and_published_text(tmp_path):
    d, html = build(tmp_path)
    o = run_js(html)
    dl = o["dlog"]
    for x in ("Summit air temp", "Wind speed (gusts)", "Wind direction", "Weather considerations and ground conditions", "Snow or weather warnings in place", "weather.metoffice.gov.uk/observations/gfjkvjeuz#?date=20"):
        assert x in dl
    assert dl.count("<option>") == 16 and "Published by SAIS, report of" in dl
    assert "undefined" not in dl and "NaN" not in dl
    assert len(re.findall(r'id="dl_txt"', dl)) == 1 and 'id="sm_txt"' not in dl


def test_daily_log_text_follows_the_boxes_and_tabs_switch(tmp_path):
    d, html = build(tmp_path)
    extra = ("(['panel_data','panel_tools','tab_data','tab_tools'].forEach(function(i){document.getElementById(i)}),els.dl_t.value='-2.5',els.dl_w1.value='12',els.dl_w2.value='20',els.dl_d.value='NW',els.dl_c.value='Icy paths above 1000 m',els.dl_x.value='',"
             "els.dl_t.oninput(),{txt:els.dl_txt.value,"
             "after:(showTab('tools'),[els.panel_data.hidden,els.panel_tools.hidden,els.tab_tools.className]),back:(showTab('data'),[els.panel_data.hidden,els.panel_tools.hidden])})")
    x = run_js(html, extra)["extra"]
    assert x["txt"].splitlines()[1:] == ["Summit air temp (Cairn Gorm): -2.5\u00b0C", "Wind speed (gusts): 12\u201320 mph", "Wind direction: NW",
                                         "Weather considerations and ground conditions: Icy paths above 1000 m", "Snow or weather warnings in place: not entered"]
    assert x["after"] == [True, False, "tab on"] and x["back"] == [False, True]


def _met_build(tmp_path, met):
    rep = {"report_id": 1, "feed_date": "2026-12-24", "source_url": "https://x", "pdf_urls": [], "pdf_only": False, "warnings": [], "problems": [], "forecast_valid_from": "2026-12-24T18:00:00", "forecast_valid_to": "2026-12-25T18:00:00"}
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"generated_at": "2026-12-27T06:00:00+00:00", "reports": [rep], "history": [rep], "profiles": [], "failures": []}))
    mp = tmp_path / "met.json"
    mp.write_text(json.dumps(met))
    build_site.build(f, tmp_path / "m.html", tmp_path / "none.json", mp)
    return (tmp_path / "m.html").read_text()


def test_met_office_recorded_values_fill_the_daily_log_and_say_where_they_came_from(tmp_path):
    from datetime import datetime, timezone
    met = {"ok": True, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "station": "Cairn Gorm Summit (Moray)", "source_url": "https://weather.metoffice.gov.uk/observations/gfjkvjeuz", "error": None,
           "temp": {"c": -4.6, "date": "2027-01-01", "time": "01:00"}, "wind": {"mph": 12.0, "gust_mph": 20.0, "dir": "NNW", "date": "2027-01-01", "time": "01:00"}}
    html = _met_build(tmp_path, met)
    extra = "(document.getElementById('dl_txt'),{t:els.dl_t.value,w1:els.dl_w1.value,w2:els.dl_w2.value,d:els.dl_d.value,txt:els.dl_txt.value})"
    o = run_js(html, extra)
    assert "Recorded at Cairn Gorm Summit (Moray)" in o["dlog"] and "-4.6\u00b0C" in o["dlog"] and "These are recorded values, not forecast" in o["dlog"] and "Not current" not in o["dlog"]
    x = o["extra"]
    assert (x["t"], x["w1"], x["w2"], x["d"]) == ("-4.6", "12", "20", "NNW")
    lines = x["txt"].splitlines()
    assert lines[1] == "Summit air temp (Cairn Gorm): -4.6\u00b0C (Met Office, recorded 01:00)" and lines[2].startswith("Wind speed (gusts): 12\u201320 mph (Met Office, recorded 01:00)") and lines[3] == "Wind direction: NNW (Met Office, 16-point)"

def test_met_office_failure_or_stale_reading_is_flagged_and_not_filled_in(tmp_path):
    failed = {"ok": False, "checked_at": "2027-01-01T22:00:00+00:00", "error": "ObsError: page structure changed", "source_url": "https://m", "station": "Cairn Gorm Summit (Moray)",
              "last_good": {"ok": True, "checked_at": "2027-01-01T08:00:00+00:00", "source_url": "https://m", "station": "Cairn Gorm Summit (Moray)", "temp": {"c": -3.0, "date": "2027-01-01", "time": "07:00"}, "wind": None}}
    o = run_js(_met_build(tmp_path, failed), "(document.getElementById('dl_txt'),els.dl_t.value||'')")
    assert "Not current" in o["dlog"] and "last good reading" in o["dlog"] and o["extra"] == ""
    none = run_js(_met_build(tmp_path, {"ok": False, "checked_at": "T", "error": "ObsError: x", "source_url": "https://m"}))
    assert "Met Office observations not available" in none["dlog"]
