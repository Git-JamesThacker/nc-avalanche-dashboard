"""SYNTHETIC page built from the row markup the GitHub runner actually received from the Met Office on 1 Jan 2027
(tag names, classes and data-attributes copied from the diagnose log; the wrapping <table> and the values are invented)."""
import json, pytest
import met_obs


def _day(times, temps, winds, gusts):
    r = '<table><tr class="step-time"><th class="screen-reader-only"><span>Time</span></th>' + "".join(f'<td> <div class="time-step-hours">{t}</div> </td>' for t in times) + "</tr>"
    r += '<tr class="hidden"><th colspan="2"><div><span>Weather</span></div></th></tr>'
    r += '<tr class="step-temp"><th class="screen-reader-only"><span>Temperature</span></th>' + "".join(
        '<td><div class="no-data">\u2013</div></td>' if t is None else
        f'<td style="padding-top:40px" data-temp="{round(t)}"> <div data-unit="temperature" data-c="{t}\u00b0" data-f="22\u00b0"> {t}\u00b0<span class="screen-reader-only"> Celsius</span> </div> </td>' for t in temps) + "</tr>"
    r += '<tr class="step-wind"><th class="screen-reader-only"><span>Wind direction and speed</span></th>' + "".join(
        '<td><div class="no-data">\u2013</div></td>' if w is None else
        f'<td> <div role="img" data-value="6.3" data-unit="windSpeed" data-mph="{w[0]}" data-kph="23" aria-label="x"> <span class="wind-direction-and-speed"> <span class="icon" data-type="wind" data-value="{w[1]}"></span> {w[1]} </span> </div> </td>' for w in winds) + "</tr>"
    r += '<tr><th scope="row" class="screen-reader-only" colspan="2">Wind gust <span>(mph)</span></th></tr>'
    r += '<tr><th class="screen-reader-only"><span>Wind gust</span></th>' + "".join(
        '<td><div class="no-data">\u2013</div></td>' if g is None else f'<td> <div data-unit="windSpeed" data-mph="{g}" data-kph="32">{g}</div> </td>' for g in gusts) + "</tr></table>"
    return r


def page(days, dates=("2026-12-30", "2026-12-31", "2027-01-01")):
    tabs = "".join(f'<li class="day-tab" id="dayTab{i}" data-date="{d}"><a href="#?date={d}"></a></li>' for i, d in enumerate(dates))
    return f"<html><body><ul>{tabs}</ul>" + "".join(days) + "</body></html>"


DAYS = [_day(["23:00"], [-5.8], [(14, "W")], [20]),
        _day(["00:00", "01:00"], [-5.7, -5.4], [(15, "WNW"), (38, "W")], [19, 49]),
        _day(["00:00", "01:00", "02:00"], [-5.0, -4.6, None], [(20, "NW"), (12, "NNW"), None], [30, 20, None])]


def test_latest_recorded_values_each_with_their_own_time():
    rows = met_obs.parse_observations(page(DAYS))
    assert len(rows) == 6 and rows[0]["date"] == "2026-12-30" and rows[-1]["date"] == "2027-01-01"
    s = met_obs.summarise(rows)
    assert s["temp"] == {"c": -4.6, "date": "2027-01-01", "time": "01:00"}                 # 02:00 has no data, so the latest RECORDED hour is used
    assert s["wind"] == {"mph": 12.0, "gust_mph": 20.0, "dir": "NNW", "date": "2027-01-01", "time": "01:00"}   # 16-point direction kept as published


def test_no_data_everywhere_is_an_error_not_a_guess(tmp_path):
    empty = [_day(["00:00"], [None], [None], [None])] * 3
    r = met_obs.run(tmp_path / "o.json", get=lambda u: page(empty), now="T")
    assert r["ok"] is False and "no recorded values" in r["error"] and r.get("temp") is None


def test_structure_change_fails_loudly(tmp_path):
    r = met_obs.run(tmp_path / "o.json", get=lambda u: page(DAYS, dates=("2026-12-31", "2027-01-01")), now="T")
    assert r["ok"] is False and "cannot match days" in r["error"]
    r = met_obs.run(tmp_path / "o.json", get=lambda u: "<html><body>Just a moment...</body></html>", now="T")
    assert r["ok"] is False


def test_unordered_hours_are_rejected():
    bad = [_day(["02:00", "01:00"], [1, 2], [(1, "N"), (1, "N")], [2, 2])] * 3
    with pytest.raises(met_obs.ObsError):
        met_obs.parse_observations(page(bad))


def test_failed_run_keeps_the_last_good_reading_marked_as_such(tmp_path):
    f = tmp_path / "o.json"
    good = met_obs.run(f, get=lambda u: page(DAYS), now="T1")
    assert good["ok"] and good["recent"][-1]["time"] == "02:00"
    def down(u): raise OSError("down")
    bad = met_obs.run(f, get=down, now="T2")
    assert bad["ok"] is False and bad["last_good"]["checked_at"] == "T1" and bad["last_good"]["temp"]["c"] == -4.6
    again = met_obs.run(f, get=down, now="T3")
    assert again["last_good"]["checked_at"] == "T1"
