# Fall Line

Code only, no AI. `update.py` pulls National Weather Service forecasts and SNOTEL station
readings (Loon has no SNOTEL station, so its past days come from the USDA Hubbard Brook station, 1,480 ft and 8 miles away, or the saved morning forecasts when it is down) and writes `data.js`, which `index.html` loads. Without `data.js` the page shows
the saved Dec 16-18 snapshot.

1. Put these files in a new GitHub repository (keep the `.github` folder).
2. In the repository's Actions tab, run "Morning weather update" once and check that it passes.
3. Connect the repository to Vercel (or turn on GitHub Pages) to host `index.html`.

After that it runs every morning. To try it on your own computer: `python3 update.py`,
then open `index.html`.

New snow uses SNOTEL water gain times a temperature-based ratio (8 to 18), never less than the depth rise.
Past temperatures are read between stations at different heights (`HEIGHTS` in `update.py`), and only past the last station does the 3.5 degrees per 1,000 ft rule apply.
Forecast temperatures work the same way, from two forecast points per mountain (`FOOT` is the lower one).
A station's snow counts as rain in lower areas averaging above 35 that day, and its rain as snow in higher areas averaging 31 or less.
On a clear night snow counts as about 6 degrees colder than the air, and a refrozen crust needs time above 32 to melt (both estimates).
Rain is flagged from SNOTEL (water gain, above freezing, no depth rise) and from the NWS hourly weather type;
the page turns it into an ice crust on later days and wet snow during the day.

Ski areas come from `zones.py`, run by hand when you want to refresh them (`python3 zones.py`, or
`python3 zones.py lo` for one mountain). It sorts OpenStreetMap runs into zones (the short list at the top of the
script), splits each zone by the way its slopes face, and measures direction, steepness and height
from USGS terrain, checked against USGS's own elevation
service. It writes `zones.js`.

Tested against the live Weather Service and SNOTEL feeds on Dec 18, 2026.

`scene.js` draws the 3D mountain on the Mountain tab. It shows which way slopes face, not where runs are.

`snow.js` draws the snowpack on the Snow tab from each day's snowfall. It shows snow as it landed, not real depth.

`style.css` holds the look: deep blue fade, round type, gold for sun and blue for shade.

After changing `style.css`, `scene.js`, `snow.js` or `zones.js`, run `python3 stamp.py` before publishing. It updates
the version numbers in `index.html` so visitors get the new files right away.
