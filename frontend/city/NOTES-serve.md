# NOTES-serve

Purpose: how her server serves The City as her home screen. Owner: the owner. Version 1.3.0, 2026-11-26 (1.3.0, 2026-11-26: out-of-date lines brought true; 1.2.0: the old page removed, The City owns every file it uses; 1.1.0: the page lives in her app, with her content policy; 1.0.0: first version).

## What is served

- `/city`, `/city/`, `/city/home` redirect to `/city/home/` (the slash matters: City links its clips as `../assets/`).
- `/city/home/<file>` comes from frontend\city\home (integration, 2026-11-15): index.html, city.css, web-address.js, template.js, app.js and the app-*.js files split from it, her-cards.css and the other her-cards-*.css sheets (one per card job, loaded in order), her-seams.js, boot.js, tracks.js, tracks-4k.js. Her scripts (three.min.js, graph-nodes.js, the cards-*.js files and the rest) are in `home\parts\`, `home\parts\vendor\` and `home\logos\`, served at `/city/home/parts/...` and `/city/home/logos/...`.
- `/city/assets/<file>` comes from the clips folder, the one setting `HOME_MEDIA_DIR` in settings.py (the folder named by `home_media_live_dir` in the settings file, else `home-media` in the install folder), with byte ranges (seek and loop work).
- The page gets her content policy (routes\security.py). It has no inline script.
- There is no `/static/` any more: every `/static/...` address answers Not found.
- `/city/bridge/bridge-*.js` comes from frontend\city, bridge scripts only. Notes and backup stay hidden.
- `/` sends the browser to `/city/home/` (routes\pages.py). The old page is gone.

## Where

- New file: %USERPROFILE%\projects\khadijah\routes\city.py. The page folder is `CITY_HOME_DIR` (frontend\city\home). The clips folder is the one setting `HOME_MEDIA_DIR` in settings.py.
- %USERPROFILE%\projects\khadijah\app.py, two lines: `city,` (import) and `app.include_router(city.router)`.

## For the integrator

- Done: frontend\city\home\index.html loads the bridges from `../bridge/`, and boot.js attaches them.
- If the City folder is missing, `/city/...` returns 404 and her server still starts.

## Test

C:\Users\<you>\projects\khadijah\tests\test_city_route.py. Its checks include the content policy on the page, the real page and a range request on a real 4K clip.
