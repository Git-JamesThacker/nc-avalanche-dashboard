import pathlib, pytest
from sais_parser import parse_report, ParseError

FIX = pathlib.Path(__file__).parent / "fixtures"
real = (FIX / "report_13561_trimmed.html").read_text()   # trimmed REAL markup

def test_real_report_core_fields():
    r = parse_report(real)
    assert r["area"] == "Northern Cairngorms"
    assert r["report_id"] == 13561
    assert r["forecast_valid_from"] == "2026-12-16T18:00:00"
    assert r["forecast_valid_to"] == "2026-12-17T18:00:00"
    assert r["forecast_hazard"] == "Low"
    assert r["observed_hazard"] == "Low"
    assert r["observations_date"] == "2026-12-16"
    assert r["warnings"] == []

def test_observed_and_forecast_kept_separate():
    r = parse_report(real)
    assert "forecast" in r["forecast_stability"].lower() or "will" in r["forecast_stability"]
    assert "gales" in r["observed_weather"]
    assert r["forecast_weather"] != r["observed_weather"]

def test_problem_parsed_as_published():
    p = parse_report(real)["problems"]
    assert len(p) == 1 and p[0]["name"] == "Wind slab"
    assert p[0]["elevation_text"] == "1000m"
    assert p[0]["trend"] == "Increasing"
    assert p[0]["likely_locations"] == ["Gully Tops", "Coire Headwalls"]
    assert p[0]["distribution_raw"][0] == ("Widespread", "gray")   # raw, not interpreted

def test_snow_profiles_newest_first_with_ids():
    sp = parse_report(real)["snow_profiles"]
    assert [x["profile_id"] for x in sp] == [21189, 21187, 21186, 21183, 21182]
    assert sp[0]["observed_at"] == "2026-12-16T12:25"

def test_pdf_links():
    assert parse_report(real)["pdf_urls"][0].endswith("/_pdf/13561/")

# ---- SYNTHETIC fixtures (derived from the real markup, edited) ----
def test_synthetic_no_problems_section_empty():
    html = real.replace('<div class="problem">', '<div class="x">')
    assert parse_report(html)["problems"] == []

def test_synthetic_unknown_hazard_not_invented():
    html = real.replace("Low Avalanche Hazard", "No Avalanche Hazard")
    r = parse_report(html)
    assert r["forecast_hazard"] is None and r["warnings"]

def test_synthetic_missing_observed_sentence():
    html = real.replace("The avalanche hazard is Low.", "")
    r = parse_report(html)
    assert r["observed_hazard"] is None and any("Observed hazard" in w for w in r["warnings"])

def test_synthetic_higher_category_recognised():
    html = real.replace("Low Avalanche Hazard", "Considerable Avalanche Hazard")
    assert parse_report(html)["forecast_hazard"] == "Considerable"

def test_synthetic_structure_change_raises():
    with pytest.raises(ParseError):
        parse_report("<html><body><h1>Something else</h1></body></html>")


def test_aspects_read_from_compass_wedges_real_16_dec():
    assert parse_report(real)["problems"][0]["aspects"] == ["N", "NE", "E", "NW"]      # blue: NW, N, NE, E

def test_synthetic_aspects_follow_the_fills():
    flipped = real.replace('style="fill: #0670b8;" d="M0 0Z"/><path class="cls-3" d="M0 0Z"/></g><g><path style="fill: #d6d6d6;" d="M0 0Z"/>', 'style="fill: #d6d6d6;" d="M0 0Z"/><path class="cls-3" d="M0 0Z"/></g><g><path style="fill: #0670b8;" d="M0 0Z"/>', 1)
    assert parse_report(flipped)["problems"][0]["aspects"] == ["N", "NE", "E", "W"]   # NW off, W on

def test_synthetic_missing_wedge_gives_none_and_warning():
    broken = real.replace('<g><path style="fill: #d6d6d6;" d="M0 0Z"/><path class="cls-3" d="M0 0Z"/></g>', '', 1)
    r = parse_report(broken)
    assert r["problems"][0]["aspects"] is None and any("compass not read" in w for w in r["warnings"])
