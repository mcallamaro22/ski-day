#!/usr/bin/env python3
"""Pull weather once a day and write data.js for the ski app. Standard library only, no AI."""
import csv, datetime as dt, functools, io, json, math, re, statistics, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent import futures
from zoneinfo import ZoneInfo

# lat, lon, summit ft, SNOTEL station (None = forecast only), station ft, time zone
MOUNTAINS = {
    "jh": (43.5975, -110.8697, 10450, "689:WY:SNTL", 8170, "America/Denver"),
    "sb": (40.5810, -111.6560, 11000, "766:UT:SNTL", 9170, "America/Denver"),
    "al": (40.5884, -111.6380, 10550, "766:UT:SNTL", 9170, "America/Denver"),
    "pc": (40.6010, -111.5560, 10026, "814:UT:SNTL", 9260, "America/Denver"),
    # Loon has no SNOTEL station. Its past days are the forecasts saved in history.json.
    "lo": (44.0360, -71.6210, 3050, None, None, "America/New_York"),
    "ki": (43.6047, -72.8187, 4241, None, None, "America/New_York"),
    "sr": (44.4604, -70.9055, 3140, None, None, "America/New_York"),
    "jp": (44.9244, -72.5259, 3968, None, None, "America/New_York"),
    "mm": (37.6306, -119.0332, 11053, "846:CA:SNTL", 9400, "America/Los_Angeles"),
    "pt": (39.1924, -120.2761, 9050, "784:CA:SNTL", 8010, "America/Los_Angeles"),
    "bs": (45.2783, -111.4506, 11166, "590:MT:SNTL", 8820, "America/Denver"),
    "va": (39.6046, -106.3566, 11570, "842:CO:SNTL", 10290, "America/Denver"),
    "br": (39.4727, -106.1013, 12998, "415:CO:SNTL", 10500, "America/Denver"),
    "ab": (39.6245, -105.8744, 12450, "505:CO:SNTL", 11110, "America/Denver"),
    "cm": (39.4718, -106.1569, 12313, "415:CO:SNTL", 10500, "America/Denver"),
    "wp": (39.8443, -105.7819, 11980, "335:CO:SNTL", 11300, "America/Denver"),
    # Niseko, Japan: no Weather Service there, so its forecast and past days come from Open-Meteo's weather models
    "ni": (42.8708, 140.6624, 3937, None, None, "Asia/Tokyo"),
}
OPEN_METEO = {"ni"}
# a second forecast point, near the bottom of each mountain
FOOT = {"jh": "43.5875,-110.8279", "sb": "40.573,-111.7", "al": "40.573,-111.7", "lo": "44.0563,-71.633", "pc": "40.6513,-111.508",
        "ki": "43.6146,-72.7568", "sr": "44.4692,-70.8469", "jp": "44.9360,-72.5008", "mm": "37.6500,-118.9853", "pt": "39.1965,-120.2290",
        "bs": "45.2798,-111.3675", "va": "39.6381,-106.4017", "br": "39.4854,-106.0476",
        "ab": "39.6300,-105.9200", "cm": "39.4996,-106.1558", "wp": "39.8880,-105.7650", "ni": "42.8583,140.7020"}
# Stations at different heights, so each area's past temperature comes from readings near its own height.
# Stations at about the same height are grouped and the middle reading is used, since any one sensor can run warm.
HEIGHTS = {
    "jh": [["695:ID:SNTL"], ["689:WY:SNTL"], ["1082:WY:SNTL"]],
    "sb": [["1321:UT:SNTL"], ["766:UT:SNTL", "1308:UT:SNTL", "366:UT:SNTL", "814:UT:SNTL", "628:UT:SNTL"]],
    "lo": [["2069:NH:SCAN"]],
    "pc": [["684:UT:SNTL"], ["856:UT:SNTL"], ["814:UT:SNTL", "366:UT:SNTL", "628:UT:SNTL"]],
    # the East has no SNOTEL: the nearest soil-climate station, as for Loon
    "ki": [["2042:VT:SCAN"]],
    "sr": [["2069:NH:SCAN"]],
    "jp": [["2041:VT:SCAN"]],
    "mm": [["2191:CA:SCAN"], ["846:CA:SNTL"]],
    "pt": [["848:CA:SNTL", "809:CA:SNTL"], ["784:CA:SNTL"]],
    "bs": [["590:MT:SNTL"]],
    "va": [["1041:CO:SNTL"], ["842:CO:SNTL"]],
    "br": [["415:CO:SNTL", "937:CO:SNTL"], ["531:CO:SNTL", "485:CO:SNTL", "938:CO:SNTL"]],
    "ab": [["505:CO:SNTL", "602:CO:SNTL", "935:CO:SNTL"]],
    "cm": [["415:CO:SNTL"], ["485:CO:SNTL", "531:CO:SNTL"]],
    "wp": [["970:CO:SNTL", "1187:CO:SNTL"], ["335:CO:SNTL", "1186:CO:SNTL"]],
    "ni": [],
}
HEIGHTS["al"] = HEIGHTS["sb"]
FEET = {"695:ID:SNTL": 6710, "689:WY:SNTL": 8170, "1082:WY:SNTL": 9260, "1321:UT:SNTL": 6960, "766:UT:SNTL": 9170,
        "1308:UT:SNTL": 8750, "366:UT:SNTL": 8790, "814:UT:SNTL": 9260, "628:UT:SNTL": 8940, "2069:NH:SCAN": 1480,
        "684:UT:SNTL": 7590, "856:UT:SNTL": 8330, "2042:VT:SCAN": 2440, "2041:VT:SCAN": 2310, "2191:CA:SCAN": 7340,
        "846:CA:SNTL": 9400, "848:CA:SNTL": 6750, "809:CA:SNTL": 6760, "784:CA:SNTL": 8010, "590:MT:SNTL": 8820,
        "1041:CO:SNTL": 8530, "842:CO:SNTL": 10290, "415:CO:SNTL": 10500, "937:CO:SNTL": 10700, "531:CO:SNTL": 11600,
        "485:CO:SNTL": 11310, "938:CO:SNTL": 11160, "505:CO:SNTL": 11110, "602:CO:SNTL": 11410, "935:CO:SNTL": 11030,
        "970:CO:SNTL": 10430, "1187:CO:SNTL": 10630, "335:CO:SNTL": 11300, "1186:CO:SNTL": 11130}
# stations on the mountain itself, from the Weather Service's public feed: finished days' temperatures use these instead of HEIGHTS when enough
# of them report. [feet, stations at about that height], lowest first. They don't give snow. The other mountains have none that work
OWN = {
    "jh": [[6490, "JHTWT JHB"], [7300, "JHDFL"], [8070, "JHTDR JHMWY"], [8425, "JHA"], [8990, "JHTTP JHBRG"], [9650, "JHRV JHR"], [10330, "JHS"]],
    # Snowbird and Alta share a canyon and lifts, and Alta's stations often miss hours, so both use all of them
    "sb": [[7640, "ELBUT UTWLC"], [8700, "AGD ATB ATH20"], [9660, "CLN"], [10060, "IFF"], [10440, "ALT"], [11030, "HDP AMB"]],
    "pc": [[6780, "UT224 PACU1"], [8230, "PC018 PCM03"], [8990, "PCM05 PCM02 PCLML"], [9290, "PCM06 PCT PCM01"], [10000, "PCM04 PKC"]],
    "mm": [[8220, "MTH17 MTH19"], [8950, "MTH18 MTH05 MTH22"], [9630, "MTH20"], [10100, "MTH02"], [10450, "MTH23"], [11030, "MTH03"]],
    "pt": [[6240, "OVBOW"], [7010, "RHBAM SCBAM"], [8000, "RHTAM BMTSV SCTAM"], [8700, "SIBSV"]],
}
OWN["al"] = OWN["sb"]
# yesterday's wind: the first of these with three ski hours or more, or else that morning's forecast. Only stations high up whose direction
# agreed with the forecast's: lower ones sit in swirling air (Raymer at Jackson Hole says southeast every day)
WIND = {"jh": "JHS", "sb": "IFF HDP", "al": "ALT IFF", "pc": "PCM04 PKC", "mm": "MTH03", "pt": "SIBSV"}
TZ = ZoneInfo("America/Denver")  # sets which date the run is "for"
# where one station often misses what the mountain gets, each day's new snow is the middle of these stations' totals
# In Colorado it beat the one station against nearly every hand-measured station around, over seven winters
SNOW = {"pc": ["814:UT:SNTL", "366:UT:SNTL", "628:UT:SNTL", "856:UT:SNTL", "684:UT:SNTL"],
        "br": ["415:CO:SNTL", "937:CO:SNTL", "531:CO:SNTL", "485:CO:SNTL", "938:CO:SNTL"],
        "cm": ["415:CO:SNTL", "485:CO:SNTL", "531:CO:SNTL"],
        "ab": ["505:CO:SNTL", "602:CO:SNTL", "935:CO:SNTL"],
        "wp": ["335:CO:SNTL", "970:CO:SNTL", "1187:CO:SNTL", "1186:CO:SNTL"]}
# the East has no SNOTEL, but many people there measure new snow by hand each morning: the middle of theirs (within MILES, between these feet),
# times LIFT. Against two huts at 2,700 ft near Loon and Mount Mansfield's top, the usual miss was 25 to 40% smaller than with the soil station
HILLS = {"lo", "ki", "sr", "jp"}
MILES, HILL_FEET, LIFT, STANDS_FOR = {"lo": 23, "ki": 23, "sr": 30, "jp": 23}, (1000, 2800), 1.3, 2700  # too few people measure near Sunday River
# new snow measured by hand at the resort, from the Bridger-Teton Avalanche Center's public tables (credited in index.html). [feet] in the
# table's order, and which one is the day's headline number. Take a mountain out of here to stop asking them
BOARD = {"jh": ([9580, 9360, 8180, 6510], 8180)}
SHEET = {"jh": ["RBowl 9,580", "Raymer 9,360", "Mid Mtn 8,180", "Base 6,510"]}  # the same places in their 24-hour summary
# new snow measured by hand at an official Weather Service station, 6 pm to 6 pm, from the public climate database (ACIS): [its id there, feet]
HAND = {"al": ("420072 2", 8710), "sb": ("420072 2", 8710)}  # Alta's, about a mile from Snowbird
LAPSE = 3.5 / 1000  # deg F per foot
RIDGE = 4.5 / 1000  # from a western station up to the summit in ski hours, measured at ridge-top stations beside SNOTEL ones


# GitHub stops the job at 15 minutes and would save nothing. Past this many seconds the mountains still to do keep their last data
LIMIT, STARTED = 600, time.monotonic()
REFUSED = set()  # sites that kept refusing through every try: ask them once from then on, without the waits


def get(url, tries=4):
    """api.weather.gov often answers 500/503 for a moment, so retry before giving up. 403 and 429 are how the snow stations' site and
    Open-Meteo say too many requests at once: wait and try again too."""
    if time.monotonic() - STARTED > LIMIT:
        raise TimeoutError("out of time for this run")
    req = urllib.request.Request(url, headers={"User-Agent": "ski-day-app (personal project)",
                                               "Accept": "application/geo+json, text/csv, */*"})
    site = urllib.parse.urlsplit(url).netloc
    if site in REFUSED:
        tries = 1
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode()
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1 or (isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code not in (403, 429)):
                if isinstance(e, urllib.error.HTTPError) and e.code in (403, 429):
                    REFUSED.add(site)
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


HOURLY = ("temperature", "skyCover", "windSpeed", "windDirection", "windGust", "snowfallAmount", "quantitativePrecipitation",
          "probabilityOfPrecipitation", "visibility", "snowLevel")


def remember(grids, kept, today, tz):
    """The Weather Service drops hours soon after they pass, so a later run would lose the morning's snow. Puts today's lost hours back into
    the grids from what an earlier run saved. Returns today's and tomorrow's hours to save: {feet: {"from": first hour, series: [by hour]}}."""
    utc = dt.timezone.utc
    start = dt.datetime.combine(today, dt.time(), tz).astimezone(utc)
    hours = [start + dt.timedelta(hours=i) for i in range(48)]
    local = [h.astimezone(tz).replace(tzinfo=None) for h in hours]
    out = {}
    for g in grids:
        p = g["properties"]
        feet = str(round(p["elevation"]["value"] * 3.28084))
        old = kept.get(feet) or {}
        began = dt.datetime.fromisoformat(old["from"]) if old else start
        had = lambda k, h: next(iter(old.get(k, [])[i:i + 1]), None) if (i := round((h - began).total_seconds() / 3600)) >= 0 else None
        new = {"from": start.isoformat()}
        for k in HOURLY:
            now = hourly(p.get(k, {"values": []}), tz)
            if now:
                lost = [(h, v) for h, l in zip(hours, local) if l < min(now) and (v := had(k, h)) is not None]
                p[k] = {**p[k], "values": [{"validTime": f"{h.isoformat()}/PT1H", "value": v} for h, v in lost] + p[k]["values"]}
                now = hourly(p[k], tz)
            amount = k in ("snowfallAmount", "quantitativePrecipitation")  # these cover a whole block, the others hold all through it
            new[k] = [round(now[l][0] / (now[l][1] if amount else 1), 2) if l in now else None for l in local]
        wx = kinds(p.get("weather", {"values": []}), tz)
        if wx:
            lost = [(h, v) for h, l in zip(hours, local) if l < min(wx) and (v := had("weather", h))]
            p["weather"] = {**p["weather"], "values": [{"validTime": f"{h.isoformat()}/PT1H", "value": [{"weather": w, "coverage": "likely"} for w in v]}
                                                       for h, v in lost] + p["weather"]["values"]}
            wx = kinds(p["weather"], tz)
        new["weather"] = [sorted(wx.get(l, ())) for l in local]
        out[feet] = new
    return out


def night(new, old):
    """A run in the early morning has lost the first hours of the night, so keep what the day before's run said."""
    if new["nsky"] is None:
        new["nsky"] = old.get("nsky")
    for n in new["hts"]:
        if n[4] is None:
            n[4] = next((o[4] for o in old.get("hts", []) if abs(o[0] - n[0]) < 50 and len(o) > 4), None)
    return new


def further(grid, grids, today, summit, tz, source):
    """The days after tomorrow, so the page has all its day buttons before the live forecast loads. Stops at the first day without a full
    snow forecast, like the page does. One more than it shows, for the hours between midnight and the first run."""
    out = {}
    for k in range(2, 6):
        day = today + dt.timedelta(days=k)
        if sum(h.date() == day for h in hourly(grid["properties"]["snowfallAmount"], tz)) < 23:
            break
        try:
            out[day.isoformat()] = {**forecast(grid, day, summit, tz), "hts": by_height(grids, day, tz), "note": f"{day:%a} · {source} pulled {today:%b %d}"}
        except (ValueError, KeyError):  # no temperature or wind that far out
            break
    return out


def snow_at(p, day, tz, since=0):
    """One forecast point's own snow and rain that day, in inches: [snow, rain, snow by 9 am, [snow by hour 9 am .. 3 pm]].
    Rain counts in rain-type hours above 32 there; freezing rain always counts. since: leave earlier hours out of the snow by 9 am."""
    empty = {"values": []}
    each = lambda k: {t: v / n / 25.4 for t, (v, n) in hourly(p.get(k, empty), tz).items() if t.date() == day}
    snow, water = each("snowfallAmount"), each("quantitativePrecipitation")
    if not snow:
        return None
    temp, wx = hourly(p["temperature"], tz), kinds(p.get("weather", empty), tz)
    def rainy(t):
        w = wx.get(t, set())
        return bool(w & {"freezing_rain", "freezing_drizzle"}) or (bool(w & RAINY) and t in temp and temp[t][0] > 0)
    at = {t.hour: v for t, v in snow.items()}
    return [round(sum(snow.values()), 1), round(sum(v for t, v in water.items() if rainy(t)), 2),
            round(sum(v for t, v in snow.items() if since <= t.hour < 9), 1), [round(at[h], 2) if h in at else None for h in range(9, 16)]]


def by_height(grids, day, tz, since=0):
    """The forecast at each height: [[feet, high, low, [9 am .. 3 pm], night low, [[wind, gust] 9 am .. 3 pm],
    [snow, rain, snow by 9 am, [snow by hour 9 am .. 3 pm]]], ...], lowest first."""
    out = []
    for g in grids:
        p = g["properties"]
        t = {h: round(c * 9 / 5 + 32, 1) for h, (c, _) in hourly(p["temperature"], tz).items() if h.date() == day}
        blow = [{h.hour: round(v * 0.621371) for h, (v, _) in hourly(p.get(k, {"values": []}), tz).items() if h.date() == day}
                for k in ("windSpeed", "windGust")]
        if t:
            at = {h.hour: v for h, v in t.items()}
            out.append([round(p["elevation"]["value"] * 3.28084), max(t.values()), min(t.values()),
                        [at.get(h) for h in range(9, 16)], night_low(at), [[b.get(h) for b in blow] for h in range(9, 16)],
                        snow_at(p, day, tz, since)])
    return sorted(out, key=lambda n: n[0])


def forecast(grid, day, summit, tz, since=0):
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
    dawn = sum(v / n for t, (v, n) in snow.items() if t.date() == day and since <= t.hour < 9) / 25.4  # midnight to 9 am, or from the hour a report already covers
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


# Open-Meteo weather codes that mean rain, in the Weather Service's words
WMO = {51: "drizzle", 53: "drizzle", 55: "drizzle", 56: "freezing_drizzle", 57: "freezing_drizzle", 61: "rain", 63: "rain",
       65: "rain", 66: "freezing_rain", 67: "freezing_rain", 80: "rain_showers", 81: "rain_showers", 82: "rain_showers",
       95: "thunderstorms", 96: "thunderstorms", 99: "thunderstorms"}


def om_grid(lat, lon, feet, get=None):
    """Open-Meteo's hourly forecast (and the last 8 days) at one point, reshaped like a Weather Service grid so
    forecast() and by_height() read it the same way. feet=None uses the model's own ground height there."""
    q = {"latitude": lat, "longitude": lon, "timezone": "GMT", "past_days": 10, "forecast_days": 7,
         "hourly": "temperature_2m,cloud_cover,wind_speed_10m,wind_direction_10m,wind_gusts_10m,snowfall,precipitation,"
                   "precipitation_probability,visibility,freezing_level_height,weather_code"}
    if feet is not None:
        q["elevation"] = round(feet / 3.28084)
    d = json.loads((get or globals()["get"])("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q)))
    h = d["hourly"]
    times = [t + "+00:00" for t in h["time"]]
    series = lambda k, f=lambda v: v: {"values": [{"validTime": f"{t}/PT1H", "value": None if v is None else f(v)}
                                                  for t, v in zip(times, h[k])]}
    return {"properties": {
        "elevation": {"value": d["elevation"]}, "temperature": series("temperature_2m"), "skyCover": series("cloud_cover"),
        "windSpeed": series("wind_speed_10m"), "windDirection": series("wind_direction_10m"), "windGust": series("wind_gusts_10m"),
        "snowfallAmount": series("snowfall", lambda cm: cm * 10), "quantitativePrecipitation": series("precipitation"),
        "probabilityOfPrecipitation": series("precipitation_probability"), "visibility": series("visibility"),
        # snow falls about 300 m below the freezing level
        "snowLevel": series("freezing_level_height", lambda m: max(0, m - 300)),
        "weather": {"values": [{"validTime": f"{t}/PT1H", "value": [{"weather": WMO[c], "coverage": "likely"}] if c in WMO else []}
                               for t, c in zip(times, h["weather_code"])]}}}


def open_meteo(mid, today, get):
    """A mountain outside the US: past days and forecast both from the weather model, at the summit and the base."""
    lat, lon, summit, _, _, tzname = MOUNTAINS[mid]
    tz = ZoneInfo(tzname)
    grid = om_grid(lat, lon, summit, get)
    grids = [om_grid(*FOOT[mid].split(","), None, get), grid]
    past = []
    for k in range(8, 0, -1):
        d = today - dt.timedelta(days=k)
        f = forecast(grid, d, summit, tz)
        past.append([d.isoformat(), f["T"], f["lo"], summit, f["S24"], f["C"] / 100, f["R24"], by_height(grids, d, tz), False])
    days = {}
    for k in range(-1, 3):  # its own date can be a day ahead of the US
        d = today + dt.timedelta(days=k)
        days[d.isoformat()] = {**forecast(grid, d, summit, tz), "hts": by_height(grids, d, tz),
                               "type": "Model" if k < 0 else "Forecast",
                               "note": f"{d:%a %b %d} · Open-Meteo weather model, pulled {today:%b %d}"}
    return {"history": past, "days": days, "ahead": further(grid, grids, today, summit, tz, "Open-Meteo weather model,")}


def summit_hours(near, planned, summit):
    """Yesterday's summit temperature at 9 am .. 3 pm, from the highest station's own readings: near = [feet, high, low, [by hour], ...].
    An hour it missed takes that morning's forecast, moved by how far off the forecast was in the other hours. [] without readings."""
    read = near[3] if len(near) > 3 else []
    real = [None if v is None else v - (summit - near[0]) * RIDGE for v in read]
    planned = planned if len(planned) == len(real) else [None] * len(real)
    off = [r - p for r, p in zip(real, planned) if r is not None and p is not None]
    if all(r is None for r in real):
        return []
    return [round(r, 1) if r is not None else round(p + statistics.median(off), 1) if p is not None and off else None
            for r, p in zip(real, planned)]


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


@functools.lru_cache(None)  # neighbouring mountains share stations: ask once a run
def daily(sid, today, get):
    return station(get("https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customSingleStationReport/daily/"
                       f"{sid}/-8,0/SNWD::value,PREC::value,TMAX::value,TMIN::value"), today)


def middle_snow(mid, past, today, get):
    """One station's days, with each day's new snow replaced by the middle of all the mountain's snow stations, and the days too few reported."""
    by_day = {}
    for sid in SNOW.get(mid, []):
        try:
            for row in daily(sid, today, get):
                by_day.setdefault(row[0], []).append(row[3])
        except Exception as e:
            print(f"{mid}: no snow from {sid} ({e})")
    few = {p[0] for p in past if mid in SNOW and len(by_day.get(p[0], [])) < 3}
    return [[d, hi, lo, snow if d in few or mid not in SNOW else round(statistics.median(by_day[d])), rain] for d, hi, lo, snow, rain in past], few


def board_day(mid, day):
    """The new snow reported on one morning, in inches at each of BOARD's heights (None where there's no reading), or None if that morning is missing."""
    ask = urllib.parse.urlencode({"format": "detail", "dataname": "New Snow", "month": f"{day:%m}", "day": f"{day:%d}",
                                  "endmonth": f"{day:%m}", "endday": f"{day:%d}"}).encode()
    req = urllib.request.Request("https://archive.bridgertetonavalanchecenter.org/php/getHistoricalBig.php", ask,
                                 {"User-Agent": "ski-day-app (personal project)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        page = r.read().decode("utf-8", "replace")
    # one table per area, the Tetons first; a row per year
    table = page.split("<table", 2)[1]
    feet = [int(f.replace(",", "")) for f in re.findall(r"(\d{1,2},\d{3})\s*(?:'|&#0?39;|&rsquo;)", table)]
    if feet != BOARD[mid][0]:
        raise ValueError(f"the snow table's heights changed: {feet}")
    for row in re.findall(r"<tr.*?</tr>", table, re.S):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td.*?</td>", row, re.S)]
        if cells and cells[0] == str(day.year):
            inches = [float(c) if re.fullmatch(r"\d+(\.\d+)?", c) else None for c in cells[1:]]
            if len(inches) != len(feet) or any(v is not None and v > 80 for v in inches):
                raise ValueError(f"odd snow row {cells}")
            return inches
    return None


def sheet_day(mid, day):
    """The same for this morning, from the avalanche center's 24-hour summary (5 am to 5 am, usually posted by 5:30). Preliminary: they check it later."""
    req = urllib.request.Request(f"https://view.btjhwxavyproject.com/php-api/am_wx.php?action=getday&day={day}",
                                 headers={"User-Agent": "ski-day-app (personal project)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.loads(r.read().decode("utf-8", "replace"))["data"]
    out = []
    for name in SHEET[mid]:
        row = next((x for x in rows if x["display_name"].strip() == name and x["created_at"][:10] == day.isoformat()), None)
        v = float(row["newsnow"]) if row and row["newsnow"] not in (None, "") else None
        if v is not None and not 0 <= v <= 80:
            raise ValueError(f"odd snow at {name}: {v}")
        out.append(v)
    return out if any(v is not None for v in out) else None


def board_snow(mid, days, today, cache, ask=None, ask_sheet=None):
    """{day: [[feet, inches], ...]} for the finished days the resort's own snow is known for, lowest first.

    A morning's report is the 24 hours before it, so it belongs to the day before: over 14 winters that lined up best with the snow
    station. The checked table runs a day behind and skips some mornings. This morning and those come from the 24-hour summary instead.
    Everything fetched is kept in history.json, and a morning missing from the table is asked for again until it's four days old."""
    if mid not in BOARD:
        return {}
    checked, early = (cache.setdefault(k, {}).setdefault(mid, {}) for k in ("board", "sheet"))
    feet, main = BOARD[mid]
    good = lambda inches: bool(inches) and inches[feet.index(main)] is not None
    down = set()

    def fetch(ask, kept, morning):
        if ask in down:  # don't keep knocking: the snow station still works, and the next run asks again
            return
        try:
            kept[morning.isoformat()] = ask(mid, morning)
        except Exception as e:
            print(f"{mid}: no resort snow for {morning} from {ask.__name__} ({e!r})")
            down.add(ask)

    ask, ask_sheet, out = ask or board_day, ask_sheet or sheet_day, {}
    for d in days:
        morning = dt.date.fromisoformat(d) + dt.timedelta(days=1)
        key, recent = morning.isoformat(), (today - morning).days <= 4
        if morning < today and (key not in checked or (checked[key] is None and recent)):
            fetch(ask, checked, morning)
        if not good(checked.get(key)) and recent and (morning == today or not good(early.get(key))):
            fetch(ask_sheet, early, morning)
        inches = next((x for x in (checked.get(key), early.get(key)) if good(x)), None)
        if inches:
            out[d] = sorted([f, v] for f, v in zip(feet, inches) if v is not None)
    for kept in (checked, early):
        for k in sorted(kept)[:-10]:
            del kept[k]
    return out


def hand_table(sid, days):
    """{day: inches} from the climate database, without days it has no plain evening reading for. A trace counts as 0.05."""
    req = urllib.request.Request("https://data.rcc-acis.org/StnData", json.dumps(
        {"sid": sid, "sdate": days[0], "edate": days[-1], "elems": [{"name": "snow", "add": "t"}]}).encode(),
        headers={"User-Agent": "ski-day-app (personal project)", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.loads(r.read())["data"]
    out = {}
    for day, (v, hour) in rows:
        v = "0.05" if v == "T" else v
        # letters mark missing days and totals over several days. A reading at another hour would cover another day
        if re.fullmatch(r"\d+(\.\d+)?", v) and 16 <= int(hour) <= 20:
            out[day] = float(v)
    return out


def hand_snow(mid, days, cache, ask=None):
    """{day: inches} measured by hand on these finished days. Kept in history.json for when the database can't be reached."""
    if mid not in HAND or not days:
        return {}
    sid = HAND[mid][0]
    kept = cache.setdefault("hand", {}).setdefault(sid, {})
    try:
        kept.update((ask or hand_table)(sid, days))
    except Exception as e:
        print(f"{mid}: no hand-measured snow ({e!r})")
    for d in sorted(kept)[:-10]:
        del kept[d]
    return {d: kept[d] for d in days if d in kept}


def evening(r):
    """A day's snow after 6 pm at a SNOTEL, in inches, from the water its pack gained. Of 124 evenings with an inch or more over seven winters,
    Alta's next hand reading backed up 95%. Its hourly depth has false spikes, so that isn't used."""
    hours = [h for h in range(17, 24) if h in r.get("w", {})]
    if len(hours) < 4:
        return 0
    gain = r["w"][hours[-1]] - r["w"][hours[0]]
    temps = [r["t"][h] for h in range(17, 24) if h in r["t"]]
    mean = statistics.mean(temps) if temps else 28
    return gain * ratio(mean) if gain >= 0.1 and mean < 34 else 0


def by_hand(past, hand, got):
    """The station's days with the hand readings put in. A reading ends at 6 pm, so that evening's snow is in the next day's. When the next
    day has no reading yet, the station's evening is added instead, and a station day before a reading leaves its evening to it."""
    out = []
    for d, hi, lo, snow, rain in past:
        after = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat() in hand
        late = evening(got.get(d, {}))
        if d in hand:
            snow = int(hand[d] + (0 if after else late) + 0.5)
            rain = 0 if hand[d] >= 1 else rain  # what the station took for rain is in the measured snow
        elif after:
            snow = max(0, int(snow - late + 0.5))
        out.append([d, hi, lo, snow, rain])
    return out


def hill_table(mid, days):
    """{day: middle inches} from the hand readings around a mountain. A reading at about 7 am is the 24 hours before it, so it belongs to the day before."""
    (lat, lon), miles = MOUNTAINS[mid][:2], MILES[mid]
    up, over = miles / 69, miles / (69 * math.cos(math.radians(lat)))
    first, last = (dt.date.fromisoformat(d) + dt.timedelta(days=1) for d in (days[0], days[-1]))
    req = urllib.request.Request("https://data.rcc-acis.org/MultiStnData", json.dumps(
        {"bbox": [round(v, 3) for v in (lon - over, lat - up, lon + over, lat + up)], "sdate": str(first), "edate": str(last),
         "elems": [{"name": "snow", "add": "t"}], "meta": ["ll", "elev"]}).encode(),
        headers={"User-Agent": "ski-day-app (personal project)", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        rows = json.loads(r.read())["data"]
    seen = {}
    for st in rows:
        (x, y), feet = st["meta"]["ll"], st["meta"].get("elev") or 0
        if not HILL_FEET[0] <= feet <= HILL_FEET[1] or math.hypot((y - lat) * 69, (x - lon) * 69 * math.cos(math.radians(lat))) > miles:
            continue
        for d, cell in zip(days, st["data"]):
            v, hour = cell[0] if isinstance(cell[0], list) else cell
            v = "0.05" if v == "T" else v
            if re.fullmatch(r"\d+(\.\d+)?", v) and (int(hour) in (-1, 0) or 4 <= int(hour) <= 10):
                seen.setdefault(d, []).append(float(v))  # -1 and 0: hour not given. After a few days the database drops it
    return {d: round(statistics.median(v), 2) for d, v in seen.items() if len(v) >= 3}


def hill_snow(mid, days, cache, ask=None):
    """{day: inches on the mountain} for finished days with three hand readings or more. Kept in history.json like hand_snow()."""
    if mid not in HILLS or not days:
        return {}
    kept = cache.setdefault("hills", {}).setdefault(mid, {})
    try:
        kept.update((ask or hill_table)(mid, days))
    except Exception as e:
        print(f"{mid}: no hand readings around it ({e!r})")
    for d in sorted(kept)[:-10]:
        del kept[d]
    return {d: kept[d] * LIFT for d in days if d in kept}


def with_board(row, snow):
    """A finished day with the resort's snow by height added to its readings, in the same place forecast days have theirs."""
    _, hi, lo, feet, _, _, rain = row[:7]
    # the station's rain fell as snow where it was colder, and that's in the resort's snow already: 31 for the day, or 35 where an inch was measured
    wet = lambda f, v: (hi + lo) / 2 + (feet - f) * LAPSE > (35 if v >= 1 else 31)
    spots = [[f, None, None, [None] * 7, None, None, [v, rain if wet(f, v) else 0]] for f, v in snow]
    return row[:7] + [sorted(row[7] + spots, key=lambda n: n[0])] + row[8:]


def readings(ids, today, get):
    """{station: {day: {"hi", "lo", "t": {hour: temp}, "d": {hour: depth}, "p": {hour: water}, "w": {hour: water in the pack}}}} for the last 8 days."""
    out = {}
    for elements, duration in (("TMAX,TMIN", "DAILY"), ("TOBS,SNWD,PRCP,WTEQ", "HOURLY")):
        url = ("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=" + ",".join(ids) +
               f"&elements={elements}&duration={duration}&beginDate={today - dt.timedelta(days=8)}"
               f"&endDate={today - dt.timedelta(days=1)}" + ("%2023:00" if duration == "HOURLY" else ""))
        for st in json.loads(get(url)):
            for e in st["data"]:
                code = e["stationElement"]["elementCode"]
                for v in e["values"]:
                    if v.get("value") is None:
                        continue
                    day = out.setdefault(st["stationTriplet"], {}).setdefault(v["date"][:10], {"t": {}, "d": {}, "p": {}, "w": {}})
                    if duration == "DAILY":
                        day[{"TMAX": "hi", "TMIN": "lo"}[code]] = v["value"]
                    else:
                        day[{"TOBS": "t", "SNWD": "d", "PRCP": "p", "WTEQ": "w"}[code]][int(v["date"][11:13])] = v["value"]
    return out


def observed(sid, day, tz, get):
    """One Weather Service station's day: {"t": {hour: deg F}, "w": {hour: [mph, from, gust]}}. An hour is the average from half past to half past."""
    start = dt.datetime.combine(day, dt.time(), tz).astimezone(dt.timezone.utc)
    end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time(), tz).astimezone(dt.timezone.utc)
    got = json.loads(get(f"https://api.weather.gov/stations/{sid}/observations?start={start:%Y-%m-%dT%H:%M:%SZ}&end={end:%Y-%m-%dT%H:%M:%SZ}&limit=500"))
    temps, winds, gusts = {}, {}, {}
    for o in got.get("features", []):
        p = o["properties"]
        at = dt.datetime.fromisoformat(p["timestamp"]).astimezone(tz) + dt.timedelta(minutes=30)
        if at.date() != day:
            continue
        def val(k):  # X: failed the Weather Service's own checks
            v = p.get(k) or {}
            return v.get("value") if v.get("qualityControl") != "X" else None
        c, speed, way, gust = (val(k) for k in ("temperature", "windSpeed", "windDirection", "windGust"))
        if c is not None:
            temps.setdefault(at.hour, []).append(c * 9 / 5 + 32)
        if speed is not None and (way is not None or speed == 0):
            winds.setdefault(at.hour, []).append((speed * 0.621371, math.radians(way or 0)))
        if gust is not None:
            gusts.setdefault(at.hour, []).append(gust * 0.621371)
    every = [v for vs in temps.values() for v in vs]
    if len(every) > 9 and max(every) == min(every):  # stuck
        temps = {}
    wind = {}
    for h, vs in winds.items():
        x, y = (sum(s * f(a) for s, a in vs) for f in (math.sin, math.cos))
        wind[h] = [round(sum(s for s, _ in vs) / len(vs)), round(math.degrees(math.atan2(x, y))) % 360, round(max(gusts[h])) if h in gusts else None]
    return {"t": bridge({h: sum(v) / len(v) for h, v in temps.items()}), "w": wind}


def bridge(t):
    """Fill gaps of up to 3 hours in {hour: temp} in a straight line between the readings on either side."""
    out, hours = dict(t), sorted(t)
    for a, b in zip(hours, hours[1:]):
        if b - a <= 4:
            out.update({h: t[a] + (t[b] - t[a]) * (h - a) / (b - a) for h in range(a + 1, b)})
    return out


def on_mountain(mid, day, tz, get):
    """A finished day from the mountain's own stations: {"hts": rows as heights() gives them, "wind": {hour: [mph, from, gust]}, "whole": ...}.
    hts is [] when fewer than three heights reported most ski hours. whole: nothing was missing, so there's no need to ask again."""
    ids = sorted({i for _, names in OWN[mid] for i in names.split()} | set(WIND[mid].split()))
    with futures.ThreadPoolExecutor(4) as pool:
        def ask(sid):
            try:
                return observed(sid, day, tz, get)
            except Exception as e:
                print(f"{mid}: nothing from {sid} ({e})")
                return {"t": {}, "w": {}}
        got = dict(zip(ids, pool.map(ask, ids)))
    rows = []
    for feet, names in OWN[mid]:
        each = [got[i]["t"] for i in names.split() if got[i]["t"]]
        t = {h: sum(v) / len(v) for h in range(24) if (v := [e[h] for e in each if h in e])}
        if sum(h in t for h in range(9, 16)) >= 5:
            full = len(t) >= 18  # the day's high and low need most of the day
            rows.append([feet, round(max(t.values()), 1) if full else None, round(min(t.values()), 1) if full else None,
                         [round(t[h], 1) if h in t else None for h in range(9, 16)],
                         round(low, 1) if (low := night_low(t)) is not None else None, None, None])
    # a sensor far off the line through the others is broken
    fit = [(r[0], statistics.mean(v for v in r[3] if v is not None)) for r in rows]
    if len(fit) >= 4:
        slope = statistics.median((b[1] - a[1]) / (b[0] - a[0]) for i, a in enumerate(fit) for b in fit[i + 1:])
        mid_t = statistics.median(v - slope * f for f, v in fit)
        rows = [r for r, (f, v) in zip(rows, fit) if abs(v - slope * f - mid_t) <= 12]
    blew = [got[i]["w"] for i in WIND[mid].split()]
    wind = next((w for w in blew if sum(h in w for h in range(9, 16)) >= 3 and any(v[0] for v in w.values())), {})  # all zeros: iced up
    return {"hts": rows if len(rows) >= 3 else [], "wind": wind, "whole": len(rows) == len(OWN[mid]) and bool(wind)}


def own_days(mid, days, today, tz, cache, get):
    """{day: on_mountain(...)} for these finished days. Kept in history.json, so a morning only asks for what it doesn't have yet:
    new days, and the last two if something was missing."""
    if mid not in OWN:
        return {}
    kept = cache.setdefault("own", {}).setdefault(mid, {})
    for d in days:
        day = dt.date.fromisoformat(d)
        if d in kept and (kept[d]["whole"] or (today - day).days > 2):
            continue
        new = on_mountain(mid, day, tz, get)
        if new["hts"] or d not in kept:
            kept[d] = new
    for d in sorted(kept)[:-10]:
        del kept[d]
    return kept


def real_wind(wind):
    """Measured wind in the shape forecast() gives it, or {} without any. Hours are text once they've been through history.json."""
    at = {int(h): v for h, v in wind.items()}
    hours = [at.get(h) for h in range(9, 16)]
    seen = [v for v in hours if v]
    if not seen:
        return {}
    # an hour it missed gets the average of the others
    x, y = (sum(s * f(math.radians(a)) for s, a, _ in seen) for f in (math.sin, math.cos))
    usual = [round(sum(v[0] for v in seen) / len(seen)), round(math.degrees(math.atan2(x, y))) % 360, None]
    hours = [v or usual for v in hours]
    top = max(seen, key=lambda v: v[0])
    return {"wind": [v[:2] for v in hours], "gust": [v[2] for v in hours], "W": top[0], "D": int(round(top[1] / 45) * 45) % 360}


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


def shares(planned, feet):
    """How much a finished day's snow differs by height: [[feet, share of what the station got], ...], lowest first, or [].
    planned: that morning's forecast by height, whose bottom and top amounts set the shares. feet: how high the reading is from.
    Between 195 pairs of nearby SNOTELs over two winters this cut the usual error in the other's total from about 45% to 25%.
    Kept between two thirds and one and a half, which did best on single days."""
    fell = [(n[0], n[6][0] + 10 * n[6][1]) for n in planned if len(n) > 6 and n[6]]  # inches, rain counted as 10 to 1
    if len(fell) < 2 or fell[0][0] == fell[-1][0]:
        return []
    (low, a), (high, b) = fell[0], fell[-1]
    here = a + (b - a) * min(1, max(0, (feet - low) / (high - low)))
    if min(a, b, here) < 0.5:  # too little to compare
        return []
    part = lambda v: round(min(1.5, max(0.67, v / here)), 2)
    return sorted([[low, part(a)], [high, part(b)]] + ([[feet, 1]] if low < feet < high else []))


def snow_last(r):
    """True when most of the day's new snow came after its last thawing hour, so it lies on top of the crust."""
    warm = [h for h, t in r["t"].items() if t >= 34]
    d = r["d"]
    if not warm or not d:
        return False
    after = [v for h, v in d.items() if h >= max(warm)]
    return bool(after) and after[-1] - after[0] >= max(1, (max(d.values()) - d[min(d)]) / 2)


def build(now, get=get, cache=None, old=None):
    """now: a time with its zone. Each mountain goes by its own clock: its date there, and whether its station should have reported by now.
    old: the last data.js, kept for a mountain whose feeds fail or whose station isn't in yet."""
    cache, old = cache if cache is not None else {}, old or {}
    days_at = lambda tz: [now.astimezone(tz).date() + dt.timedelta(days=d) for d in (-1, 0, 1)]
    result = {"dates": [d.isoformat() for d in days_at(TZ)], "mountains": {}}
    for mid in MOUNTAINS:
        tz = ZoneInfo(MOUNTAINS[mid][5])
        dates = days_at(tz)
        keys = [d.isoformat() for d in dates]
        try:
            if mid in OPEN_METEO:
                new = open_meteo(mid, dates[1], get)
            else:
                # from 8 am there a missing station is replaced by forecasts, unless an earlier run already had its readings
                late = now.astimezone(tz).hour >= 8 and old.get(mid, {}).get("days", {}).get(keys[0], {}).get("type") != "Measured"
                new = one(mid, dates[1], get, cache, dates, keys, late or mid not in old)
            result["mountains"][mid] = {**new, "at": now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
        except Exception as e:  # one mountain shouldn't hold up the rest
            print(f"{mid}: {e} - keeping its last data" if isinstance(e, NotReady) else f"{mid}: failed ({e!r})")
            if mid in old:
                result["mountains"][mid] = old[mid]
    return result, cache


def one(mid, today, get, cache, dates, keys, late):
    lat, lon, summit, sid, selev, tzname = MOUNTAINS[mid]
    tz = ZoneInfo(tzname)
    point = json.loads(get(f"https://api.weather.gov/points/{lat},{lon}"))
    grid = json.loads(get(point["properties"]["forecastGridData"]))
    try:
        foot = json.loads(get(f"https://api.weather.gov/points/{FOOT[mid]}"))
        grids = [json.loads(get(foot["properties"]["forecastGridData"])), grid]
    except Exception as e:
        print(f"{mid}: no forecast for the bottom ({e})")
        grids = [grid]
    cache.setdefault("hours", {})[mid] = remember(grids, cache.get("hours", {}).get(mid, {}), today, tz)
    saved = cache.setdefault(mid, {})
    groups = HEIGHTS[mid]
    try:
        got = readings([i for g in groups for i in g], today, get)
    except Exception as e:  # these only sharpen the numbers: without them the page uses the standard 3.5 degrees
        print(f"{mid}: no readings by height ({e})")
        got = {}
    for d in dates[1:]:
        saved[d.isoformat()] = night({**forecast(grid, d, summit, tz), "hts": by_height(grids, d, tz)}, saved.get(d.isoformat(), {}))

    def start_at(hour):
        """Yesterday's report runs to this hour today, so today's own snow starts there."""
        saved[keys[1]].update(dawn=forecast(grid, dates[1], summit, tz, hour)["dawn"], since=hour)
        for n, m in zip(saved[keys[1]]["hts"], by_height(grids, dates[1], tz, hour)):
            n[6] = m[6]

    backup = {}  # {day: where its snow came from}, only for days the mountain's usual source is missing. The page says so
    if sid:
        try:
            # the middle of several stations' snow stands for their middle height
            snow_feet = statistics.median(FEET[i] for i in SNOW[mid]) if mid in SNOW else selev
            past, few = middle_snow(mid, daily(sid, today, get), today, get)
            board = board_snow(mid, [p[0] for p in past], today, cache)
            main = BOARD[mid][1] if mid in BOARD else None
            if keys[0] in board:  # its report runs to 5 am today
                start_at(5)
            past = [[d, hi, lo, int(dict(board[d])[main] + 0.5) if d in board else snow, rain] for d, hi, lo, snow, rain in past]
            hand = hand_snow(mid, [p[0] for p in past], cache)
            past = by_hand(past, hand, got.get(sid, {})) if hand else past
            history = [[d, hi, lo, selev, snow, saved.get(d, {}).get("C", 40) / 100, rain]
                       for d, hi, lo, snow, rain in past]
            try:
                own = own_days(mid, [h[0] for h in history], today, tz, cache, lambda url: get(url, 2))
            except Exception as e:  # the stations in HEIGHTS still work
                print(f"{mid}: nothing from its own stations ({e})")
                own = {}
            history = [h + [own.get(h[0], {}).get("hts") or heights(groups, got, h[0]), snow_last(got.get(sid, {}).get(h[0], {"t": {}, "d": {}})),
                            shares(saved.get(h[0], {}).get("hts") or [], HAND[mid][1] if h[0] in hand else snow_feet)]
                       for h in history]
            backup = {h[0]: "one snow station" if h[0] in few else "a snow station" for h in history
                      if h[0] in few or mid in BOARD and h[0] not in board or mid in HAND and h[0] not in hand}
            yday = next((h for h in history if h[0] == keys[0]), None)
            if yday is None:
                raise NotReady(f"{mid}: station has no reading yet for {keys[0]}")
        except NotReady as e:
            if not late:
                raise
            print(e, "- using its forecasts instead")
            sid = None
    if sid:
        old = saved.get(keys[0], {"C": 40, "W": 10, "D": 270})
        near = min(yday[7], key=lambda n: abs(n[0] - summit)) if yday[7] else [selev, yday[1]]  # the reading closest to the summit's height
        temps = summit_hours(near, old.get("temp") or [], summit)
        if temps:
            old = {**old, "temp": temps}
        old = {**old, **real_wind(own.get(keys[0], {}).get("wind", {}))}
        # the high from 9 am to 3 pm, as on forecast days: the whole day's can be from midnight, before a cold front
        high = round(max((v for v in temps if v is not None), default=None) if temps else
                     old["T"] if old.get("temp") else (yday[1] if near[1] is None else near[1]) - (summit - near[0]) * RIDGE)
        days = {keys[0]: {**old, "type": "Measured", "T": high,
                          "S": sum(h[4] for h in history[-2:]), "R": yday[6], "rain": [0] * 7,
                          "note": "Yesterday · station readings"}}
        history = [with_board(h, board[h[0]]) if h[0] in board else h for h in history]
    else:
        # no snow station on the mountain: past days are the summit forecast saved on that morning, replaced by
        # the nearest station's readings (snow from the rise in depth, rain from water that fell above 34)
        history = {d: [d, f["T"], f.get("lo", f["T"] - 10), summit, f.get("S24", 0), f["C"] / 100, f.get("R24", 0), f.get("hts", []), False]
                   for d, f in saved.items() if d < keys[1] and "S24" in f}
        backup = dict.fromkeys(history, "that morning's forecast")
        sid = groups[0][0] if groups else None
        for d, r in got.get(sid, {}).items():
            if not {"hi", "lo"} <= r.keys():
                continue
            depth = [r["d"][h] for h in sorted(r["d"])]
            rise = round(max(0, depth[-1] - depth[0])) if depth else history.get(d, [0] * 5)[4]
            rain = round(sum(p for h, p in r["p"].items() if p > 0 and r["t"].get(h, 0) >= 34), 2)
            backup[d] = "a nearby automatic station" if depth else "that morning's forecast"
            history[d] = [d, r["hi"], r["lo"], FEET[sid], rise, saved.get(d, {}).get("C", 40) / 100, rain,
                          heights(groups, got, d), snow_last(r), shares(saved.get(d, {}).get("hts") or [], FEET[sid])]
        hills = hill_snow(mid, [(today - dt.timedelta(days=k)).isoformat() for k in range(8, 0, -1)], cache)
        for d in history:
            if d in hills:
                backup.pop(d, None)
                history[d][4] = int(hills[d] + 0.5)
                history[d][7] = [n[:6] for n in history[d][7]]  # not the forecast's own snow by height
                history[d][9:] = [shares(saved.get(d, {}).get("hts") or [], STANDS_FOR)]
        if keys[0] in hills:
            start_at(7)
        history = [history[d] for d in sorted(history)][-8:]
        if keys[0] in saved:
            days = {keys[0]: {**saved[keys[0]], "type": "Past forecast",
                              "note": "Yesterday · that morning's Weather Service forecast, not measured"}}
            if keys[0] in hills:
                days[keys[0]]["S"] = sum(h[4] for h in history[-2:])
        else:
            days = {keys[0]: {**saved[keys[1]], "type": "Estimate", "S": 0,
                              "note": "Yesterday · not measured. This copies today's forecast"}}
    for k, label in zip(keys[1:], ("Today", "Tomorrow")):
        days[k] = {**saved[k], "note": f"{label} · Weather Service forecast pulled {today:%b %d}"}
    for k in sorted(saved)[:-10]:
        del saved[k]
    return {"history": history, "days": days, "ahead": further(grid, grids, today, summit, tz, "Weather Service forecast"), "backup": {h[0]: backup[h[0]] for h in history if h[0] in backup}}


if __name__ == "__main__":
    try:
        cache = json.load(open("history.json"))
    except FileNotFoundError:
        cache = {}
    try:
        old = json.loads(open("data.js").read().split("=", 1)[1].rstrip(";\n"))["mountains"]
    except (FileNotFoundError, ValueError, KeyError):
        old = {}
    data, cache = build(dt.datetime.now(TZ), cache=cache, old=old)
    if data["mountains"] == old:  # nothing new from anywhere
        sys.exit("no mountain could be updated")
    open("data.js", "w").write("window.DATA=" + json.dumps(data) + ";\n")
    json.dump(cache, open("history.json", "w"))
    print("updated for", data["dates"][1])
