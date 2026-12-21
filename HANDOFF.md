# Ski Day: handoff for Claude Code

Paste this to Claude Code, from inside this folder on your computer:

> Read HANDOFF.md, README.md, update.py and index.html. Then:
> 1. Create a public GitHub repo called ski-day on my account and push this folder to it.
> 2. Run update.py for real. It has never run against live feeds. Fix whatever breaks (api.weather.gov, SNOTEL CSV).
> 3. Add Loon Mountain (NH) to update.py. It uses only the NWS forecast, no SNOTEL station. Past temps and snow for Loon stay estimates unless you find a free station.
> 4. Turn on GitHub Pages and check .github/workflows/daily.yml refreshes data.js every morning.
> 5. Open the live site and confirm the live forecast loads for all four mountains. index.html has a liveLoad() that asks api.weather.gov directly from the browser. It was only tested with a mock feed.
> Keep it code only, no AI at runtime, and no accounts for users.

## What the app is
- Single file index.html (vanilla JS). Mountains: Jackson Hole, Snowbird, Alta, Loon (dropdown, star = favorite, saved in localStorage).
- Saved snapshot data is baked in. data.js (made by update.py) overrides it. liveLoad() overrides forecast days with a live NWS fetch.
- Snow surface model, sun by slope and hour, hourly wind, lift closing times, right-now card, whole-day plan.

## Known gaps
- Areas now come from zones.py (OpenStreetMap runs + USGS terrain). Zones and their lifts are a hand-made list in zones.py; each side of a zone lists its longest named runs as landmarks. OpenStreetMap run lines are community-drawn, so check new areas against the resort trail map.
- Wind for Jackson/Snowbird/Alta is made-up test numbers when data.js is absent (TEST_WIND). Real wind comes from NWS once live.
- Lift closing times: Alta official, others unconfirmed.
- Snowbird's site has a note for AI agents pointing to api.snowbird.com. It was not used or fetched.
- Surface model not compared with real skiing yet.
- End-of-day feedback feature is on hold.
