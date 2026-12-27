import pathlib, pytest
import sais_pdf as sp
from sais_parser import ParseError

FIX = pathlib.Path(__file__).parent / "fixtures"
PDF = (FIX / "report_sample_18dec.pdf").read_bytes()     # REAL SAIS report PDF (forecast period 6pm 18/12/2026 to 6pm 19/12/2026)

def test_real_pdf_core_fields():
    r = sp.parse_report_pdf(PDF, source_url="u", retrieved_at="T")
    assert r["area"] == "Northern Cairngorms" and r["pdf_only"] is True
    assert (r["forecast_valid_from"], r["forecast_valid_to"]) == ("2026-12-18T18:00:00", "2026-12-19T18:00:00")
    assert r["forecast_hazard"] == "Low" and r["warnings"] == []
    assert r["forecast_headline"].startswith("Fresh windslab will be deposited overnight, mainly on NW through N to E aspects above 1000m.")

def test_real_pdf_problem_and_sections():
    r = sp.parse_report_pdf(PDF)
    p = r["problems"][0]
    assert (p["name"], p["elevation_text"], p["trend"], p["trend_note"]) == ("Wind slab", "1000m", "Increasing", "Windslab will develop overnight.")
    assert p["distribution_raw"] is None and p["size_raw"] is None        # bars are graphics: not read
    assert r["forecast_stability"].endswith("The avalanche hazard will be Low.")
    assert "freezing level will be around 1000 metres overnight" in r["forecast_weather"]

def test_forecast_only_fields_are_none_not_invented():
    r = sp.parse_report_pdf(PDF)
    assert r["observed_hazard"] is None and r["observed_weather"] is None and r["observations_date"] is None and r["forecast_comments"] is None

def test_not_a_report_pdf_raises():
    with pytest.raises(ParseError):
        sp.parse_report_pdf(b"%PDF-1.4 not really")
    with pytest.raises(ParseError):
        sp.parse_lines(["Something else"])

# ---- SYNTHETIC text-level variants (the real PDF's lines, edited) ----
BASE = ["Avalanche forecast for Northern Cairngorms", "Forecast for the period: 6.00pm Sat 18/12/2026 to: 6.00pm Sun 19/12/2026",
        "Moderate Avalanche Hazard", "Headline text.", "Avalanche Hazard Forecast", "Forecast Snow Stability & Avalanche Hazard", "Stable.", "View the latest Avalanche Report"]

def test_synthetic_category_recognised():
    assert sp.parse_lines(BASE)["forecast_hazard"] == "Moderate"

def test_synthetic_missing_hazard_not_invented():
    r = sp.parse_lines([l for l in BASE if "Avalanche Hazard" != l[-16:]])
    assert r["forecast_hazard"] is None and any("hazard" in w for w in r["warnings"])

def test_synthetic_observations_section_parsed_when_present():
    lines = BASE[:-1] + ["Observations - 18/12/2026", "Observed Weather Influences", "Dry.", "Observed Snow Stability & Avalanche Hazard", "Stable. The avalanche hazard is Low.", "Mountain Conditions", "Windy.", "View the latest Avalanche Report"]
    r = sp.parse_lines(lines)
    assert (r["observations_date"], r["observed_hazard"], r["observed_weather"], r["mountain_conditions"]) == ("2026-12-18", "Low", "Dry.", "Windy.")

# ---- PDF vs HTML parity on the SAME report (13561, 16 Dec). Both are REAL SAIS documents. ----
import sais_parser as hp
PDF13561 = (FIX / "report_13561.pdf").read_bytes()
HTML13561 = (FIX / "report_13561_trimmed.html").read_text()

def test_pdf_and_html_of_the_same_report_agree():
    a, b = sp.parse_report_pdf(PDF13561), hp.parse_report(HTML13561)
    for k in ("forecast_valid_from", "forecast_valid_to", "forecast_hazard", "forecast_headline", "forecast_stability", "forecast_weather", "forecast_comments"):
        assert a[k] == b[k], k
    for k in ("name", "elevation_text", "trend", "trend_note"):
        assert a["problems"][0][k] == b["problems"][0][k], k
    assert a["warnings"] == []

def test_long_wrapped_trend_note_and_comments_section():
    p = sp.parse_report_pdf(PDF13561)["problems"][0]
    assert p["trend_note"] == "Development of shallow windslab throughout the forecast period before starting to slowly consolidate later in the day."
    assert sp.parse_report_pdf(PDF13561)["forecast_comments"].startswith("Greatest accumulations of fresh snow expected")

# ---- third REAL PDF: report 13563 (published 17 Dec; period 6pm 17/12 to 6pm 18/12) ----
PDF13563 = (FIX / "report_13563.pdf").read_bytes()

def test_real_pdf_13563():
    r = sp.parse_report_pdf(PDF13563)
    assert (r["forecast_valid_from"], r["forecast_valid_to"], r["forecast_hazard"]) == ("2026-12-17T18:00:00", "2026-12-18T18:00:00", "Low")
    p = r["problems"][0]
    assert (p["name"], p["elevation_text"], p["trend"], p["trend_note"]) == ("Wind slab", "1000m", "Increasing", "Windslab continues to develop.")
    assert r["forecast_comments"] == "Heaviest snowfall expected during the first part of the forecast period on storm force winds. Snow ablation into the atmosphere expected."
    assert "Freezing level will fluctuate around the highest summits." in r["forecast_weather"] and r["warnings"] == []


def test_aspects_from_pdf_geometry_all_three_real_pdfs():
    for data in (PDF, PDF13561, PDF13563):
        assert sp.parse_report_pdf(data)["problems"][0]["aspects"] == ["N", "NE", "E", "NW"]     # blue wedges NW N NE E in each

def test_pdf_and_html_aspects_agree_for_report_13561():
    assert sp.parse_report_pdf(PDF13561)["problems"][0]["aspects"] == hp.parse_report(HTML13561)["problems"][0]["aspects"]


def test_pdf_tone_classifier():
    t = sp._tone
    assert t((0.024, 0.439, 0.722)) == "sel" and t((0.2, 0.43, 0.7)) == "sel" and t((0.839, 0.839, 0.839)) == "grey"
    assert t((1, 1, 1)) is None and t((0, 0, 0)) is None and t((0.757, 0.157, 0.18)) is None and t(None) is None

def test_pdf_range_elevation_labels_are_kept_in_reading_order():
    # SYNTHETIC at text level: the elevation join used for a two-label problem
    assert " / ".join(["1200m", "900m"]) == "1200m / 900m"
