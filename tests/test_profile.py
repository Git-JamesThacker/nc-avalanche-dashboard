import pathlib, pytest
from sais_profile import parse_profile
from sais_parser import ParseError
real = (pathlib.Path(__file__).parent / "fixtures" / "profile_21182_trimmed.html").read_text()   # trimmed REAL markup

def test_location_fields():
    p = parse_profile(real, source_url="https://www.sais.gov.uk/snow_profile/21182/")
    assert (p["profile_id"], p["area"], p["observed_at"]) == (21182, "Northern Cairngorms", "2026-12-12T10:45")
    assert (p["location"], p["grid"], p["altitude_m"], p["aspect_deg"], p["incline_deg"], p["observer"]) == ("Marquis well", "008045", 1150.0, 10.0, 20.0, "KG")

def test_weather_and_hazard():
    p = parse_profile(real)
    assert p["air_temp_c"] == 1.6 and p["summit_air_temp_c"] == 1.3 and p["snow_depth_cm"] == 55.0
    assert p["cloud_pct"] == 100.0 and p["wind_dir_deg"] == 190.0 and p["rain_at_900"] == "Y"
    assert p["observed_hazard"] == "Low" and p["forecast_hazard"] == "Low" and p["warnings"] == []

def test_na_becomes_none():
    assert parse_profile(real)["summit_wind_speed_mph"] == 0.0 and parse_profile(real.replace("<td>0mph</td>", "<td>N/A</td>"))["summit_wind_speed_mph"] is None

def test_gradient_layers_temps():
    p = parse_profile(real)
    assert p["max_temp_gradient_c_per_10cm"] == 0.0
    assert [l["depth_cm"] for l in p["layers"]] == [2.0, 40.0, 55.0] and p["layers"][0]["R"] == "P" and p["layers"][0]["e"] == "Wet glove"
    assert [t["depth_cm"] for t in p["snow_temps"]] == [0, 10, 20, 30, 40] and all(t["temp_c"] == 0.0 for t in p["snow_temps"])

def test_synthetic_negative_temps_and_bad_hazard():
    p = parse_profile(real.replace("<td>10</td><td>0.0</td>", "<td>10</td><td>-3.5</td>").replace("<td>Low</td><td><b>Forecast", "<td>Medium</td><td><b>Forecast"))
    assert p["snow_temps"][1]["temp_c"] == -3.5 and p["observed_hazard"] is None and p["warnings"]

def test_synthetic_missing_temps_warns():
    p = parse_profile(real.replace('id="sp_temps"', 'id="gone"'))
    assert p["snow_temps"] == [] and any("temperature" in w for w in p["warnings"])

def test_wrong_page_raises():
    with pytest.raises(ParseError):
        parse_profile("<html><h1>Page not found</h1></html>")


def _with_forecast(value):
    import re
    out = re.sub(r"(Forecast aval\. hazard:</b></td>\s*<td>)[^<]*", lambda m: m.group(1) + value, real)
    return out

@pytest.mark.parametrize("text,expected", [("Considerable -", "Considerable -"), ("Considerable +", "Considerable +"), ("considerable+", "Considerable +"),
                                           ("Moderate \u2212", "Moderate -"), ("Low", "Low"), ("Very High", "Very High")])
def test_synthetic_hazard_keeps_the_plus_or_minus_as_published(text, expected):
    """SYNTHETIC variants of the real page: SAIS profile forecast hazard can read 'Considerable -' or 'Considerable +'."""
    p = parse_profile(_with_forecast(text))
    assert p["forecast_hazard"] == expected and not any("Forecast" in w for w in p["warnings"])

def test_synthetic_unknown_hazard_is_still_left_empty():
    p = parse_profile(_with_forecast("Medium +"))
    assert p["forecast_hazard"] is None and any("Forecast" in w for w in p["warnings"])
