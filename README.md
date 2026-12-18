# Ski Day

Code only, no AI. `update.py` pulls National Weather Service forecasts and SNOTEL station
readings (Loon has no SNOTEL station, so its past days are the saved morning forecasts) and writes `data.js`, which `index.html` loads. Without `data.js` the page shows
the saved Dec 16-18 snapshot.

1. Put these files in a new GitHub repository (keep the `.github` folder).
2. In the repository's Actions tab, run "Morning weather update" once and check that it passes.
3. Connect the repository to Vercel (or turn on GitHub Pages) to host `index.html`.

After that it runs every morning. To try it on your own computer: `python3 update.py`,
then open `index.html`.

Tested against the live Weather Service and SNOTEL feeds on Dec 18, 2026.
