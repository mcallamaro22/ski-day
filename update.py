#!/usr/bin/env python3
"""Pull weather once a day and write data.js for the ski app. Standard library only, no AI."""
import csv, datetime as dt, io, json, re, sys, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo

# lat, lon, summit ft, SNOTEL station (None = forecast only), station ft, time zone
MOUNTAINS = {
    "jh": (43.5975, -110.8697, 10450, "689:WY:SNTL", 8170, "America/Denver"),
    "sb": (40.5810, -111.6560, 11000, "766:UT:SNTL", 9170, "America/Denver"),
    "al": (40.5884, -111.6380, 10550, "766:UT:SNTL", 9170, "America/Denver"),
    # Loon has no SNOTEL station. Its past days are the forecasts saved in history.json.
    "lo": (44.0360, -71.6210, 3050, None, None, "America/New_York"),
}
TZ = ZoneInfo("America/Denver")  # sets which date the run is "for"
LAPSE = 3.5 / 1000  # deg F per foot


def get(url, tries=4):
    """api.weather.gov often answers 500/503 for a moment, so retry before giving up."""
    req = urllib.request.Request(url, headers={"User-Agent": "ski-day-app (personal project)",
                                               "Accept": "application/geo+json, text/csv, */*"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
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


def forecast(grid, day, summit, tz):
    p = grid["properties"]
    elev_ft = p["elevation"]["value"] * 3.28084
    temp, sky, wind, wdir, snow = (hourly(p[k], tz) for k in
        ("temperature", "skyCover", "windSpeed", "windDirection", "snowfallAmount"))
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
    skies = [sky[h][0] for h in hours if h in sky]
    return {
        "type": "Forecast", "T": round(max(temps)), "lo": round(min(all_day)),
        "C": round(sum(skies) / len(skies)) if skies else 40,
        "S": round(inches), "S24": round(on_day), "W": round(wind[windiest][0] * 0.621371),
        "D": int(round(wdir[windiest][0] / 45) * 45) % 360,
        "wind": [[round(wind[h][0] * 0.621371), round(wdir[h][0])] if h in wind and h in wdir else None for h in hours],
    }


def station(text, today):
    """SNOTEL CSV -> [date, high, low, new snow estimate] for each finished day."""
    rows = list(csv.reader(io.StringIO("\n".join(l for l in text.splitlines() if not l.startswith("#")))))[1:]
    out = []
    for i, r in enumerate(rows[:-1]):
        day, _, water, hi, lo = r[:5]
        if day >= today.isoformat() or not (hi and lo and water and rows[i + 1][2]):
            continue
        gain = max(0.0, float(rows[i + 1][2]) - float(water))
        out.append([day, float(hi), float(lo), round(gain * 12)])  # about 12" snow per 1" water
    return out


def build(today, get=get, cache=None):
    cache = cache if cache is not None else {}
    dates = [today + dt.timedelta(days=d) for d in (-1, 0, 1)]
    keys = [d.isoformat() for d in dates]
    result = {"dates": keys, "mountains": {}}
    for mid, (lat, lon, summit, sid, selev, tzname) in MOUNTAINS.items():
        tz = ZoneInfo(tzname)
        point = json.loads(get(f"https://api.weather.gov/points/{lat},{lon}"))
        grid = json.loads(get(point["properties"]["forecastGridData"]))
        saved = cache.setdefault(mid, {})
        for d in dates[1:]:
            saved[d.isoformat()] = forecast(grid, d, summit, tz)
        if sid:
            url = ("https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customSingleStationReport/daily/"
                   f"{sid}/-8,0/SNWD::value,PREC::value,TMAX::value,TMIN::value")
            past = station(get(url), today)
            history = [[d, hi, lo, selev, snow, saved.get(d, {}).get("C", 40) / 100] for d, hi, lo, snow in past]
            yday = next((h for h in history if h[0] == keys[0]), None)
            if yday is None:
                raise ValueError(f"{mid}: station has no reading yet for {keys[0]}")
            old = saved.get(keys[0], {"C": 40, "W": 10, "D": 270})
            days = {keys[0]: {**old, "type": "Measured", "T": round(yday[1] - (summit - selev) * LAPSE),
                              "S": sum(h[4] for h in history[-2:]), "note": "Yesterday · station readings"}}
        else:
            # no station: past days are the summit forecast saved on that morning (not measured)
            history = [[d, f["T"], f.get("lo", f["T"] - 10), summit, f.get("S24", 0), f["C"] / 100]
                       for d, f in sorted(saved.items()) if d < keys[1] and "S24" in f][-8:]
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
    data, cache = build(dt.datetime.now(TZ).date(), cache=cache)  # any failure keeps yesterday's files
    open("data.js", "w").write("window.DATA=" + json.dumps(data) + ";\n")
    json.dump(cache, open("history.json", "w"))
    print("updated for", data["dates"][1])
