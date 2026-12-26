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
    d = fr.run(out=tmp_path / "r.json", pause=0, get=get, get_bytes=gb, now="2026-12-18T22:00:00+00:00", saved_dir=tmp_path / "none")
    build_site.build(tmp_path / "r.json", tmp_path / "i.html", tmp_path / "none.json")
    return d, (tmp_path / "i.html").read_text()

def run_js(html, extra="null"):
    code = re.findall(r"<script>(.*?)</script>", html, re.S)[0]
    data = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</")
    stub = "var __test={};var els={};global.document={getElementById:function(i){if(i==='data')return{textContent:%s};return els[i]=els[i]||{innerHTML:'',textContent:''}}};\n" % json.dumps(data)
    tail = "\nconsole.log(JSON.stringify({cards:els.cards.innerHTML,sticky:els.sticky.innerHTML,detail:els.detail.innerHTML,sp:els.sp.innerHTML,links:els.links.innerHTML,dq:els.dq.innerHTML,summary:els.summary.innerHTML,extra:(function(){return " + extra + "})()}));"
    r = subprocess.run(["node", "-e", stub + code + tail], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[:500]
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
    assert "Download as file" in s and "Check your draft before publishing" in s and "claude" not in s.lower()

def synthetic_week(tmp_path):
    """SYNTHETIC: eight long reports and five profiles, to force the prompt to shorten itself."""
    reports = []
    for i in range(8):
        day, pdf = f"2026-12-{10 + i}", i % 2 == 1
        reports.append({"report_id": 13550 + i, "feed_date": day, "source_url": "https://x", "pdf_urls": [], "pdf_only": pdf, "warnings": [],
                        "forecast_valid_from": f"{day}T18:00:00", "forecast_valid_to": f"2026-12-{11 + i}T18:00:00",
                        "problems": [{"name": "Wind slab", "elevation_text": "1000m", "trend": "Increasing", "trend_note": "Windslab will develop.", "likely_locations": [], "aspects": ["N", "NE"]}],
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

def test_draft_checker_counts_characters_and_flags_hazard_wording(tmp_path):
    d, html = build(tmp_path)
    ok = "TITLE: Thaw, then fresh windslab\nSUMMARY: " + ("word " * 70).strip() + "\nCHARACTERS: 349"
    over = "Thaw then windslab\n" + ("word " * 105).strip()
    hz = "Windslab\nConditions were mostly stable with a low avalanche hazard on most slopes."
    noav = "Windslab\nNo avalanches occurred this week and the snowpack is firm."
    short = "Title here\nShort text."
    r = run_js(html, "[__test.check(%s),__test.check(%s),__test.check(%s),__test.check(%s),__test.check(%s),__test.check('')]" % tuple(json.dumps(x) for x in (ok, over, hz, noav, short)))["extra"]
    assert r[0]["n"] == 349 and r[0]["status"] == "target" and r[0]["title"] == "Thaw, then fresh windslab" and r[0]["tw"] == 4 and not r[0]["hazard"]
    assert r[1]["n"] == 524 and r[1]["status"] == "over"
    assert r[2]["hazard"] is True and r[3]["noav"] is True and r[4]["status"] == "short" and r[5] is None


def test_hazard_colours_are_the_official_eaws_values_and_pills_use_them(tmp_path):
    d, html = build(tmp_path)
    for rule in (".b.h-low{background:#ccff66", ".b.h-moderate{background:#ffff00", ".b.h-considerable{background:#ff9900", ".b.h-high{background:#ff0000", ".b.h-very-high{background:#000"):
        assert rule in html, rule
    assert "#ffe600" not in html and "#e5001a" not in html                       # earlier approximations are gone
    o = run_js(html)
    assert 'class="b h-low"' in o["cards"] and 'class="b h-low"' in o["sp"]

def test_section_order_timeline_first_summary_just_above_data_quality(tmp_path):
    d, html = build(tmp_path)
    body = html[html.index("<main>"):html.index('<script id="data"')]
    ids = ['id="sticky"', 'id="alerts"', 'id="cards"', 'id="detail"', 'id="sp"', 'id="links"', 'id="summary"', 'id="dq"']
    pos = [body.index(x) for x in ids]
    assert pos == sorted(pos)                                     # timeline is the first content after the sticky and alerts
    assert "Trend at a glance" not in html and 'id="trend"' not in body and 'id="facts"' not in body

def test_sticky_banner_is_distinct_and_unknown_state_stays_amber(tmp_path):
    import datetime
    d, html0 = build(tmp_path)
    now = datetime.datetime.now(datetime.timezone.utc)
    def sticky_html(**kw):
        (tmp_path / "st.json").write_text(json.dumps(kw))
        build_site.build(tmp_path / "r.json", tmp_path / "s.html", tmp_path / "st.json")
        return run_js((tmp_path / "s.html").read_text())["sticky"]
    live = sticky_html(ok=True, live=True, checked_at=now.isoformat(), title="Forecast provision in Torridon", text="Forecast provision in Torridon\nBody text", source_url="https://www.sais.gov.uk/")
    assert 'class="sticky-live"' in live and "STICKY IS LIVE" in live and "Body text" in live and 'class="note"' not in live
    old = sticky_html(ok=True, live=True, checked_at=(now - datetime.timedelta(hours=10)).isoformat(), title="T", text="T", source_url="https://www.sais.gov.uk/")
    assert 'class="note"' in old and "status unknown" in old and "sticky-live" not in old
    assert sticky_html(ok=True, live=False, checked_at=now.isoformat(), source_url="x") == ""

def test_source_and_data_quality_section(tmp_path):
    d, html = build(tmp_path)
    q = run_js(html)["dq"]
    assert "Latest report page (full report)" in q and "Official PDF (forecast part only)" in q and "Not retrieved" in q
    assert "Last collection:" in q and "Snow profiles:" in q and "Collection problems:" in q and "no check recorded" in q
    assert "#ccff66" not in q and "black with a red border" not in q and "EAWS" not in q      # the colour note is not shown on the page


def test_footer_copyright_and_no_index(tmp_path):
    d, html = build(tmp_path)
    assert '<footer class="foot">&copy; 2026 Scottish Avalanche Information Service / James Thacker. Internal Use Only.</footer>' in html
    assert '<meta name="robots" content="noindex, nofollow">' in html and "EAWS publishes no colour" not in html
