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

def wedge(html, name, fill):
    """Return the page with one compass wedge's fill colour changed."""
    i = html.index(f"<!--wedge:{name}-->")
    j = html.index('style="fill: ', i) + len('style="fill: ')
    return html[:j] + fill + html[html.index(";", j):]

def test_synthetic_aspects_follow_the_fills():
    flipped = wedge(wedge(real, "NW", "#d6d6d6"), "W", "#0670b8")
    assert parse_report(flipped)["problems"][0]["aspects"] == ["N", "NE", "E", "W"]    # NW off, W on

def test_synthetic_colour_drift_and_class_fills_still_read():
    drift = real.replace("#0670b8;\" d=\"M16", "#2f6eb5;\" d=\"M16")          # NW wedge slightly different blue
    assert parse_report(drift)["problems"][0]["aspects"] == ["N", "NE", "E", "NW"]
    classes = real.replace("<defs><style>.cls-3{fill:#fff}</style></defs>", "<defs><style>.cls-3{fill:#fff}.on{fill:#0670b8}.off{fill:#d6d6d6}</style></defs>")
    for name, on in (("NW", 1), ("W", 0), ("SW", 0), ("S", 0), ("SE", 0), ("E", 1), ("NE", 1), ("N", 1)):
        i = classes.index(f"<!--wedge:{name}-->")
        j = classes.index('style="fill: ', i)
        k = classes.index('"', j + 7) + 1
        classes = classes[:j] + f'class="{"on" if on else "off"}"' + classes[k:]
    assert parse_report(classes)["problems"][0]["aspects"] == ["N", "NE", "E", "NW"]

def test_synthetic_missing_wedge_gives_none_with_reason_never_a_guess():
    broken = real.replace(real[real.index("<!--wedge:NW-->"):real.index("<!--wedge:W-->")], "")
    r = parse_report(broken)
    assert r["problems"][0]["aspects"] is None and any("not arranged as a compass" in w for w in r["warnings"])

def test_synthetic_no_drawing_is_reported():
    gone = real[:real.index("<svg>")] + real[real.index("</svg>") + 6:]
    r = parse_report(gone)
    assert r["problems"][0]["aspects"] is None and any("no drawing found" in w for w in r["warnings"])

def test_two_elevation_labels_are_a_narrow_band_shown_low_to_high():
    two = real.replace('<text transform="translate(155.35 112)">1000m</text>', '<text>1200m</text><text>900m</text>')
    q = parse_report(two)["problems"][0]
    assert q["elevations"] == ["1200m", "900m"] and q["elevation_text"] == "900m\u20131200m" and q["elevation_band_m"] == [900, 1200]
    one = parse_report(real)["problems"][0]
    assert one["elevation_text"] == "1000m" and one["elevation_band_m"] is None          # a single label stays as drawn

def test_tone_classifier():
    from sais_parser import _tone
    assert _tone("#0670b8") == "sel" and _tone("#2f6eb5") == "sel" and _tone("#d6d6d6") == "grey" and _tone("#ccc") == "grey"
    assert _tone("#fff") is None and _tone("#000000") is None and _tone("#c1282e") is None and _tone("red") is None


def test_a_zero_metre_label_is_not_shown_as_a_band():
    from sais_parser import format_elevation
    assert format_elevation(["1000m", "0m"]) == ("1000m", None) and format_elevation(["0m", "1020m"]) == ("1020m", None)
    assert format_elevation(["1200m", "900m"]) == ("900m\u20131200m", [900, 1200]) and format_elevation(["1000m"]) == ("1000m", None) and format_elevation([]) == (None, None)

def test_parse_results_carry_the_parser_version():
    from sais_parser import PARSER_VERSION
    assert parse_report(real)["parser_version"] == PARSER_VERSION
