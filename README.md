# Snowsol

Code only, no AI. `update.py` pulls National Weather Service forecasts and SNOTEL station
readings and writes `data.js`, which `index.html` loads. Loon, Killington, Jay Peak and Sunday River have no SNOTEL
station, so their past days come from the nearest USDA soil-climate station or the saved morning forecasts. Niseko is
outside the Weather Service's area: its forecast and past days come from Open-Meteo's weather models (free, no key).
If one mountain's feeds fail or its station hasn't reported yet, the others still update and that mountain keeps its last data. Without `data.js` the page shows
the saved Dec 16-18 snapshot.

1. Put these files in a new GitHub repository (keep the `.github` folder).
2. In the repository's Actions tab, run "Morning weather update" once and check that it passes.
3. Connect the repository to Vercel (or turn on GitHub Pages) to host `index.html`.

After that it runs through every morning, asked for hourly because GitHub starts runs late and skips some. Each mountain goes by its own
time zone. The Weather Service drops hours that have passed, so the day's earlier hours are kept in `history.json` (`remember` in `update.py`).
The page shows when each mountain was last updated. To try it on your own computer: `python3 update.py`,
then open `index.html`.

New snow uses SNOTEL water gain times a temperature-based ratio (8 to 18), never less than the depth rise.
Past temperatures are read between stations at different heights (`HEIGHTS` in `update.py`), and only past the last station does a fixed rate per 1,000 ft apply (below).
Jackson Hole, Snowbird, Alta, Park City, Mammoth and Palisades use weather stations on the mountain itself for that, and for yesterday's wind
(`OWN` and `WIND`, from the Weather Service's public feed). When too few of them report, `HEIGHTS` and the forecast's wind take over.
Forecast temperatures work the same way, from two forecast points per mountain (`FOOT` is the lower one).
A station's snow counts as rain in lower areas averaging above 35 that day, and its rain as snow in higher areas averaging 31 or less.
New snow on forecast days is read between the two forecast points, and stays the same past the last one. Measured days have one
amount, spread by height the way that morning's forecast had it (`shares` in `update.py`, from the day after a forecast is saved). Warm lower sides
still count it as rain. Above the highest station in the West it gets 4.5 degrees colder per 1,000 ft in ski hours and 1 for the night's low;
everywhere else past the last reading, 3.5. Snow soaks up more sun as it ages, along a two-week curve from measured sunlight.
In the shade under a clear sky the snow's surface counts as up to 6 degrees colder than the air, so shaded sides crust over less often (an estimate).
On a clear night snow counts as about 6 degrees colder than the air, and a refrozen crust needs time above 32 to melt (both estimates).
Rain is flagged from SNOTEL (water gain, above freezing, no depth rise) and from the NWS hourly weather type;
the page turns it into an ice crust on later days and wet snow during the day.

Suggested runs are scored like areas, from each run's own direction, height and steepness (`runRate` in `index.html`; the weights are rough choices).
A lift is flagged when the forecast at its top reaches 40 mph gusts or 30 mph steady. "More snow likely" marks upper sides facing
away from a wind of 10 mph or more while it snows. Neither is measured, and resorts set their own wind limits.

Ski areas come from `zones.py`, run by hand when you want to refresh them (`python3 zones.py`, or
`python3 zones.py lo` for one mountain). It sorts OpenStreetMap runs into zones (the short list at the top of the
script), splits each zone by the way its slopes face, and measures direction, steepness and height
from USGS terrain, checked against USGS's own elevation
service. It writes `zones.js` and `maps/`.

Tested against the live Weather Service and SNOTEL feeds on Dec 18, 2026.

`terrain.js` and `scene.js` draw the real mountain on the Mountain tab from `maps/`: USGS terrain with OpenStreetMap runs and lifts, plus a coarser grid of the country around it.
The ground is colored by sun and shade, one color per side to match its card (shadows cast by other peaks are not counted), the chosen side's runs by their snow.
The Simple button, or a browser without WebGL, shows a simple cone that only shows directions.

`snow.js` draws the snowpack on the Snow tab from each day's snowfall. It shows snow as it landed, not real depth.

The snow log (`openLog` in `index.html`) saves what a skier found next to what the app said for that run and hour. It stays in the browser
(`localStorage`, key `log`) and can be shared as a CSV file.

Past new snow at Jackson Hole is measured at the resort, at four heights, from the Bridger-Teton Avalanche Center's public tables (`BOARD` in
`update.py`, credited on the page). `update.py` asks only for mornings it doesn't have. This morning's report, and any
the tables skip, come from the center's preliminary 24-hour summary (`SHEET`), and the snow station covers the rest. That report runs to 5 am, so
today's own snow is counted from there (`since`). Remove `jh` from `BOARD` to stop using them.

Past new snow at Alta and Snowbird is measured by hand at Alta's official Weather Service station, from the public climate database ACIS (`HAND`).
Readings run 6 pm to 6 pm, so the latest evening is added from the snow station (`evening`) until the next reading covers it. Without a reading the
snow station is used, as before.

At Breckenridge, Copper, Arapahoe Basin, Winter Park and Park City past snow is the middle of three to five snow stations (`SNOW`). At Loon,
Killington, Sunday River and Jay Peak it's the middle of the hand readings within 23 miles (30 at Sunday River) at 1,000 to 2,800 ft, times 1.3 (`HILLS`), when
three or more reported. Without them the soil-climate station or the saved forecast is used.

Days whose snow didn't come from the mountain's usual source are listed in `backup` in `data.js`, and the page marks them.

`style.css` holds the look: deep blue fade, round type, gold for sun and blue for shade.

After changing `style.css`, `maps/`, `terrain.js`, `scene.js`, `snow.js` or `zones.js`, run `python3 stamp.py` before publishing. It updates
the version numbers in `index.html` so visitors get the new files right away.
