# Weather-Aware Truck Routing

Enter an origin, a destination, a departure time, the load weight and how often to check the weather. The app
finds up to 3 US truck routes. It checks the forecast at each point for the hour the truck will be there, rates
the risk for that load, and recommends the safest route. A map shows the routes, the checkpoints and a 0-48 hour
risk heatmap.

React + Django. Prepared for hosting on Render (see Deploy on Render), but not deployed: there is no live URL
yet. It runs locally (see Quick start).

![Chicago to Dallas: three routes, the selected Via west route with High, Severe and No Travel checkpoints, and the
heatmap at hour 7](docs/map.png)

## Features

- Up to 3 truck routes (OpenRouteService `driving-hgv`), labelled Direct, Via north/south/east/west or
  Alternative 1/2 (a second route on one side is "Via south 2").
- Checkpoints every 10, 25 or 50 miles. Each gets the forecast hour nearest its ETA: sustained wind, rain and
  snow, and a level from Low to No Travel for the given load.
- One card per route: miles, drive time, arrival, miles at each level, average risk, rank and a Recommended badge.
  A click on a card highlights that route on the map.
- Notices: fewer than 3 distinct routes, the backup router, and a warning when even the best route has No Travel
  miles.
- Map: each route in its own colour (the recommended one thicker), checkpoints coloured by level with a popup
  (mile, local ETA, wind, rain, snow, level), and a legend.
- Heatmap of the corridor around the routes, for every hour from 0 to 48 after departure. The slider shows the
  local date and time. Moving it makes no request and does not re-render the map: all 49 hours come with the
  search.
- Times are shown in the browser's time zone; the server works in UTC.

## Quick start

Needs Python 3.14 and Node 24 (the versions it was built and tested with).

```sh
# Backend, from the repo root
python -m venv .venv
.venv/Scripts/activate            # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # then fill it in, see below
python manage.py runserver        # http://127.0.0.1:8000

# Frontend, in a second terminal
cd frontend
npm ci
npm run dev                       # http://localhost:5173, forwards /api to Django
```

`.env` (names only; never commit the file):

| Name | Value |
|---|---|
| `DJANGO_SECRET_KEY` | any long random string (required when `DJANGO_DEBUG` is off) |
| `DJANGO_DEBUG` | `True` for local development |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` |
| `ORS_API_KEY` | a free [OpenRouteService](https://openrouteservice.org/dev/#/signup) key |
| `ORS_TIMEOUT_SECONDS` | `15` |

Without an ORS key, "City, ST" and "lat,lng" still work (they are looked up locally) and routes come from the
backup router. Other addresses need the key.

Checks (the same ones CI runs in `.github/workflows/ci.yml`):

```sh
ruff check . && python manage.py check && pytest -q
cd frontend && npm run lint && npm test && npm run build
```

## Deploy on Render

Prepared, not done: the code is ready for one Render web service, but no service exists yet and the live URL is
not added. In production Django serves the built React app: `GET /` is `frontend/dist/index.html` and WhiteNoise
serves its files under `/static/`.

- Build command:
  `pip install -r requirements.txt && npm ci --prefix frontend && npm run build --prefix frontend && python manage.py collectstatic --noinput`
- Start command: `gunicorn config.wsgi --workers 1 --threads 4 --bind 0.0.0.0:$PORT`
- Environment variables (names only): `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `ORS_API_KEY`,
  `ORS_TIMEOUT_SECONDS`, `PYTHON_VERSION`, `NODE_VERSION`. Leave `DJANGO_DEBUG` unset (off). Render sets
  `RENDER_EXTERNAL_HOSTNAME`, which is added to the allowed hosts, and `PORT`.

Notes:

- The free plan sleeps when idle, so the first request after a pause can take 30-60 seconds.
- Open-Meteo's free API is for non-commercial use only.
- The caches are per process (one gunicorn worker, so its 4 threads share them) and empty after a restart or sleep.
- gunicorn does not run on Windows. Locally the same `config.wsgi` app was checked with Python's WSGI server and
  `DJANGO_DEBUG=false`.

## How it works

1. **Places.** "lat,lng" is used as is. "City, ST" is looked up in a local table of US Census places
   (`data/us_places.csv`). Anything else goes to the ORS geocoder, limited to the USA.
2. **Routes.** Routes come from OpenRouteService (`driving-hgv`) normally, and from the public OSRM demo server
   (a car route) if ORS is down, rate-limited or not configured. The UI then says so.
   - Trips up to 100 km use ORS's own alternative routes.
   - Longer trips (ORS refuses alternatives there) use the direct route plus routes through via points left and
     right of the straight line: first off the midpoint at 10 % of the direct route length, then at 5 %, 15 % and
     20 %, then off the points 40 % and 60 % of the way. At most 8 routing calls per search.
   - A candidate is dropped if it is more than 1.4x the direct route, more than 90 % of it lies within 1 km of
     a kept route, or more than 5 % of it drives out to the via point and back the same way. Then the next via
     point is tried. A side with no usable road leaves its tries to the other side, which may give a second
     route ("Via south 2").
   - If fewer than 3 survive, the UI says "Only N distinct routes found."
3. **Checkpoints.** At mile 0, every interval, and the destination. Each one stands for the stretch from halfway
   back to halfway forward. ETA = departure + drive time × (mile / route length).
4. **Weather.** The corridor (every grid cell any route crosses) is fetched from Open-Meteo in one request per
   search, for the hours from departure to the later of the last arrival and departure + 48 h. Rain = `rain` +
   `showers`. Each checkpoint uses its cell at the forecast hour nearest its ETA.
5. **Risk.** Each checkpoint's level is the worst of wind, rain and snow (table below), raised by the load rules.
6. **Ranking.** Fewest No Travel miles, then Severe miles, then High miles, then the lowest mile-weighted average
   risk, then the shortest drive time. Any route with No Travel miles loses to any route without.
7. **Heatmap.** The same corridor cells, rated for each hour 0-48 from the departure hour at the given load.

### Risk table

| Level (value) | Sustained wind (mph) | Rain (in/hr) | Snow (in/hr) |
|---|---|---|---|
| Low (0) | under 25 | under 0.10 | under 0.5 |
| Moderate (1) | 25 to under 35 | 0.10 to under 0.25 | 0.5 to under 1.0 |
| High (2) | 35 to under 45 | 0.25 to under 0.50 | 1.0 to under 2.0 |
| Severe (3) | 45 to under 55 | 0.50 to 1.00 | 2.0 to 3.0 |
| No Travel (4) | 55 and over | over 1.00 | over 3.0 |

Load rules (they only ever raise a level): wind 45 to under 55 mph with a load over 30,000 lb is No Travel; wind
35 to under 45 mph with a load over 40,000 lb is Severe.

## Decisions and assumptions

- **Band edges:** each band includes its lower bound and excludes its upper bound. The two exceptions are rain of
  exactly 1.00 in/hr and snow of exactly 3.0 in/hr, which are still Severe. The load limits are strict ("over").
- **Wind** is the sustained wind speed at 10 m. Gusts are not used.
- **Rain and snow** are Open-Meteo's hourly totals, used as the rate in in/hr.
- **ETAs assume nonstop driving** at the router's truck speeds: no breaks or hours-of-service rest, no traffic, no
  weather slow-down.
- **Routes over 100 km after the first are via routes**, not true alternatives, because ORS only offers
  alternatives up to 100 km. They are reasonable detours, not necessarily the second-best road.
- **The backup router (OSRM demo)** gives car routes, from a public server with no uptime promise.
- **Weather cap:** at most 250 weather points per search, to stay inside Open-Meteo's free limits (each point
  counts as one call). The grid is 0.1°, and gets coarser (0.25°, 0.5°, 1.0°) on long trips until it fits.
  At 1.0° (about 69 miles) checkpoints in the same cell share its weather.
- **Time:** the server works in UTC and asks Open-Meteo for GMT. The browser shows local time.
- **Open-Meteo's free API is for non-commercial use only.**

## API

`POST /api/search/`

```json
{"origin": "Dallas, TX", "destination": "Houston, TX", "departure": "2026-12-08T06:00:00-06:00",
 "load_lb": 35000, "interval_miles": 25}
```

- `departure`: ISO 8601 with a UTC offset. It may be up to 15 minutes in the past. Departure + 48 h must fall
  inside the 16-day forecast.
- `load_lb`: 1 to 80,000.
- `interval_miles`: 10, 25 or 50 (default 25).

The answer has a `summary` (recommended route id, route count, notices, route provider), the `routes` (rank,
miles, hours, arrival, miles by level, average risk, encoded polyline, checkpoints) and the `heatmap` (grid step,
start hour, cell centres and one 49-digit string of levels per cell). The full example is in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#api).

Errors use the shape `{"error": {"code": "...", "message": "..."}}`:

| HTTP | code | When |
|---|---|---|
| 400 | INVALID_REQUEST | missing or bad field, bad JSON, same origin and destination |
| 422 | LOCATION_NOT_FOUND | a place cannot be found in the USA |
| 422 | NO_ROUTE | no truck route between the points |
| 422 | DEPARTURE_OUT_OF_RANGE | departure in the past, or the trip or departure + 48 h runs past the forecast |
| 429 | RATE_LIMITED | more than 6 searches a minute from one address (`Retry-After`) |
| 502 | UPSTREAM_ERROR | routing or weather service failed |
| 503 | WEATHER_BUSY | Open-Meteo's minute, hour or day limit was hit; the message says which (`Retry-After: 60`) |
| 503 | GEOCODER_UNAVAILABLE | no ORS key and the text is not "City, ST" or "lat,lng" |
| 504 | UPSTREAM_TIMEOUT | routing or weather timed out |
| 500 | INTERNAL_ERROR | anything unexpected |

## Limits

- 6 searches a minute per client address. Behind a reverse proxy every visitor would share the proxy's address
  until `NUM_PROXIES` is set (a hosting step).
- Free quotas: ORS 2,000 directions and 3,000 geocodes a day; Open-Meteo 600 points a minute and 10,000 a day. A
  search uses 1-8 ORS directions calls (most use 3-5) and up to 250 weather points.
- Caches (in memory, per process, empty after a restart): geocodes and routes 24 h (backup-router routes 10 min),
  weather 30 min.
- The first search of a long trip takes several seconds (Chicago to Dallas: about 14 s, then cached).
- US only.

## Project layout

```
config/          Django settings (from environment variables), urls, wsgi, the index view for /
trips/           the only Django app, no database
  places.py      text -> point
  routing.py     ORS client, via routes, OSRM backup, route cache
  geo.py         distances, polyline decode, sampling, via points, route overlap
  checkpoints.py checkpoints, stretch miles, ETAs
  weather.py     corridor grid cells, one Open-Meteo request, weather cache
  risk.py        risk table and load rules
  recommend.py   per-route totals and ranking
  heatmap.py     levels per cell for hours 0-48
  search.py      joins the parts into one answer
  views.py       POST /api/search/: validation, rate limit, error codes
  tests/         pytest; every outside service is mocked
data/            US Census places for the local "City, ST" lookup
frontend/        Vite + React + react-leaflet (lint: oxlint, tests: Vitest)
docs/            ARCHITECTURE.md: data flow, API example, caching, call budget
```

## Status

Built and tested locally, and prepared for Render (see Deploy on Render). Not yet done: pushing to GitHub, a
first CI run, and creating the Render service.
