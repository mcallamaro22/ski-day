"""Run before publishing: python3 stamp.py
Puts a version number, made from each file's contents, on the style and script links in index.html,
so browsers fetch a changed file right away instead of using a saved copy. data.js is left out: it changes
every morning on its own and browsers keep it for 10 minutes at most."""
import glob, hashlib, re

page = open("index.html", encoding="utf-8").read()
for name in ("style.css", "zones.js", "skylines.js", "terrain.js", "scene.js", "snow.js", "radar.js"):
    version = hashlib.sha256(open(name, "rb").read()).hexdigest()[:8]
    page, n = re.subn(r'((?:src|href)=")' + re.escape(name) + r'(?:\?v=\w+)?"', rf'\g<1>{name}?v={version}"', page)
    if n != 1:
        raise SystemExit(f"expected one link to {name} in index.html, found {n}")
maps = hashlib.sha256(b"".join(open(f, "rb").read() for f in sorted(glob.glob("maps/*.json")))).hexdigest()[:8]
page, n = re.subn(r'window\.MAPV="\w*"', f'window.MAPV="{maps}"', page)
if n != 1:
    raise SystemExit("the MAPV line is missing from index.html")
open("index.html", "w", encoding="utf-8").write(page)
print("stamped")
