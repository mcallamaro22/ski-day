"""Draws the skyline behind each mountain's name: python3 skylines.py
What you'd see from one well-known viewpoint, worked out from the same height data as zones.py: for each
direction, how high the ground rises above eye level. It writes skylines.js. The view is the range people
know, not always the ski hill itself (the Tetons for Jackson Hole, Yotei for Niseko). Heights are stretched
to fill the picture, so they compare within one mountain, not between mountains."""
import json, math, sys
import zones

zones.UA = {"User-Agent": "ski-map-script"}
# where you stand (lat, lon), the direction you look (degrees), how wide the view is, how far to look (km)
VIEW = {
    "jh": (43.705, -110.670, 296, 62, 30),   # Tetons from the valley floor
    "mm": (37.656, -119.060, 282, 56, 25),   # Minarets and Ritter from Minaret Vista
    "pt": (39.170, -120.050, 268, 60, 30),   # west shore peaks from the middle of Lake Tahoe
    "sb": (40.620, -111.880, 112, 75, 25),   # Wasatch front from the Salt Lake valley
    "al": (40.592, -111.634, 160, 90, 8),    # Devils Castle and Sugarloaf from Alta village
    "pc": (40.735, -111.490, 218, 70, 25),   # Wasatch back from the Snyderville basin
    "bs": (45.262, -111.310, 279, 60, 25),   # Lone Mountain from Meadow Village
    "va": (39.605, -106.355, 40, 30, 25),    # Gore Range from the top of Vail Mountain
    "br": (39.500, -106.000, 255, 80, 20),   # Tenmile Range from across the valley
    "ab": (39.643, -105.873, 165, 90, 12),   # the East Wall and Lenawee from the base
    "cm": (39.512, -106.135, 205, 80, 20),   # Copper and the Tenmile peaks from the valley
    "wp": (39.955, -105.820, 165, 70, 25),   # the Divide above Winter Park from the Fraser valley
    "ki": (43.620, -72.960, 88, 60, 25),     # Pico and Killington from Rutland
    "jp": (44.915, -72.400, 272, 60, 25),    # Jay Peak from the east
    "sr": (44.400, -70.780, 305, 70, 25),    # Mahoosucs from Bethel
    "lo": (44.215, -71.790, 128, 70, 25),    # Franconia Ridge from Sugar Hill
    "ni": (42.862, 140.700, 113, 80, 20),    # Yotei from Hirafu
}
N = 150


def view(mid, terrain):
    lat, lon, look, wide, far = VIEW[mid]
    eye = terrain.metres(lat, lon) + 3
    out = []
    for i in range(N):
        a, best, d = math.radians(look - wide / 2 + wide * i / (N - 1)), -9.0, 400.0
        while d < far * 1000:
            z = terrain.metres(lat + d * math.cos(a) / 111320, lon + d * math.sin(a) / (111320 * math.cos(math.radians(lat))))
            best = max(best, math.degrees(math.atan2(z - eye - d * d / 14.6e6, d)))  # the earth curves away
            d += max(45, d * .006)
        out.append(best)
    lo, hi = min(out), max(out)
    print(mid, f"eye {eye:.0f} m, {lo:.1f} to {hi:.1f} degrees")
    return [round((v - lo) / (hi - lo) * 100) for v in out]


if __name__ == "__main__":
    try:
        have = json.loads(open("skylines.js").read().split("=", 1)[1].rstrip(";\n"))
    except FileNotFoundError:
        have = {}
    for mid in sys.argv[1:] or VIEW:
        have[mid] = view(mid, zones.Terrain(11))
    open("skylines.js", "w").write("window.SKY=" + json.dumps(have, separators=(",", ":")) + ";\n")
