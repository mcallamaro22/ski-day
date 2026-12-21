#!/usr/bin/env python3
"""Pull weather once a day and write data.js for the ski app. Standard library only, no AI."""
import csv, datetime as dt, io, json, re, statistics, sys, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo

# lat, lon, summit ft, SNOTEL station (None = forecast only), station ft, time zone
MOUNTAINS = {
    "jh": (43.5975, -110.8697, 10450, "689:WY:SNTL", 8170, "America/Denver"),
    "sb": (40.5810, -111.6560, 11000, "766:UT:SNTL", 9170, "America/Denver"),
    "al": (40.5884, -111.6380, 10550, "766:UT:SNTL", 9170, "America/Denver"),
    "pc": (40.6010, -111.5560, 10026, "814:UT:SNTL", 9260, "America/Denver"),
    # Loon has no SNOTEL station. Its past days are the forecasts saved in history.json.
    "lo": (44.0360, -71.6210, 3050, None, None, "America/New_York"),
}
# a second forecast point, near the bottom of each mountain
FOOT = {"jh": "43.5875,-110.8279", "sb": "40.573,-111.7", "al": "40.573,-111.7", "lo": "44.0563,-71.633", "pc": "40.6513,-111.508"}
# Stations at different heights, so each area's past temperature comes from readings near its own height.
# Stations at about the same height are grouped and the middle reading is used, since any one sensor can run warm.
HEIGHTS = {
    "jh": [["695:ID:SNTL"], ["689:WY:SNTL"], ["1082:WY:SNTL"]],
    "sb": [["1321:UT:SNTL"], ["766:UT:SNTL", "1308:UT:SNTL", "366:UT:SNTL", "814:UT:SNTL", "628:UT:SNTL"]],
    "lo": [["2069:NH:SCAN"]],
    "pc": [["684:UT:SNTL"], ["856:UT:SNTL"], ["814:UT:SNTL", "366:UT:SNTL", "628:UT:SNTL"]],
}
HEIGHTS["al"] = HEIGHTS["sb"]
FEET = {"695:ID:SNTL": 6710, "689:WY:SNTL": 8170, "1082:WY:SNTL": 9260, "1321:UT:SNTL": 6960, "766:UT:SNTL": 9170,
        "1308:UT:SNTL": 8750, "366:UT:SNTL": 8790, "814:UT:SNTL": 9260, "628:UT:SNTL": 8940, "2069:NH:SCAN": 1480,
        "684:UT:SNTL": 7590, "856:UT:SNTL": 8330}
TZ = ZoneInfo("America/Denver")  # sets which date the run is "for"
LAPSE = 3.5 / 1000  # deg F per foot


def get(url, tries=4):
    """api.weather.gov often answers 500/503 for a moment, so retry before giving up."""
    req = urllib.request.Request(url, headers={"User-Agent": "ski-day-app (personal project)",
                                               "Accept": "application/geo+json, text/csv, */*"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode()
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1 or (isinstance(e, urllib.error.HTTPError) and e.code < 500):
                raise
            time.sleep(5 * (i + 1))


def hourly(series, tz):
    """NWS gives 'start/PT6H' blocks. Return {local hour: (value, block length in hours)}."""
    out = {}
    for item in series["values"]:
        start, dur = item["validTime"].split("/")
        m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?)?", dur)
        n = int(m[1] or 0) * 24 + int(m[2] or 0)
        t = dt.datetime.fromisoformat(start)
        for i in range(n):
            if item["value"] is not None:
                out[(t + dt.timedelta(hours=i)).astimezone(tz).replace(tzinfo=None)] = (item["value"], n)
    return out


RAINY = {"rain", "rain_showers", "drizzle", "freezing_rain", "freezing_drizzle", "thunderstorms"}


def kinds(series, tz):
    """NWS 'weather' blocks -> {local hour: set of weather types}, skipping 'slight chance'."""
    out = {}
    for item in series["values"]:
        start, dur = item["validTime"].split("/")
        m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?)?", dur)
        n = int(m[1] or 0) * 24 + int(m[2] or 0)
        got = {w["weather"] for w in item["value"] if w["weather"] and w["coverage"] != "slight_chance"}
        t = dt.datetime.fromisoformat(start)
        for i in range(n):
            out[(t + dt.timedelta(hours=i)).astimezone(tz).replace(tzinfo=None)] = got
    return out


def night_low(by_hour):
    """Coldest from midnight to 8 am, or None without at least four of those hours."""
    t = [v for h, v in by_hour.items() if h < 9]
    return min(t) if len(t) >= 4 else None


def night(new, old):
    """A run in the early morning has lost the first hours of the night, so keep what the day before's run said."""
    if new["nsky"] is None:
        new["nsky"] = old.get("nsky")
    for n in new["hts"]:
        if n[4] is None:
            n[4] = next((o[4] for o in old.get("hts", []) if abs(o[0] - n[0]) < 50 and len(o) > 4), None)
    return new


def by_height(grids, day, tz):
    """The forecast at each height: [[feet, high, low, [9 am .. 3 pm], night low, [[wind, gust] 9 am .. 3 pm]], ...], lowest first."""
    out = []
    for g in grids:
        p = g["properties"]
        t = {h: round(c * 9 / 5 + 32, 1) for h, (c, _) in hourly(p["temperature"], tz).items() if h.date() == day}
        blow = [{h.hour: round(v * 0.621371) for h, (v, _) in hourly(p.get(k, {"values": []}), tz).items() if h.date() == day}
                for k in ("windSpeed", "windGust")]
        if t:
            at = {h.hour: v for h, v in t.items()}
            out.append([round(p["elevation"]["value"] * 3.28084), max(t.values()), min(t.values()),
                        [at.get(h) for h in range(9, 16)], night_low(at), [[b.get(h) for b in blow] for h in range(9, 16)]])
    return sorted(out, key=lambda n: n[0])


def forecast(grid, day, summit, tz):
    p = grid["properties"]
    elev_ft = p["elevation"]["value"] * 3.28084
    temp, sky, wind, wdir, snow, qpf = (hourly(p[k], tz) for k in
        ("temperature", "skyCover", "windSpeed", "windDirection", "snowfallAmount", "quantitativePrecipitation"))
    gust, pop, vis, level = (hourly(p.get(k, {"values": []}), tz) for k in
        ("windGust", "probabilityOfPrecipitation", "visibility", "snowLevel"))
    wx = kinds(p["weather"], tz)
    hours = [dt.datetime.combine(day, dt.time(h)) for h in range(9, 16)]
    f = lambda c: c * 9 / 5 + 32 - (summit - elev_ft) * LAPSE
    temps = [f(temp[h][0]) for h in hours if h in temp]
    all_day = [f(v) for t, (v, _) in temp.items() if t.date() == day]
    if not temps:
        raise ValueError(f"no forecast for {day}")
    windiest = max((h for h in hours if h in wind), key=lambda h: wind[h][0])
    # snow in the 48 hours before 9 am, spreading each block evenly over its hours
    end = hours[0]
    inches = sum(v / n for t, (v, n) in snow.items() if end - dt.timedelta(hours=48) <= t < end) / 25.4
    on_day = sum(v / n for t, (v, n) in snow.items() if t.date() == day) / 25.4  # this calendar day
    dawn = sum(v / n for t, (v, n) in snow.items() if t.date() == day and t.hour < 9) / 25.4  # midnight to 9 am
    skies = [sky[h][0] for h in hours if h in sky]
    dark = [v for t, (v, _) in sky.items() if t.date() == day and t.hour < 9]  # cloud from midnight to 8 am
    # rain: a rain-type forecast in an hour that is above freezing at the summit (freezing rain always counts)
    def rainy(t):
        w = wx.get(t, set())
        return bool(w & {"freezing_rain", "freezing_drizzle"}) or (bool(w & RAINY) and t in temp and f(temp[t][0]) > 32)
    rain_in = lambda keep: round(sum(v / n for t, (v, n) in qpf.items() if keep(t) and rainy(t)) / 25.4, 2)
    rain_before = rain_in(lambda t: end - dt.timedelta(hours=24) <= t < end)
    rain_day = rain_in(lambda t: t.date() == day)
    # the page decides per area from its own temperature, so give it the rain-type hours as such
    rain_hours = [1 if wx.get(h, set()) & RAINY else 0 for h in hours]
    by_hour = lambda series, fn: [fn(series[h][0]) if h in series else None for h in hours]
    return {
        "type": "Forecast", "T": round(max(temps)), "lo": round(min(all_day)),
        "C": round(sum(skies) / len(skies)) if skies else 40, "nsky": round(sum(dark) / len(dark)) if len(dark) >= 4 else None,
        "S": round(inches), "S24": round(on_day), "R": rain_before, "R24": rain_day, "rain": rain_hours, "W": round(wind[windiest][0] * 0.621371),
        "D": int(round(wdir[windiest][0] / 45) * 45) % 360,
        "wind": [[round(wind[h][0] * 0.621371), round(wdir[h][0])] if h in wind and h in wdir else None for h in hours],
        "temp": by_hour(temp, lambda c: round(f(c), 1)), "sky": by_hour(sky, round),
        "gust": by_hour(gust, lambda k: round(k * 0.621371)), "pop": by_hour(pop, round),
        "vis": by_hour(vis, lambda m: round(m / 1000 * 0.621371, 2)),  # miles
        "sl": by_hour(level, lambda m: round(m * 3.28084)),  # snow level in feet; not every office gives one
        "dawn": round(dawn, 1), "sn": [round(snow[h][0] / snow[h][1] / 25.4, 2) if h in snow else None for h in hours],
    }


class NotReady(Exception):
    """A station hasn't reported yesterday yet."""


def ratio(mean_f):
    """Inches of snow per inch of water. Cold snow is fluffier: about 8 near freezing, up to 18 when very cold."""
    return min(18.0, max(8.0, 10 + (28 - mean_f) * 0.5))


def station(text, today):
    """SNOTEL CSV -> [date, high, low, new snow, rain] for each finished day.

    New snow: the water gained that day times a ratio set by temperature, but never less than the rise in
    snow depth (depth alone undercounts, because the pack settles). Water gained on a day that went above
    freezing with no depth rise is counted as rain instead. Gains under 0.1" of water are sensor noise."""
    rows = list(csv.reader(io.StringIO("\n".join(l for l in text.splitlines() if not l.startswith("#")))))[1:]
    out = []
    for i, r in enumerate(rows[:-1]):
        day, depth, water, hi, lo = r[:5]
        nxt = rows[i + 1]
        if day >= today.isoformat() or not (hi and lo and water and nxt[2]):
            continue
        hi, lo = float(hi), float(lo)
        gain = max(0.0, float(nxt[2]) - float(water))
        rise = float(nxt[1]) - float(depth) if depth and nxt[1] else 0.0
        rain = 0.0
        if gain < 0.1:
            snow = rise if rise >= 1 else 0
        elif hi >= 34 and rise < 1:
            snow, rain = 0, gain
        else:
            snow = max(gain * ratio((hi + lo) / 2), rise)
        out.append([day, hi, lo, round(snow), round(rain, 2)])
    return out


def readings(ids, today, get):
    """{station: {day: {"hi", "lo", "t": {hour: temp}, "d": {hour: depth}, "p": {hour: water}}}} for the last 8 days."""
    out = {}
    for elements, duration in (("TMAX,TMIN", "DAILY"), ("TOBS,SNWD,PRCP", "HOURLY")):
        url = ("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=" + ",".join(ids) +
               f"&elements={elements}&duration={duration}&beginDate={today - dt.timedelta(days=8)}"
               f"&endDate={today - dt.timedelta(days=1)}" + ("%2023:00" if duration == "HOURLY" else ""))
        for st in json.loads(get(url)):
            for e in st["data"]:
                code = e["stationElement"]["elementCode"]
                for v in e["values"]:
                    if v.get("value") is None:
                        continue
                    day = out.setdefault(st["stationTriplet"], {}).setdefault(v["date"][:10], {"t": {}, "d": {}, "p": {}})
                    if duration == "DAILY":
                        day[{"TMAX": "hi", "TMIN": "lo"}[code]] = v["value"]
                    else:
                        day[{"TOBS": "t", "SNWD": "d", "PRCP": "p"}[code]][int(v["date"][11:13])] = v["value"]
    return out


def heights(groups, got, day):
    """[[feet, high, low, [temp at 9 am .. 3 pm]], ...] for one day, lowest first."""
    out = []
    for ids in groups:
        have = [(FEET[i], got[i][day]) for i in ids if {"hi", "lo"} <= got.get(i, {}).get(day, {}).keys()]
        if not have:
            continue
        mid = lambda xs: round(statistics.median(xs), 1)
        by_hour = [[r["t"][h] for _, r in have if h in r["t"]] for h in range(9, 16)]
        out.append([round(sum(f for f, _ in have) / len(have)), mid([r["hi"] for _, r in have]),
                    mid([r["lo"] for _, r in have]), [mid(x) if x else None for x in by_hour],
                    mid(lows) if (lows := [v for _, r in have if (v := night_low(r["t"])) is not None]) else None])
    return out


def snow_last(r):
    """True when most of the day's new snow came after its last thawing hour, so it lies on top of the crust."""
    warm = [h for h, t in r["t"].items() if t >= 34]
    d = r["d"]
    if not warm or not d:
        return False
    after = [v for h, v in d.items() if h >= max(warm)]
    return bool(after) and after[-1] - after[0] >= max(1, (max(d.values()) - d[min(d)]) / 2)


def build(today, get=get, cache=None):
    cache = cache if cache is not None else {}
    dates = [today + dt.timedelta(days=d) for d in (-1, 0, 1)]
    keys = [d.isoformat() for d in dates]
    result = {"dates": keys, "mountains": {}}
    for mid, (lat, lon, summit, sid, selev, tzname) in MOUNTAINS.items():
        tz = ZoneInfo(tzname)
        point = json.loads(get(f"https://api.weather.gov/points/{lat},{lon}"))
        grid = json.loads(get(point["properties"]["forecastGridData"]))
        try:
            foot = json.loads(get(f"https://api.weather.gov/points/{FOOT[mid]}"))
            grids = [json.loads(get(foot["properties"]["forecastGridData"])), grid]
        except Exception as e:
            print(f"{mid}: no forecast for the bottom ({e})")
            grids = [grid]
        saved = cache.setdefault(mid, {})
        groups = HEIGHTS[mid]
        try:
            got = readings([i for g in groups for i in g], today, get)
        except Exception as e:  # these only sharpen the numbers: without them the page uses the standard 3.5 degrees
            print(f"{mid}: no readings by height ({e})")
            got = {}
        for d in dates[1:]:
            saved[d.isoformat()] = night({**forecast(grid, d, summit, tz), "hts": by_height(grids, d, tz)}, saved.get(d.isoformat(), {}))
        if sid:
            url = ("https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customSingleStationReport/daily/"
                   f"{sid}/-8,0/SNWD::value,PREC::value,TMAX::value,TMIN::value")
            past = station(get(url), today)
            history = [[d, hi, lo, selev, snow, saved.get(d, {}).get("C", 40) / 100, rain]
                       for d, hi, lo, snow, rain in past]
            history = [h + [heights(groups, got, h[0]), snow_last(got.get(sid, {}).get(h[0], {"t": {}, "d": {}}))]
                       for h in history]
            yday = next((h for h in history if h[0] == keys[0]), None)
            if yday is None:
                raise NotReady(f"{mid}: station has no reading yet for {keys[0]}")
            old = saved.get(keys[0], {"C": 40, "W": 10, "D": 270})
            near = yday[7][-1] if yday[7] else [selev, yday[1]]  # the station closest to the summit
            high = round(near[1] - (summit - near[0]) * LAPSE)
            # keep the shape of that morning's hourly forecast, moved to match the measured high
            if any(t is not None for t in old.get("temp", [])):
                old = {**old, "temp": [None if t is None else round(t + high - old["T"], 1) for t in old["temp"]]}
            days = {keys[0]: {**old, "type": "Measured", "T": high,
                              "S": sum(h[4] for h in history[-2:]), "R": yday[6], "rain": [0] * 7,
                              "note": "Yesterday · station readings"}}
        else:
            # no snow station on the mountain: past days are the summit forecast saved on that morning, replaced by
            # the nearest station's readings (snow from the rise in depth, rain from water that fell above 34)
            history = {d: [d, f["T"], f.get("lo", f["T"] - 10), summit, f.get("S24", 0), f["C"] / 100, f.get("R24", 0), f.get("hts", []), False]
                       for d, f in saved.items() if d < keys[1] and "S24" in f}
            sid = groups[0][0]
            for d, r in got.get(sid, {}).items():
                if not {"hi", "lo"} <= r.keys():
                    continue
                depth = [r["d"][h] for h in sorted(r["d"])]
                rise = round(max(0, depth[-1] - depth[0])) if depth else history.get(d, [0] * 5)[4]
                rain = round(sum(p for h, p in r["p"].items() if p > 0 and r["t"].get(h, 0) >= 34), 2)
                history[d] = [d, r["hi"], r["lo"], FEET[sid], rise, saved.get(d, {}).get("C", 40) / 100, rain,
                              heights(groups, got, d), snow_last(r)]
            history = [history[d] for d in sorted(history)][-8:]
            if keys[0] in saved:
                days = {keys[0]: {**saved[keys[0]], "type": "Past forecast",
                                  "note": "Yesterday · that morning's Weather Service forecast, not measured"}}
            else:
                days = {keys[0]: {**saved[keys[1]], "type": "Estimate", "S": 0,
                                  "note": "Yesterday · not measured. This copies today's forecast"}}
        for k, label in zip(keys[1:], ("Today", "Tomorrow")):
            days[k] = {**saved[k], "note": f"{label} · Weather Service forecast pulled {today:%b %d}"}
        result["mountains"][mid] = {"history": history, "days": days}
        for k in sorted(saved)[:-10]:
            del saved[k]
    return result, cache


if __name__ == "__main__":
    try:
        cache = json.load(open("history.json"))
    except FileNotFoundError:
        cache = {}
    now = dt.datetime.now(TZ)
    try:
        data, cache = build(now.date(), cache=cache)  # any failure keeps yesterday's files
    except NotReady as e:
        if now.hour >= 8:
            raise  # stations are normally in by now, so let the run fail and be noticed
        print("too early,", e, "- a later run will try again")
        sys.exit(0)
    open("data.js", "w").write("window.DATA=" + json.dumps(data) + ";\n")
    json.dump(cache, open("history.json", "w"))
    print("updated for", data["dates"][1])
