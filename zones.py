#!/usr/bin/env python3
"""Work out each ski area's direction, steepness and height from real terrain. Run by hand, not daily.

Sources (free, no account):
- Runs, lifts and resort boundaries: OpenStreetMap, through the Overpass API.
- Terrain: USGS 3DEP elevation (about 10 m detail in the US), read from the public Terrarium tiles
  on AWS (s3://elevation-tiles-prod). The script checks the tiles against USGS's own elevation
  service at each summit before using them, and stops if they disagree by more than 30 ft.

Each run is sampled every 40 m. At every sample the slope's downhill direction and steepness come
from the terrain around it, so a run drawn in either direction, or a traverse, still gets the
direction the snow actually faces. Runs are then grouped by the lift that reaches them and the way they face into areas.

Writes zones.js (window.ZONES), which index.html uses in place of its hand-typed areas.
Standard library only.  Usage: python3 zones.py
"""
import json, math, re, struct, sys, time, urllib.parse, urllib.request, zlib

# bounding box (south, west, north, east), the resort's name in OpenStreetMap, and a summit to check
MOUNTAINS = {
    "jh": {"bbox": (43.56, -110.89, 43.61, -110.81), "resort": "Jackson Hole", "summit": (43.5975, -110.8697, 10450)},
    "sb": {"bbox": (40.55, -111.69, 40.60, -111.61), "resort": "Snowbird", "summit": (40.5603, -111.6567, 11000)},
    "al": {"bbox": (40.55, -111.69, 40.60, -111.61), "resort": "Alta", "summit": (40.5786, -111.6330, 10550)},
    "lo": {"bbox": (44.02, -71.67, 44.06, -71.60), "resort": "Loon", "summit": (44.0360, -71.6210, 3050)},
}
Z = 14                      # tile zoom: about 7 m per pixel at these latitudes
STEP = 40                   # metres between samples along a run
AREAS = 10                  # areas kept per mountain
# cat tracks, roads and traverses cross the slope, so they say nothing about which way the snow faces
NOT_A_SLOPE = re.compile(r"traverse|road|return|cat ?track|catwalk|bypass|connector|way home|out ?run|run ?out|access|squaw", re.I)
UA = {"User-Agent": "ski-day-app (personal project)"}
FT = 3.28084


def fetch(url, data=None, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


# ---------- terrain ----------
def png_rgb(raw):
    """Decode an 8-bit RGB or RGBA, non-interlaced PNG into rows of pixel tuples."""
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, w = 8, b"", 0
    while pos < len(raw):
        n, kind = struct.unpack(">I4s", raw[pos:pos + 8])
        body = raw[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, color = struct.unpack(">IIBB", body[:10])
            assert depth == 8 and color in (2, 6), "unexpected PNG format"
            bpp = 3 if color == 2 else 4
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    data, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        f, line = data[y * (stride + 1)], bytearray(data[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b, c = prev[x], prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[i:i + 3]) for i in range(0, stride, bpp)])
        prev = line
    return rows


class Terrain:
    def __init__(self):
        self.tiles = {}

    def _tile(self, tx, ty):
        if (tx, ty) not in self.tiles:
            rows = png_rgb(fetch(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png"))
            self.tiles[(tx, ty)] = [[r * 256 + g + b / 256 - 32768 for r, g, b in row] for row in rows]
        return self.tiles[(tx, ty)]

    def _px(self, x, y):
        tx, ty = int(x // 256), int(y // 256)
        return self._tile(tx, ty)[int(y) % 256][int(x) % 256]

    def metres(self, lat, lon):
        """Elevation in metres, bilinear between pixels."""
        n = 2 ** Z
        x = (lon + 180) / 360 * n * 256 - .5
        y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256 - .5
        x0, y0 = math.floor(x), math.floor(y)
        fx, fy = x - x0, y - y0
        return (self._px(x0, y0) * (1 - fx) * (1 - fy) + self._px(x0 + 1, y0) * fx * (1 - fy)
                + self._px(x0, y0 + 1) * (1 - fx) * fy + self._px(x0 + 1, y0 + 1) * fx * fy)

    def slope(self, lat, lon, d=20):
        """(downhill direction in degrees from north, steepness in degrees, elevation in m) at a point."""
        dlat, dlon = d / 111320, d / (111320 * math.cos(math.radians(lat)))
        e, w = self.metres(lat, lon + dlon), self.metres(lat, lon - dlon)
        n, s = self.metres(lat + dlat, lon), self.metres(lat - dlat, lon)
        dzdx, dzdy = (e - w) / (2 * d), (n - s) / (2 * d)
        face = math.degrees(math.atan2(-dzdx, -dzdy)) % 360
        return face, math.degrees(math.atan(math.hypot(dzdx, dzdy))), self.metres(lat, lon)


def usgs_feet(lat, lon):
    """USGS's own point elevation service, used only to check the tiles."""
    q = urllib.parse.urlencode({"x": lon, "y": lat, "units": "Feet", "wkid": 4326, "includeDate": "false"})
    return float(json.loads(fetch(f"https://epqs.nationalmap.gov/v1/json?{q}"))["value"])


# ---------- map data ----------
def overpass(bbox):
    b = ",".join(map(str, bbox))
    q = (f'[out:json][timeout:120];way["landuse"="winter_sports"]({b});out geom tags;'
         f'way["piste:type"="downhill"]({b});out geom tags;way["aerialway"]({b});out geom tags;')
    return json.loads(fetch("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode()))["elements"]


def inside(pt, poly):
    lat, lon, hit = pt[0], pt[1], False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (a > lat) != (c > lat) and lon < (d - b) * (lat - a) / (c - a) + b:
            hit = not hit
    return hit


def metres_between(a, b):
    return math.hypot((b[0] - a[0]) * 111320, (b[1] - a[1]) * 111320 * math.cos(math.radians(a[0])))


def along(line):
    """Points every STEP metres along a line."""
    out = [line[0]]
    for a, b in zip(line, line[1:]):
        n = max(1, round(metres_between(a, b) / STEP))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


def within(poly):
    """Grid points every STEP metres inside a drawn ski area (a closed outline)."""
    lats, lons = [p[0] for p in poly], [p[1] for p in poly]
    dlat, dlon = STEP / 111320, STEP / (111320 * math.cos(math.radians(lats[0])))
    pts, lat = [], min(lats)
    while lat <= max(lats):
        lon = min(lons)
        while lon <= max(lons):
            if inside((lat, lon), poly):
                pts.append((lat, lon))
            lon += dlon
        lat += dlat
    return pts or poly


def circ_mean(angles, weights):
    x = sum(w * math.sin(math.radians(a)) for a, w in zip(angles, weights))
    y = sum(w * math.cos(math.radians(a)) for a, w in zip(angles, weights))
    return math.degrees(math.atan2(x, y)) % 360, math.hypot(x, y) / (sum(weights) or 1)


def median(v):
    v = sorted(v)
    return v[len(v) // 2]


DIRS = ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"]


def measure(mid, terrain):
    m = MOUNTAINS[mid]
    els = overpass(m["bbox"])
    bounds = [[(p["lat"], p["lon"]) for p in e["geometry"]] for e in els
              if e.get("tags", {}).get("landuse") == "winter_sports" and m["resort"].lower() in e["tags"].get("name", "").lower()]
    if not bounds:
        raise SystemExit(f"{mid}: no resort boundary named {m['resort']!r} in OpenStreetMap")
    inres = lambda pts: any(inside(pts[len(pts) // 2], b) for b in bounds)
    lifts = []
    for e in els:
        t = e.get("tags", {})
        if "aerialway" in t and t["aerialway"] not in ("station", "pylon", "zip_line", "goods") and "geometry" in e:
            ends = [(e["geometry"][0]["lat"], e["geometry"][0]["lon"]), (e["geometry"][-1]["lat"], e["geometry"][-1]["lon"])]
            if inres(ends):
                top = max(ends, key=lambda p: terrain.metres(*p))
                lifts.append((t.get("name") or t["aerialway"].replace("_", " "), top))
    runs = []
    for e in els:
        t = e.get("tags", {})
        if t.get("piste:type") != "downhill" or "geometry" not in e:
            continue
        line = [(p["lat"], p["lon"]) for p in e["geometry"]]
        if not inres(line):
            continue
        pts = within(line) if line[0] == line[-1] and len(line) > 3 else along(line)
        s = [terrain.slope(*p) for p in pts]
        steep = [x[1] for x in s]
        face, spread = circ_mean([x[0] for x in s], [math.sin(math.radians(x[1])) for x in s])
        length = len(pts) * STEP
        hi_pt = pts[max(range(len(s)), key=lambda i: s[i][2])]
        lo_pt = pts[min(range(len(s)), key=lambda i: s[i][2])]
        # a run whose line heads across the fall line (more than 55° off it) is a traverse
        if line[0] != line[-1] and lo_pt != hi_pt:
            dy, dx = lo_pt[0] - hi_pt[0], (lo_pt[1] - hi_pt[1]) * math.cos(math.radians(lo_pt[0]))
            if abs((math.degrees(math.atan2(dx, dy)) - face + 540) % 360 - 180) > 55:
                continue
        if NOT_A_SLOPE.search(t.get("name", "")):
            continue
        runs.append({"name": t.get("name", ""), "face": face, "hi_pt": hi_pt, "spread": spread, "steep": median(steep),
                     "elev": sum(x[2] for x in s) / len(s) * FT, "top": max(x[2] for x in s) * FT,
                     "bottom": min(x[2] for x in s) * FT, "len": length, "pts": pts,
                     "level": t.get("piste:difficulty", "")})
    # cat tracks and traverses are nearly flat or cross the slope: leave them out of the areas
    runs = [r for r in runs if r["steep"] >= 8 and r["spread"] >= .35]
    return runs, lifts


def group(runs, lifts):
    """An area = runs reached from the same lift that face the same way (to the nearest 45°)."""
    near = lambda p: min(lifts, key=lambda l: metres_between(l[1], p))[0] if lifts else ""
    groups = {}
    for r in runs:
        groups.setdefault((near(r["hi_pt"]), round(r["face"] / 45) % 8), []).append(r)
    # the biggest area facing each way first, so north and south sides are both there, then the next biggest
    size = lambda kv: -sum(r["len"] for r in kv[1])
    ranked, seen, picked = sorted(groups.items(), key=size), set(), []
    # and always the terrain off the highest lift (Rendezvous Bowl off the tram, for example)
    picked.append(max(ranked, key=lambda kv: max(r["top"] for r in kv[1])))
    seen.add(picked[0][0][1])
    for kv in ranked:
        if kv[0][1] not in seen and sum(r["len"] for r in kv[1]) >= 1500:
            seen.add(kv[0][1]); picked.append(kv)
    picked += [kv for kv in ranked if kv not in picked]
    areas = []
    for (lift, octant), rs in sorted(picked[:AREAS], key=size):
        w = [r["len"] for r in rs]
        face, _ = circ_mean([r["face"] for r in rs], w)
        named = []
        for r in sorted(rs, key=lambda r: -r["len"]):
            if r["name"] and r["name"] not in named:
                named.append(r["name"])
        areas.append({"name": ", ".join(named[:2]) or f"{DIRS[octant]} side", "face": round(face),
                      "elev": round(sum(r["elev"] * x for r, x in zip(rs, w)) / sum(w), -1),
                      "steep": round(median([r["steep"] for r in rs])), "lift": lift,
                      "top": round(max(r["top"] for r in rs), -1), "bottom": round(min(r["bottom"] for r in rs), -1),
                      "runs": named})
    return areas


def check(mid, terrain):
    """The tiles must match USGS's own elevation service at a point on the mountain."""
    lat, lon, _ = MOUNTAINS[mid]["summit"]
    tile, usgs = terrain.metres(lat, lon) * FT, usgs_feet(lat, lon)
    print(f"  terrain check: tiles {tile:,.0f} ft, USGS service {usgs:,.0f} ft")
    if abs(tile - usgs) > 30:
        raise SystemExit(f"{mid}: elevation tiles and USGS disagree by {abs(tile - usgs):.0f} ft, stopping")


if __name__ == "__main__":
    terrain, out = Terrain(), {}
    for mid in sys.argv[1:] or MOUNTAINS:
        print(mid, MOUNTAINS[mid]["resort"])
        check(mid, terrain)
        runs, lifts = measure(mid, terrain)
        areas = group(runs, lifts)
        print(f"  {len(runs)} runs, {len(lifts)} lifts -> {len(areas)} areas. Highest run terrain "
              f"{max(r['top'] for r in runs):,.0f} ft, resort's listed top {MOUNTAINS[mid]['summit'][2]:,} ft")
        for a in areas:
            print(f"    {a['name'][:40]:40} faces {a['face']:3} ({DIRS[round(a['face'] / 45) % 8]}), "
                  f"{a['elev']:,.0f} ft ({a['bottom']:,.0f}-{a['top']:,.0f}), {a['steep']}°, lift: {a['lift']}")
        out[mid] = [[a["name"], a["face"], int(a["elev"]), a["steep"], a["lift"], a["runs"][:8]] for a in areas]
        time.sleep(2)
    try:
        old = json.loads(open("zones.js").read().split("=", 1)[1].rstrip(";\n"))
    except FileNotFoundError:
        old = {}
    old.update(out)
    open("zones.js", "w").write("// made by zones.py from OpenStreetMap runs and USGS terrain\nwindow.ZONES="
                                + json.dumps(old) + ";\n")
    print("wrote zones.js")
