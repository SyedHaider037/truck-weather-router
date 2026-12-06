# Architecture

One Django project serves both the JSON API and the built React app. A search makes a few routing calls and one
weather call, then does all the risk work on the server. The browser gets one response that already holds the
48-hour heatmap, so the slider needs no further requests.

## Layout

```
config/            Django settings (from environment), urls, wsgi
trips/             the only Django app (no models, no database use)
  places.py        text -> point: "lat,lng", then local "City, ST" table, then ORS geocoder
  routing.py       ORS driving-hgv client: direct route, native alternatives or via routes; OSRM demo fallback
  geo.py           haversine miles, polyline decode, route sampling, perpendicular via points, route overlap
  checkpoints.py   checkpoints every 10/25/50 mi, stretch miles, ETAs
  weather.py       corridor grid cells (the weather points), one batched Open-Meteo POST, 30-minute cache
  risk.py          the risk table and load rules: (wind, rain, snow, load) -> level 0-4
  recommend.py     per-route totals and the ranking
  heatmap.py       the level of each corridor cell per hour 0-48
  search.py        joins the parts into one response
  views.py         POST /api/search/: validation, a limit of 6 searches a minute per visitor, error mapping
  api_errors.py    DRF errors in the same error shape
data/us_places.csv Census towns for local "City, ST" lookup (reused from the fuel project)
frontend/          Vite + React + react-leaflet; `npm run build` writes frontend/dist
```

## Data flow of one search

1. `views` checks the body: origin, destination, departure (ISO with offset, converted to UTC), load_lb and
   interval_miles. The forecast ends at today 00:00 UTC + 16 days - 1 h. A departure more than 15 min in the past,
   or one whose departure + 48 h runs past that end, is rejected before any API call.
2. `places` resolves both ends (no call for "City, ST" or "lat,lng").
3. `routing` gets the candidate routes:
   - Straight-line distance <= 100 km: one ORS call with `alternative_routes` (target_count 3, weight_factor 1.4).
     If ORS answers 2004 (its approximate distance is over 100 km), or the direct route it returns is over 100 km
     by road, use the via method instead. The straight-line check only saves a call on long trips: the rule is
     still "direct route <= 100 km".
   - Otherwise (the via method): first the direct route, then via routes left and right of the straight line. A
     via point sits on the perpendicular through a point of the straight line, off it by a share of the direct
     route length. Each side tries, in order: the midpoint at 10 %, 5 %, 15 % and 20 %, then the points 40 % and
     60 % of the way at 10 %. A side that has a route waits until the other side has used its tries; after that
     it may give a second route ("Via south 2"). At most 8 ORS calls per search, the direct call included.
     Distances are measured in a local flat projection, so "perpendicular" holds on the ground. The via point uses
     a 25 km snapping radius and the two ends use 5 km.
   - A via route is kept only if it is at most 1.4x the direct length, at most 5 % of it lies within 1 km of its
     own road 2+ miles away (a via point that snapped to a dead end, so the route drives out and back), and at
     most 90 % of its 100 sampled points lie within 1 km of a kept route. Native alternatives get the same length
     and overlap filters. Survivors keep their order (Direct first).
   - Labels: Direct, then Via north / Via south (Via east / Via west when the trip runs mostly north-south). Native
     alternatives are labelled Alternative 1 / 2.
   - Fallback: no ORS key, a timeout, a 5xx or a 429 on the direct call means the OSRM demo (car profile,
     `alternatives=3`) supplies all routes, and `route_provider` = `osrm-demo`. A failed via call only drops that
     candidate.
4. Departure + longest drive time must also end inside the forecast; otherwise `DEPARTURE_OUT_OF_RANGE`.
5. `checkpoints` places points at mile 0, at every interval strictly below the total minus 0.05 mi (so there is no
   zero-mile duplicate), and at the destination. Each owns the stretch from halfway back to halfway forward.
   ETA = departure + duration x (mile / total miles).
6. `weather` picks the weather points: the grid cells crossed by any route (routes sampled every mile). A cell is
   named by its centre, `round(lat / step) * step`, and drawn `step` wide around it. The grid step is the finest of
   0.1°, 0.25°, 0.5° and 1.0° that keeps the cell count within the cap (250). Each checkpoint takes its weather
   from the cell it lies in, so these corridor cells are the only weather points, and also the heatmap cells.
7. `weather` takes cells from the cache where it can and sends ONE Open-Meteo POST for the rest:
   `hourly=wind_speed_10m,rain,showers,snowfall`, `wind_speed_unit=mph`, `precipitation_unit=inch`,
   `timezone=GMT`, `start_hour` = departure rounded down to the hour, `end_hour` = the later of the latest
   arrival and departure hour + 48 h, rounded up. Rain rate = `rain` + `showers`.
8. `risk` rates each checkpoint at the forecast hour nearest its ETA, and `heatmap` rates each cell for hours 0-48
   from the departure hour, both at the user's load.
9. `recommend` totals each route (stretch miles per level, mile-weighted average risk). It ranks by No Travel
   miles, Severe miles, High miles (miles compared at 0.1 mi), average risk (at 0.01) and drive time. Rank 1 is
   recommended.

## API

`POST /api/search/`

```json
{
  "origin": "Dallas, TX",
  "destination": "Houston, TX",
  "departure": "2026-12-08T06:00:00-06:00",
  "load_lb": 36000,
  "interval_miles": 25
}
```

`200 OK` (shortened: one route, one checkpoint, one heatmap cell)

```json
{
  "summary": {
    "recommended_route_id": "direct",
    "route_count": 3,
    "notices": [],
    "route_provider": "openrouteservice"
  },
  "routes": [
    {
      "id": "direct",
      "label": "Direct",
      "rank": 1,
      "distance_miles": 239.4,
      "duration_hours": 4.6,
      "arrival_utc": "2026-12-08T16:36:00Z",
      "miles_by_level": {"low": 214.4, "moderate": 12.5, "high": 12.5, "severe": 0.0, "no_travel": 0.0},
      "average_risk": 0.16,
      "geometry": "encoded polyline, precision 5",
      "checkpoints": [
        {"mile": 25.0, "lat": 32.4651, "lng": -96.6312, "stretch_miles": 25.0,
         "eta_utc": "2026-12-08T12:29:00Z", "forecast_hour_utc": "2026-12-08T12:00:00Z",
         "wind_mph": 18.2, "rain_in_hr": 0.0, "snow_in_hr": 0.0, "level": 0}
      ]
    }
  ],
  "heatmap": {
    "grid_step_deg": 0.1,
    "start_hour_utc": "2026-12-08T12:00:00Z",
    "cells": [[32.5, -96.6]],
    "levels": ["0000000000000000000011100000000000000000000000000"]
  }
}
```

- `level` is 0 Low, 1 Moderate, 2 High, 3 Severe, 4 No Travel.
- `heatmap.levels[i]` has 49 digits, one per hour 0-48, for `cells[i]`. A cell is its centre, drawn
  `grid_step_deg` wide around it.
- `notices` holds plain sentences, e.g. "Only 2 distinct routes found.", "Fallback router: car route, may have fewer
  than 3 routes.", "The recommended route still has No Travel miles."

Errors use the shape `{"error": {"code": "...", "message": "..."}}`.

| HTTP | code | When |
|---|---|---|
| 400 | INVALID_REQUEST | missing or bad field, bad JSON, same origin and destination |
| 422 | LOCATION_NOT_FOUND | a place cannot be found in the USA |
| 422 | NO_ROUTE | no truck route between the points |
| 422 | DEPARTURE_OUT_OF_RANGE | departure in the past, or departure + 48 h (or the trip) runs past the forecast |
| 502 | UPSTREAM_ERROR | routing or weather service failed |
| 429 | RATE_LIMITED | more than 6 searches a minute from one visitor (`Retry-After`) |
| 503 | WEATHER_BUSY | Open-Meteo minute, hour or day limit hit; the message says which (`Retry-After: 60`) |
| 503 | GEOCODER_UNAVAILABLE | no ORS key and the text is not "City, ST" or "lat,lng" |
| 504 | UPSTREAM_TIMEOUT | routing or weather timed out |
| 500 | INTERNAL_ERROR | anything unexpected (logged) |

## Responses

GZipMiddleware compresses the JSON when the browser accepts it: Chicago to Dallas at a 10-mile interval goes from
152 KB to 67 KB.

## Caching

Django's local-memory cache. It is per process, so the hosting plan runs gunicorn with 1 worker and threads,
letting every request share it. It is lost on restart.

| What | Key | Time |
|---|---|---|
| Geocode | normalized text | 24 h |
| Route set | rounded ends (4 decimals) | 24 h (OSRM results 10 min) |
| Weather | grid step + cell; the value is its hourly series | 30 min; a hit only if the series covers the hours needed |

Failures are never cached.

## Call budget

Measured free limits: ORS directions 2,000/day (live `X-Ratelimit-Limit` header) and 40/min (ORS plans page); ORS
geocode 3,000/day (live header; minute limit not published); Open-Meteo 600/min, 5,000/h and 10,000/day per IP,
at most 1,000 locations per request, and GET URLs over ~8 KB are refused (414), so we POST. A test showed **each
location counts as one call**: one 1,000-point request made the next request fail with 429.

| Per search | ORS geocode | ORS directions | Open-Meteo points (= calls) |
|---|---|---|---|
| Short (<= 100 km) | 0-2 | 1 (up to 8 if ORS refuses alternatives) | ~30-80 |
| Medium (Dallas-Houston) | 0-2 | 3-8 (measured 4) | ~120-180 |
| Worst (New York-Los Angeles, 10 mi) | 0-2 | 8 (the cap) | uncapped ~1,000+, capped 250 |

The uncapped worst case is too big: 3 routes x ~300 checkpoints at 10 mi is about 900 points before the corridor. A
single search would hit Open-Meteo's 1,000-location limit and use more than the 600/min limit, and 10,000/day
would allow about 9 such searches. **Cap: 250 weather points per search** (the adaptive grid above). That is 2
worst-case searches a minute and about 40 a day before the cache helps. ORS: 40/min is 5 worst-case (8-call) searches a
minute and 2,000/day is 250 a day; most searches use 3-5 calls, and repeated ends cost none (24 h route cache).
One visitor at the 6-a-minute limit with 6 new worst-case trips could ask 48 calls in a minute; ORS then answers
429, which drops those via candidates (or, on the direct call, switches that search to the OSRM fallback).

## Serving React from Django (prepared for hosting, not deployed)

- `npm run build` builds with `base: "/static/"` into `frontend/dist` (the dev server stays at `/`).
  `STATICFILES_DIRS` includes `frontend/dist` once it exists, `collectstatic` copies it to `staticfiles/`, and
  WhiteNoise serves `/static/` from there (gzipped copies made at collect time).
- `GET /` returns `frontend/dist/index.html` (`config/views.py`; 404 with a hint if the frontend is not built).
  `/api/...` is the API.
- Local development: `npm run dev` with a Vite proxy from `/api` to `127.0.0.1:8000`.
- Render (one web service, no Docker): build `pip install -r requirements.txt && npm ci --prefix frontend &&
  npm run build --prefix frontend && python manage.py collectstatic --noinput`; start
  `gunicorn config.wsgi --workers 1 --threads 4 --bind 0.0.0.0:$PORT`. Render's native Python runtime includes
  Node; check the build log on the first deploy.
- `ALLOWED_HOSTS` is `DJANGO_ALLOWED_HOSTS` plus `RENDER_EXTERNAL_HOSTNAME` (Render sets it to the app's
  `*.onrender.com` name). `DJANGO_DEBUG` is off unless set.
- Checked locally on Windows, where gunicorn cannot run (it needs `fcntl`): the same `config.wsgi` app under
  Python's WSGI server with `DJANGO_DEBUG=false` returned the index on `/`, the built JS gzipped, 404 for a
  missing asset and 400 for an unknown host.

## Frontend

| Component | Job |
|---|---|
| `App` | holds the search result, the selected route and the hour store; calls the API and shows errors |
| `SearchForm` | origin, destination, departure (`datetime-local`, sent as `toISOString()` of the chosen date, so daylight saving is right), load, interval |
| `Notices` | the API's notices; the No Travel warning in red |
| `RouteCards` | one card per route, best rank first: miles, drive time, arrival, a risk bar, miles by level, average risk, rank, Recommended badge; a click selects the route |
| `RouteMap` | react-leaflet map on a canvas renderer: route lines (recommended thicker, selected on top), checkpoint circle markers coloured by level with a popup, a legend |
| `HeatmapLayer` | one rectangle per corridor cell, created once per search in its own pane and canvas below the routes, `interactive: false`; it listens to the hour store and only changes fill colours |
| `HeatmapPanel` | the 0-48 h slider with the hour as a local date and time, and the colour legend; it owns the hour, so a move re-renders only this panel |
| `utils/` | API call and error text, polyline decode, level colours and names, time formatting, the hour store (unit tested with Vitest; lint is oxlint) |

**Heatmap drawing method:** canvas rectangles. The heatmap shows 5 risk levels in fixed cells, so blurred "heat"
plugins would smear the levels and add a dependency. With at most 250 cells on their own canvas (separate from the
routes and markers), a slider move is one `setStyle` per cell and a repaint of that canvas only. There are no new
DOM nodes and no React re-render of the map. The cells do not take clicks, so checkpoint popups still open.
The levels for all 49 hours arrive with the search, so nothing is fetched while the slider moves.

## Environment variables (names only)

Backend: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `ORS_API_KEY`, `ORS_TIMEOUT_SECONDS`.
Render: set `PYTHON_VERSION` and `NODE_VERSION`; Render itself sets `RENDER_EXTERNAL_HOSTNAME` and `PORT`. Frontend: none (same origin).

## Known limits

- ETAs assume nonstop driving at ORS truck speeds: no HOS breaks, traffic or weather slow-down.
- Routes over 100 km after the first are built with via points, not true alternatives. Fewer than 3 can survive.
- The OSRM fallback is a car route from a public demo server with no uptime promise.
- Weather resolution falls to 1.0° (~69 mi) on very long trips, because of the free quota. Checkpoints in the same
  cell share its weather.
- Open-Meteo hourly rain and snow are totals over the preceding hour, used as the in/hr rate.
- Wind is sustained 10 m speed; gusts are ignored.
- Open-Meteo's free API is for non-commercial use, and its limits are per IP, which may be shared on Render.
- Caches are per process and empty after a restart. Render's free plan sleeps when idle, so the first search can
  be slow.
