#!/usr/bin/env python3
"""Work out each ski area's direction, steepness and height from real terrain. Run by hand, not daily.

Sources (free, no account):
- Runs, lifts and resort boundaries: OpenStreetMap, through the Overpass API.
- Terrain: USGS 3DEP elevation (about 10 m detail in the US), read from the public Terrarium tiles
  on AWS (s3://elevation-tiles-prod). The script checks the tiles against USGS's own elevation
  service at each summit before using them, and stops if they disagree by more than 30 ft.

Each run is sampled every 40 m. At every sample the slope's downhill direction and steepness come
from the terrain around it, so a run drawn in either direction, or a traverse, still gets the
direction the snow actually faces. Runs are then sorted into the zones listed below, and each zone is split
into sides by the way its slopes face.

Writes zones.js (window.ZONES), which index.html uses in place of its hand-typed areas, and maps/<id>.json,
the terrain, runs and lifts that scene.js draws.
Standard library only.  Usage: python3 zones.py
"""
import base64, json, math, os, re, struct, sys, time, urllib.parse, urllib.request, zlib

# bounding box (south, west, north, east), the resort's name in OpenStreetMap, and a summit to check
MOUNTAINS = {
    "jh": {"bbox": (43.56, -110.89, 43.61, -110.81), "resort": "Jackson Hole", "summit": (43.5975, -110.8697, 10450)},
    "sb": {"bbox": (40.55, -111.69, 40.60, -111.61), "resort": "Snowbird", "summit": (40.5603, -111.6567, 11000)},
    "al": {"bbox": (40.55, -111.69, 40.60, -111.61), "resort": "Alta", "summit": (40.5786, -111.6330, 10550)},
    "lo": {"bbox": (44.02, -71.67, 44.06, -71.60), "resort": "Loon", "summit": (44.0360, -71.6210, 3050)},
    "pc": {"bbox": (40.59, -111.61, 40.72, -111.48), "resort": "Park City Mountain", "summit": (40.6010, -111.5560, 10026)},
    "ki": {"bbox": (43.57, -72.87, 43.645, -72.76), "resort": "Killington Resort", "summit": (43.6045, -72.8201, 4241)},
    "sr": {"bbox": (44.44, -70.93, 44.50, -70.82), "resort": "Sunday River", "summit": (44.4736, -70.8806, 3140)},
    "jp": {"bbox": (44.90, -72.56, 44.95, -72.48), "resort": "Jay Peak Resort", "summit": (44.9240, -72.5260, 3968)},
    "mm": {"bbox": (37.60, -119.08, 37.67, -118.98), "resort": "Mammoth Mountain", "summit": (37.6311, -119.0326, 11053)},
    "pt": {"bbox": (39.14, -120.31, 39.22, -120.20), "resort": "Palisades Tahoe", "summit": (39.1969, -120.2828, 9050)},
    "bs": {"bbox": (45.23, -111.49, 45.32, -111.36), "resort": "Big Sky Resort", "summit": (45.2783, -111.4506, 11166)},
    "va": {"bbox": (39.55, -106.42, 39.65, -106.29), "resort": "Vail", "summit": (39.6046, -106.3566, 11570)},
    "br": {"bbox": (39.44, -106.13, 39.51, -106.03), "resort": "Breckenridge Resort", "summit": (39.4727, -106.1013, 12840)},
    "ab": {"bbox": (39.59, -105.91, 39.66, -105.84), "resort": "Arapahoe Basin", "summit": (39.6245, -105.8744, 12440),
           # the East Wall and Steep Gullies: a hike or a long traverse, and often closed. On the map, but never suggested
           "leave_out": r"notch|tree chute|north pole|snorkel nose|corner chute|humbugs|hidden chute|vertical|jet chute|sex favors|booger|east wall|steep gully|gauthier|janitors only"},
    "cm": {"bbox": (39.44, -106.20, 39.52, -106.11), "resort": "Copper Mountain", "summit": (39.4718, -106.1569, 12300)},
    "wp": {"bbox": (39.82, -105.83, 39.91, -105.72), "resort": "Winter Park Resort", "summit": (39.8443, -105.7819, 11980),
           # the Vasquez Cirque: hike-to
           "leave_out": r"headwall|south basin|belle fourche|\b[a-g] chute|alphabet"},
    # Japan: USGS doesn't cover it, so the tiles aren't checked against it
    "ni": {"bbox": (42.83, 140.62, 42.90, 140.73), "resort": "Niseko United", "summit": (42.8744, 140.6564, 4291), "usgs": False},
}
Z = 14                      # tile zoom: about 7 m per pixel at these latitudes
STEP = 40                   # metres between samples along a run
MIN_SHARE = .10             # a side is shown if it holds at least this share of its zone's runs
# The one hand-made part: the parts of each mountain people know, and the lifts that serve them.
# A zone can also claim runs by name ("runs") or by where they end ("ends": south, west, north, east).
# Those are checked first, in order. "ride" overrides which lift the app tells people to take,
# and "links" are connecting lifts it never names.
ZONES = {
    "jh": [
        {"name": "The Hobacks", "runs": r"\bhoback\b", "ride": "Sublette Quad Chair"},
        {"name": "Rendezvous Bowl & upper mountain", "lifts": ["Aerial Tram", "Sublette Quad Chair"], "ride": "Aerial Tram"},
        {"name": "Thunder", "lifts": ["Thunder Quad Chair"]},
        {"name": "Casper Bowl", "lifts": ["Casper Bowl High Speed Quad"]},
        {"name": "Bridger Gondola & mid-mountain", "lifts": ["Bridger Gondola", "Marmot Double"], "ride": "Bridger Gondola"},
        {"name": "Teton Lift", "lifts": ["Teton Lift"]},
        {"name": "Après Vous & lower mountain", "lifts": ["Apres Vous High Speed Quad", "Teewinot High Speed Quad",
            "Sweetwater Gondola Upper", "Sweetwater Gondola Lower", "Eagle's Rest", "Union Pass Quad", "Moose Creek Quad"]},
    ],
    "sb": [
        # over the ridge: every run that ends in the basin, whichever lift is nearest its top
        {"name": "Mineral Basin", "ends": (40.545, -111.6455, 40.5645, -111.625), "lifts": ["Mineral Basin"], "ride": "Mineral Basin"},
        {"name": "Little Cloud", "lifts": ["Little Cloud"]},
        {"name": "Peruvian Gulch & the Tram", "lifts": ["Aerial Tram", "Peruvian", "Peruvian Tunnel", "Baldy", "Chickadee Lift"]},
        {"name": "Gad Valley", "lifts": ["Gad 2", "Gadzoom", "Mid-Gad Lift"]},
        {"name": "Lower mountain", "lifts": ["Baby Thunder", "Wilbere", "Thunder Tube", "Conveyor #3"]},
    ],
    "al": [
        {"name": "Collins & Wildcat", "runs": r"rustler|eagle's nest|high nowhere|baldy chutes|ballroom", "lifts": ["Collins", "Wildcat", "Transfer Tow", "Alta Lodge Tow", "Rustler Lift"]},
        {"name": "Sugarloaf & Devil's Castle", "lifts": ["Sugarloaf"]},
        {"name": "Supreme & Catherine's", "lifts": ["Supreme"]},
        {"name": "Sunnyside & Albion", "lifts": ["Sunnyside", "Snowpine Lift", "Little Griz", "Big Griz"]},
    ],
    "lo": [
        {"name": "North Peak", "lifts": ["North Peak Express Quad", "East Basin Double"]},
        {"name": "Loon Peak summit", "lifts": ["White Mountain Express", "Tote Road Quad"]},
        {"name": "Lower Loon Peak", "lifts": ["Kancamagus 8"]},
        {"name": "South Peak", "lifts": ["Lincoln Express Quad", "Timbertown Quad", "River's Edge"]},
        {"name": "Base & Seven Brothers", "lifts": ["Seven Brothers Express Quad", "Kissin' Cousin Double",
            "Little Sister Double", "Sarsaparilla Carpet Lift"]},
    ],
    "pc": [
        {"name": "Jupiter", "lifts": ["Jupiter Lift"]},
        {"name": "McConkey's & Pioneer", "lifts": ["McConkey's Hi-Speed Six-Pack", "Pioneer Lift"], "ride": "McConkey's Hi-Speed Six-Pack"},
        {"name": "Thaynes & Motherlode", "lifts": ["Thaynes Lift", "Motherlode Express"], "ride": "Motherlode Express"},
        {"name": "Silverlode, Bonanza & King Con", "lifts": ["Silverlode Hi-Speed Six-Pack", "Bonanza Hi-Speed Six-Pack", "King Con Express"]},
        {"name": "Park City base", "lifts": ["Payday Hi-Speed Six-Pack", "Crescent Hi-Speed Quad", "Eagle Lift", "Eaglet Lift", "3 Kings Lift",
            "First Time Lift", "Town Lift", "Silver Star Lift"]},
        {"name": "Iron Mountain", "lifts": ["Iron Mountain Express", "Flatiron", "Quicksilver Gondola"], "ride": "Iron Mountain Express"},
        {"name": "Dreamscape", "lifts": ["Dreamscape", "Dreamcatcher", "Day Break"]},
        {"name": "Ninety-Nine 90 & Peak 5", "lifts": ["Ninety-Nine 90 Express", "Peak 5"]},
        {"name": "Tombstone & Timberline", "lifts": ["Tombstone Express", "Timberline"], "ride": "Tombstone Express"},
        {"name": "Super Condor", "lifts": ["Super Condor Express"]},
        {"name": "Red Pine, Saddleback & Sun Peak", "lifts": ["Red Pine Gondola", "Saddleback Express", "High Meadow Express", "Sun Peak Express", "Short Cut", "Sunrise Gondola"],
            "links": ["Short Cut"]},
        {"name": "Canyons base", "lifts": ["Orange Bubble Express", "Over and Out", "Cabriolet", "Frostwood Gondola"], "ride": "Orange Bubble Express"},
    ],
    "ki": [
        {"name": "Killington Peak", "lifts": ["K-1 Express Gondola", "North Ridge Quad", "Canyon Quad"], "ride": "K-1 Express Gondola"},
        {"name": "South Ridge", "lifts": ["South Ridge Quad"]},
        {"name": "Snowdon", "lifts": ["Snowdon Six", "Snowdon Triple"], "ride": "Snowdon Six"},
        {"name": "Superstar", "lifts": ["Superstar Express Six"]},
        {"name": "Ramshead", "lifts": ["Ramshead Express Quad", "Alpine Training Venue Poma", "Snowplay Carpet I", "Snowplay Carpet II"], "ride": "Ramshead Express Quad"},
        {"name": "Snowshed", "lifts": ["Snowshed Express Quad", "Snowshed Double", "Learn To Snowboard Carpet"], "ride": "Snowshed Express Quad"},
        {"name": "Skye Peak & Needle's Eye", "lifts": ["Skye Peak Express Quad", "Skyeship Express Gondola Stage 1", "Skyeship Express Gondola Stage 2",
            "Needle's Eye Express Quad", "Northbrook Quad"], "ride": "Skye Peak Express Quad"},
        {"name": "Bear Mountain & Sunrise", "lifts": ["Bear Mountain Quad", "Devil's Fiddle", "Sunrise Village Triple"], "ride": "Bear Mountain Quad"},
    ],
    "sr": [
        {"name": "South Ridge & Locke", "lifts": ["South Ridge Express", "Chondola", "Locke Mountain Triple", "Lower Sundance Surface Lift",
            "Middle Sundance Surface Lift", "Upper Sundance Surface Lift", "Gould Acadmey Surface Lift", "Merrill Hill Triple", "Merrill Hill II"]},
        {"name": "Barker", "lifts": ["Barker 6"]},
        {"name": "Spruce Peak", "lifts": ["Spruce Peak Triple"]},
        {"name": "North Peak", "lifts": ["North Peak Express"]},
        {"name": "White Cap", "lifts": ["White Cap Quad", "Little White Cap Quad", "White Heat Quad"], "ride": "White Cap Quad"},
        {"name": "Aurora", "lifts": ["Aurora Peak Quad"]},
        {"name": "Oz", "lifts": ["Oz Quad"]},
        {"name": "Jordan", "lifts": ["Jordan 8", "Jordan Mountain Double", "Quantum Leap Triple"], "ride": "Jordan 8"},
    ],
    "jp": [
        {"name": "Jay Peak summit", "lifts": ["Aerial Tram"]},
        {"name": "Jet", "lifts": ["Jet Triple Chair"]},
        {"name": "Bonaventure & Stateside", "lifts": ["Bonaventure Quad", "Metro Quad", "Stateside Moving Carpet"], "ride": "Bonaventure Quad"},
        {"name": "Flyer & Tramside", "lifts": ["Flyer Express Quad", "Taxi Quad", "Village Double Chair", "Tramside Moving Carpet"], "ride": "Flyer Express Quad"},
    ],
    "mm": [
        {"name": "Summit", "lifts": ["Panorama Gondola Upper", "Chair 23"], "ride": "Panorama Gondola Upper"},
        {"name": "Face Lift & High Five", "lifts": ["Face Lift Express", "High Five Express"]},
        {"name": "Main Lodge", "lifts": ["Broadway Express", "Stump Alley Express", "Unbound Express", "Discovery Express",
            "Panorama Gondola Lower", "Gold Rush Express", "Chair 21"], "ride": "Broadway Express"},
        {"name": "West side (Chairs 12-14)", "lifts": ["Chair 12", "Chair 13", "Chair 14"]},
        {"name": "Canyon Lodge & Lincoln Mountain", "lifts": ["Canyon Express", "Roller Coaster Express", "Chair 20", "Chair 22", "Chair 7", "Chair 8",
            "Schoolyard Express", "Festival Poma", "Village Gondola"], "ride": "Canyon Express"},
        {"name": "Back side & Eagle", "lifts": ["Cloud Nine Express", "Chair 25", "Eagle Express"]},
    ],
    "pt": [
        {"name": "KT-22", "lifts": ["KT22 Express", "Olympic Lady", "Exhibition"], "ride": "KT22 Express"},
        {"name": "Red Dog & Far East", "lifts": ["Red Dog Express", "Resort Chair", "Far East Express", "First Venture"], "ride": "Red Dog Express"},
        {"name": "Headwall & Siberia", "lifts": ["Headwall Express", "Siberia Express", "Wa She Shu"]},
        {"name": "High Camp & Gold Coast", "lifts": ["Aerial Tram", "Gold Coast Funitel", "Gold Coast Express", "Big Blue Express", "Emigrant",
            "Broken Arrow", "Belmont", "Bailey's Beach", "Mountain Meadow", "High Camp Carpet"], "ride": "Gold Coast Funitel"},
        {"name": "Shirley Lake & Granite Chief", "lifts": ["Shirley Lake Express", "Granite Chief", "Solitude", "Silverado"]},
        {"name": "Alpine Meadows summit", "lifts": ["Summit Six", "Alpine Bowl", "Roundhouse"], "ride": "Summit Six"},
        {"name": "Alpine Meadows lower", "lifts": ["Treeline Cirque", "Kangaroo", "Yellow", "Subway", "Meadow", "Base to Base Gondola", "Sun Kid", "Sun Daddy"],
            "links": ["Base to Base Gondola"]},
        {"name": "Alpine Meadows, Sherwood side", "lifts": ["Scott", "Lakeview", "Sherwood Express"]},
    ],
    "bs": [
        {"name": "Lone Peak", "lifts": ["Lone Peak Tram", "Powder Seeker 6", "Headwaters 2"], "ride": "Lone Peak Tram"},
        {"name": "Challenger", "lifts": ["Challenger 3"]},
        {"name": "Shedhorn & Dakota", "lifts": ["Shedhorn 4 - High Speed", "Dakota 3"]},
        {"name": "Mountain Village", "lifts": ["Ramcharger 8 - High Speed", "Swift Current 6", "Explorer Gondola Lower", "Explorer Gondola Upper",
            "White Otter 2", "Cascade 3", "Little Thunder 2", "Bear Back Poma"], "ride": "Ramcharger 8 - High Speed"},
        {"name": "Andesite Mountain", "lifts": ["Thunder Wolf", "Southern Comfort", "Lone Moose Triple", "Highlands"], "ride": "Thunder Wolf"},
        {"name": "Moonlight Basin", "lifts": ["Iron Horse 4", "Pony Express 3", "Lone Tree 4", "Derringer 4", "Jayhawk", "Stagecoach", "Madison 8"],
            "ride": "Madison 8"},
    ],
    "va": [
        {"name": "Lionshead", "lifts": ["Eagle Bahn Gondola", "Pride Express Lift", "Born Free Express Lift", "Little Eagle", "Cascade Village Lift"],
            "ride": "Eagle Bahn Gondola"},
        {"name": "Game Creek Bowl", "lifts": ["Game Creek Express Lift"]},
        {"name": "Vail Village front side", "lifts": ["Gondola One", "Avanti Express Lift", "Mountain Top Express Lift", "Wildwood Express Lift",
            "Black Forest", "Gopher Hill Lift"], "ride": "Gondola One"},
        {"name": "Golden Peak & Riva", "lifts": ["Riva Bahn Express Lift", "Golden Peak"]},
        {"name": "Northwoods & Highline", "lifts": ["Northwoods Express Lift", "Highline Express Lift", "Sourdough Express Lift"]},
        {"name": "Back Bowls", "lifts": ["Sun Down Express", "High Noon Express Lift", "Sun Up Express Lift", "Tea Cup Express Lift"]},
        {"name": "China Bowl & Mongolia", "lifts": ["Orient Express Lift", "Mongolia", "Wapiti"], "ride": "Orient Express Lift"},
        {"name": "Blue Sky Basin", "lifts": ["Skyline Express Lift", "Pete's Express Lift", "Earl's Express Lift"]},
    ],
    "br": [
        {"name": "Imperial & Peak 8 bowls", "lifts": ["Imperial SuperChair", "Horseshoe Bowl T-Bar", "6-Chair"], "ride": "Imperial SuperChair"},
        {"name": "Peak 6", "lifts": ["Kensho SuperChair", "Zendo Chair"], "ride": "Kensho SuperChair"},
        {"name": "Peak 7", "lifts": ["Independence SuperChair", "Freedom Superchair"]},
        {"name": "Peak 8", "lifts": ["Colorado SuperChair", "Rocky Mountain SuperChair", "FIVE SuperChair", "Rip's Ride", "Trygve's Platter",
            "BreckConnect Gondola", "Peak 8 SuperConnect Upper", "Snowflake"], "ride": "Colorado SuperChair"},
        {"name": "Peak 9", "lifts": ["Beaver Run SuperChair", "Mercury SuperChair", "C-Chair", "A-Chair", "E-Chair", "QuickSilver SuperChair",
            "El Dorado Platter", "Camelback Platter", "Peak 8 SuperConnect Lower"], "links": ["Peak 8 SuperConnect Lower"]},
        {"name": "Peak 10", "lifts": ["Falcon SuperChair"]},
    ],
    "ab": [
        {"name": "Montezuma Bowl", "ends": (39.605, -105.895, 39.6225, -105.865), "lifts": ["Zuma Lift", "Lazy J Tow"], "ride": "Zuma Lift"},
        {"name": "Pallavicini", "lifts": ["Pallavicini Lift"]},
        {"name": "The Beavers", "lifts": ["Beavers"]},
        {"name": "Lenawee Mountain", "lifts": ["Lenawee Express"]},
        {"name": "Black Mountain & lower front side", "lifts": ["Black Mountain Express", "Molly Hogan Lift", "Pika Place", "Molly's Magic Carpet"],
            "ride": "Black Mountain Express"},
    ],
    "cm": [
        {"name": "Copper Bowl", "runs": r"matchless|bradley|iron mask|lallarook|schaefer", "lifts": ["Mountain Chief", "Blackjack"], "ride": "Mountain Chief"},
        {"name": "Resolution Bowl", "runs": r"triple zero|atlantic cornice|pacific cornice", "lifts": ["Resolution"], "ride": "Resolution"},
        {"name": "Tucker Mountain", "lifts": ["Three Bears"]},
        {"name": "Spaulding Bowl", "lifts": ["Storm King"]},
        {"name": "Union Peak", "lifts": ["Sierra", "Rendezvous", "Celebrity Ridge"], "ride": "Sierra"},
        {"name": "Super Bee & Alpine", "lifts": ["Super Bee", "Alpine", "Stinger"], "ride": "Super Bee"},
        {"name": "American Eagle & Excelerator", "lifts": ["American Eagle", "Excelerator", "Pitchfork", "Gem", "Easy Rider"]},
        {"name": "American Flyer & Timberline", "lifts": ["American Flyer", "Timberline Express", "Woodward Express", "Rug Rat", "Slingshot"],
            "ride": "American Flyer"},
        {"name": "West Village", "lifts": ["Lumberjack", "Kokomo Express"]},
    ],
    "wp": [
        {"name": "Mary Jane", "runs": r"^outhouse$|drunken frenchman|gandy dancer", "lifts": ["Super Gauge Express", "Iron Horse", "Challenger",
            "Sunnyside Express", "Pony Express", "Galloping Goose", "High Lonesome Express"], "ride": "Super Gauge Express"},
        {"name": "Parsenn Bowl", "lifts": ["Panoramic Express"]},
        {"name": "Eagle Wind", "lifts": ["Eagle Wind"]},
        {"name": "Vasquez Ridge", "lifts": ["Wild Spur Express"]},
        {"name": "Winter Park side", "lifts": ["The Gondola", "Explorer Express", "Olympia Express", "Gemini Express", "Prospector Express",
            "Looking Glass", "Arrow", "Discovery", "Endeavor", "Lariat", "Village Cabriolet", "Spirit", "Meteor", "Comet"], "ride": "The Gondola"},
    ],
    "ni": [
        {"name": "Hanazono", "lifts": ["Hanazono Hooded Lift #1", "Hanazono Quad #2", "Hanazono Quad #3", "Hanazono Symphony Gondola"]},
        {"name": "Grand Hirafu, upper", "lifts": ["Ace Pair #3", "Ace Pair #4", "King Lift #4", "King Hooded Lift #3", "Swinging Monkey"]},
        {"name": "Grand Hirafu, lower", "lifts": ["Ace Gondola", "King Gondola", "Ace Family Quad #1", "King Holiday Pair #1"], "ride": "Ace Gondola"},
        {"name": "Niseko Village", "lifts": ["Niseko Gondola", "Banzai Chair", "Community Chair", "Mori-no Chair", "Village Express",
            "Upper Village Gondola", "Country Road Chair", "Wonderland Chair A", "Wonderland Chair B"], "ride": "Niseko Gondola"},
        {"name": "Annupuri", "lifts": ["Niseko Annupuri Gondola", "Jumbo Quad Lift #1", "Jumbo Pair Lift #2", "Jumbo Pair #3", "Jumbo Pair #4",
            "Dream Quad Lift #1"], "ride": "Niseko Annupuri Gondola"},
    ],
}
# cat tracks, roads and traverses cross the slope, so they say nothing about which way the snow faces
NOT_A_SLOPE = re.compile(r"traverse|road|return|cat ?track|catwalk|bypass|connector|way home|out ?run|run ?out|access|approach|squaw", re.I)
UA = {"User-Agent": "ski-day-app (personal project)"}
FT = 3.28084


def fetch(url, data=None, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(8 * (i + 1))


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
    def __init__(self, zoom=Z):
        self.zoom = zoom
        self.tiles = {}

    def _tile(self, tx, ty):
        if (tx, ty) not in self.tiles:
            rows = png_rgb(fetch(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{self.zoom}/{tx}/{ty}.png"))
            self.tiles[(tx, ty)] = [[r * 256 + g + b / 256 - 32768 for r, g, b in row] for row in rows]
        return self.tiles[(tx, ty)]

    def _px(self, x, y):
        tx, ty = int(x // 256), int(y // 256)
        return self._tile(tx, ty)[int(y) % 256][int(x) % 256]

    def metres(self, lat, lon):
        """Elevation in metres, bilinear between pixels."""
        n = 2 ** self.zoom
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
    for i in range(6):          # the service sometimes sends an empty or broken reply
        try:
            return float(json.loads(fetch(f"https://epqs.nationalmap.gov/v1/json?{q}"))["value"])
        except (ValueError, KeyError, TypeError):
            time.sleep(8 * (i + 1))
    raise SystemExit("USGS elevation service isn't answering, so the terrain can't be checked. Try again later.")


# ---------- map data ----------
_maps = {}


def overpass(bbox):
    """Runs, lifts and boundaries in a box. Snowbird and Alta share one, so keep the answer."""
    if bbox not in _maps:
        _maps[bbox] = _overpass(bbox)
    return _maps[bbox]


def _overpass(bbox):
    b = ",".join(map(str, bbox))
    q = (f'[out:json][timeout:120];way["landuse"="winter_sports"]({b});out geom tags;'
         f'relation["landuse"="winter_sports"]({b});out geom;'
         f'way["piste:type"="downhill"]({b});out geom tags;way["aerialway"]({b});out geom tags;')
    return json.loads(fetch("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode()))["elements"]


def nm(t):
    """English name first: Niseko's are in Japanese otherwise."""
    return t.get("name:en") or t.get("name", "")


def rings(parts):
    """A boundary drawn as a relation comes in pieces: join them end to end into closed outlines."""
    parts, out = [p[:] for p in parts], []
    while parts:
        ring = parts.pop(0)
        while ring[0] != ring[-1]:
            for i, p in enumerate(parts):
                if p[0] == ring[-1]:
                    ring += p[1:]
                    break
                if p[-1] == ring[-1]:
                    ring += p[::-1][1:]
                    break
            else:
                break
            parts.pop(i)
        out.append(ring)
    return out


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
    ours = [e for e in els if e.get("tags", {}).get("landuse") == "winter_sports"
            and m["resort"].lower() in (e["tags"].get("name", "") + " " + e["tags"].get("name:en", "")).lower()]
    bounds = [[(p["lat"], p["lon"]) for p in e["geometry"]] for e in ours if e["type"] == "way"]
    for e in ours:
        if e["type"] == "relation":
            bounds += rings([[(p["lat"], p["lon"]) for p in mb["geometry"]] for mb in e["members"] if mb.get("role") == "outer" and "geometry" in mb])
    if not bounds:
        raise SystemExit(f"{mid}: no resort boundary named {m['resort']!r} in OpenStreetMap")
    inres = lambda pts: any(inside(pts[len(pts) // 2], b) for b in bounds)
    lifts = []
    for e in els:
        t = e.get("tags", {})
        if "aerialway" in t and t["aerialway"] not in ("station", "pylon", "zip_line", "goods") and "geometry" in e:
            ends = [(e["geometry"][0]["lat"], e["geometry"][0]["lon"]), (e["geometry"][-1]["lat"], e["geometry"][-1]["lon"])]
            if inres(ends) and ends[0] != ends[1]:      # a closed outline is a station building
                top = max(ends, key=lambda p: terrain.metres(*p))
                lifts.append((nm(t) or t["aerialway"].replace("_", " "), top, terrain.metres(*top) * FT, min(ends, key=lambda p: terrain.metres(*p))))
    runs, rest = [], []      # rest: cat tracks, traverses and flats, drawn on the map only
    for e in els:
        t = e.get("tags", {})
        if t.get("piste:type") != "downhill" or "geometry" not in e:
            continue
        line = [(p["lat"], p["lon"]) for p in e["geometry"]]
        if not inres(line):
            continue
        way = {"name": nm(t), "line": line, "closed": line[0] == line[-1], "level": t.get("piste:difficulty", "")}
        pts = within(line) if line[0] == line[-1] and len(line) > 3 else along(line)
        s = [terrain.slope(*p) for p in pts]
        steep = [x[1] for x in s]
        face, spread = circ_mean([x[0] for x in s], [math.sin(math.radians(x[1])) for x in s])
        hi_pt = pts[max(range(len(s)), key=lambda i: s[i][2])]
        lo_pt = pts[min(range(len(s)), key=lambda i: s[i][2])]
        # a bowl or glade drawn as an outline counts by its top-to-bottom distance, like a run
        length = metres_between(hi_pt, lo_pt) if line[0] == line[-1] else len(pts) * STEP
        # a run whose line heads across the fall line (more than 55° off it) is a traverse
        if line[0] != line[-1] and lo_pt != hi_pt:
            dy, dx = lo_pt[0] - hi_pt[0], (lo_pt[1] - hi_pt[1]) * math.cos(math.radians(lo_pt[0]))
            if abs((math.degrees(math.atan2(dx, dy)) - face + 540) % 360 - 180) > 55:
                rest.append(way)
                continue
        if NOT_A_SLOPE.search(nm(t)) or ("leave_out" in m and re.search(m["leave_out"], nm(t), re.I)):
            rest.append(way)
            continue
        runs.append({**way, "face": face, "hi_pt": hi_pt, "lo_pt": lo_pt, "spread": spread, "steep": median(steep),
                     "elev": sum(x[2] for x in s) / len(s) * FT, "top": max(x[2] for x in s) * FT,
                     "bottom": min(x[2] for x in s) * FT, "len": length, "pts": pts})
    # cat tracks and traverses are nearly flat or cross the slope: leave them out of the areas
    keep = lambda r: r["steep"] >= 8 and r["spread"] >= .35
    rest += [r for r in runs if not keep(r)]
    return [r for r in runs if keep(r)], lifts, rest


def ridden(run, lifts):
    """The lift that gets you to a run: the nearest lift top, where every metre you'd have to climb from
    it counts as three metres of distance. None if the run is a long hike from every lift."""
    def effort(l):
        return metres_between(l[1], run["hi_pt"]) + 3 * max(0, run["top"] - l[2] - 100) / FT
    best = min(lifts, key=effort)
    return best[0] if effort(best) <= 1500 else None


def zone_of(mid, run, lift):
    for zn in ZONES[mid]:
        if "runs" in zn and re.search(zn["runs"], run["name"], re.I):
            return zn
        if "ends" in zn:
            s, w, n, e = zn["ends"]
            if s <= run["lo_pt"][0] <= n and w <= run["lo_pt"][1] <= e:
                return zn
    return next((zn for zn in ZONES[mid] if lift in zn.get("lifts", [])), None)


def run_facts(pieces):
    """[direction, height in feet, steepness] of one named run, which may be drawn in several pieces."""
    w = [r["len"] for r in pieces]
    mean = lambda k: sum(r[k] * x for r, x in zip(pieces, w)) / sum(w)
    return [round(circ_mean([r["face"] for r in pieces], w)[0]) % 360, int(round(mean("elev"), -1)), round(mean("steep"))]


def group(mid, runs, lifts):
    """Zone + the way it faces (to the nearest 45 degrees) = one area, with a few run names to find it by."""
    zones, lost = {}, set()
    for r in runs:
        r["lift"] = ridden(r, lifts)
        if r["lift"] is None:
            continue
        zn = zone_of(mid, r, r["lift"])
        if zn is None:
            lost.add(r["lift"])
            continue
        zones.setdefault(zn["name"], {}).setdefault(round(r["face"] / 45) % 8, []).append(r)
    if lost:
        print("  WARNING, lifts in no zone:", ", ".join(sorted(lost)))
    total = lambda rs: sum(r["len"] for r in rs)
    areas = []
    for zn in ZONES[mid]:
        sides = zones.get(zn["name"], {})
        whole = sum(total(rs) for rs in sides.values())
        # a run drawn in pieces can face two ways: name it only on the side that has most of it
        home = {}
        for o, rs in sides.items():
            for r in rs:
                at = home.setdefault(r["name"].lower(), {})
                at[o] = at.get(o, 0) + r["len"]
        for o, rs in sorted(sides.items(), key=lambda kv: -total(kv[1])):
            named, size, parts = {}, {}, {}
            for r in rs:
                k = r["name"].lower()
                if k and max(home[k], key=home[k].get) == o:
                    named.setdefault(k, r["name"]); size[k] = size.get(k, 0) + r["len"]; parts.setdefault(k, []).append(r)
            # too small, or only one named run to find it by (unless that's all the zone has)
            if total(rs) < MIN_SHARE * whole or not named or (len(named) < 2 and total(rs) < .5 * whole):
                continue
            for r in rs:
                r["area"] = len(areas)
            w = [r["len"] for r in rs]
            by_lift = {}
            for r in rs:
                by_lift[r["lift"]] = by_lift.get(r["lift"], 0) + r["len"]
            allowed = {k: v for k, v in by_lift.items() if k in zn.get("lifts", []) and k not in zn.get("links", [])} or by_lift
            lift = zn.get("ride") or max(allowed, key=allowed.get)
            keys = sorted(named, key=lambda k: ("woods" in k or "glade" in k, -size[k]))[:10]
            areas.append({"zone": zn["name"], "name": f"{zn['name']}, {DIRS[o]}-facing",
                          "face": round(circ_mean([r["face"] for r in rs], w)[0]) % 360,
                          "elev": round(sum(r["elev"] * x for r, x in zip(rs, w)) / sum(w), -1),
                          "steep": round(median([r["steep"] for r in rs])),
                          "lift": lift, "lift_top": round(max(l[2] for l in lifts if l[0] == lift)), "share": total(rs) / whole,
                          "runs": [named[k] for k in keys], "facts": [run_facts(parts[k]) for k in keys]})
    return areas


def thin(line, tol):
    """Drop points that sit within tol metres of a straight line (Douglas-Peucker)."""
    if len(line) < 3:
        return line
    a, b = line[0], line[-1]
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    off = [abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / L if L else math.hypot(p[0] - a[0], p[1] - a[1])
           for p in line[1:-1]]
    i = max(range(len(off)), key=off.__getitem__)
    return [a, b] if off[i] <= tol else thin(line[:i + 2], tol)[:-1] + thin(line[i + 1:], tol)


def write_map(mid, terrain, runs, lifts, rest):
    """maps/<id>.json: a height grid, then runs and lifts in units of 2 metres from its south-west corner."""
    every = [p for r in runs for p in r["line"]] + [p for l in lifts for p in (l[1], l[3])]
    pad = 220 / 111320
    s, n = min(p[0] for p in every) - pad, max(p[0] for p in every) + pad
    kx = 111320 * math.cos(math.radians((s + n) / 2))
    w, e = min(p[1] for p in every) - 220 / kx, max(p[1] for p in every) + 220 / kx
    wide, high = (e - w) * kx, (n - s) * 111320
    cell = max(24, max(wide, high) / 190)
    nx, ny = int(wide / cell) + 1, int(high / cell) + 1
    z = [terrain.metres(s + j * cell / 111320, w + i * cell / kx) for j in range(ny) for i in range(nx)]
    z0 = min(z)
    # the country around it, coarser, so the mountain doesn't stop at the last run
    reach = math.hypot(wide, high) * 1.15
    step = (max(wide, high) + 2 * reach) / 120
    fx, fy = int((wide + 2 * reach) / step) + 1, int((high + 2 * reach) / step) + 1
    left, low = ((nx - 1) * cell - (fx - 1) * step) / 2, ((ny - 1) * cell - (fy - 1) * step) / 2
    wider = Terrain(11)
    f = [wider.metres(s + (low + j * step) / 111320, w + (left + i * step) / kx) for j in range(fy) for i in range(fx)]
    f0 = min(f)
    pack = lambda v, base: base64.b64encode(b"".join(struct.pack("<H", round((q - base) * 10)) for q in v)).decode()
    xy = lambda p: ((p[1] - w) * kx, (p[0] - s) * 111320)
    flat = lambda pts: [round(v / 2) for p in pts for v in p]
    way = lambda r: [r["name"], r.get("area", -1), r["level"], int(r["closed"]), flat(thin([xy(p) for p in r["line"]], 5))]
    inside_box = lambda r: all(s < p[0] < n and w < p[1] < e for p in r["line"])
    os.makedirs("maps", exist_ok=True)
    json.dump({"nx": nx, "ny": ny, "cell": round(cell, 3), "z0": round(z0, 1),
               "z": pack(z, z0),
               "far": {"nx": fx, "ny": fy, "cell": round(step, 3), "z0": round(f0 - z0, 1), "z": pack(f, f0)},
               "runs": [way(r) for r in runs] + [way(r) for r in rest if inside_box(r)],
               "lifts": [[l[0], flat([xy(l[3]), xy(l[1])])] for l in lifts]},
              open(f"maps/{mid}.json", "w"), separators=(",", ":"))


def check(mid, terrain):
    """The tiles must match USGS's own elevation service at a point on the mountain."""
    lat, lon, _ = MOUNTAINS[mid]["summit"]
    if not MOUNTAINS[mid].get("usgs", True):
        print(f"  terrain: {terrain.metres(lat, lon) * FT:,.0f} ft at the summit (not checked, outside the US)")
        return
    tile, usgs = terrain.metres(lat, lon) * FT, usgs_feet(lat, lon)
    print(f"  terrain check: tiles {tile:,.0f} ft, USGS service {usgs:,.0f} ft")
    if abs(tile - usgs) > 30:
        raise SystemExit(f"{mid}: elevation tiles and USGS disagree by {abs(tile - usgs):.0f} ft, stopping")


if __name__ == "__main__":
    terrain, out = Terrain(), {}
    for mid in sys.argv[1:] or MOUNTAINS:
        print(mid, MOUNTAINS[mid]["resort"])
        check(mid, terrain)
        runs, lifts, rest = measure(mid, terrain)
        areas = group(mid, runs, lifts)
        write_map(mid, terrain, runs, lifts, rest)
        print(f"  {len(runs)} runs, {len(lifts)} lifts -> {len(areas)} areas in {len({a['zone'] for a in areas})} zones")
        for a in areas:
            print(f"    {a['name']:52} {a['share']:4.0%} {a['face']:3} deg, {a['elev']:6,.0f} ft, {a['steep']:2} deg steep, "
                  f"{a['lift']}: {', '.join(a['runs'])}")
        out[mid] = [[a["name"], a["face"], int(a["elev"]), a["steep"], a["lift"], a["runs"], a["zone"], a["facts"], a["lift_top"]] for a in areas]
        time.sleep(2)
    try:
        old = json.loads(open("zones.js").read().split("=", 1)[1].rstrip(";\n"))
    except FileNotFoundError:
        old = {}
    old.update(out)
    open("zones.js", "w").write("// made by zones.py from OpenStreetMap runs and USGS terrain\nwindow.ZONES="
                                + json.dumps(old) + ";\n")
    print("wrote zones.js")
