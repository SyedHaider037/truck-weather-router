"""Test helpers: fake HTTP replies and encoded route lines."""

from unittest import mock


def reply(status=200, body=None, bad_json=False):
    resp = mock.Mock(status_code=status)
    if bad_json:
        resp.json.side_effect = ValueError("not json")
    else:
        resp.json.return_value = body
    return resp


def encode_polyline(points, precision=5):
    """The inverse of trips.geo.decode_polyline, to build fake ORS and OSRM answers."""
    out, prev, factor = [], (0, 0), 10**precision
    for lat, lng in points:
        cur = (round(lat * factor), round(lng * factor))
        for delta in (cur[0] - prev[0], cur[1] - prev[1]):
            value = ~(delta << 1) if delta < 0 else delta << 1
            while value >= 0x20:
                out.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            out.append(chr(value + 63))
        prev = cur
    return "".join(out)


def ors_route(points, miles, hours):
    return {"geometry": encode_polyline(points), "summary": {"distance": miles * 1609.344, "duration": hours * 3600}}


def ors_body(*routes):
    return {"routes": list(routes)}


def open_meteo_reply(data, weather=lambda lat, lng, hour: (10.0, 0.0, 0.0, 0.0)):
    """A fake Open-Meteo answer for the POSTed `data`: `weather(lat, lng, hour)` gives (wind, rain, showers, snow)."""
    from datetime import datetime, timedelta

    lats = [float(v) for v in data["latitude"].split(",")]
    lngs = [float(v) for v in data["longitude"].split(",")]
    start, end = (datetime.strptime(data[k], "%Y-%m-%dT%H:%M") for k in ("start_hour", "end_hour"))
    hours = [start + timedelta(hours=h) for h in range(int((end - start).total_seconds() // 3600) + 1)]
    locations = []
    for lat, lng in zip(lats, lngs, strict=True):
        values = [weather(lat, lng, hour) for hour in hours]
        locations.append({"hourly": {
            "time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours],
            "wind_speed_10m": [v[0] for v in values], "rain": [v[1] for v in values],
            "showers": [v[2] for v in values], "snowfall": [v[3] for v in values],
        }})
    return reply(body=locations if len(locations) > 1 else locations[0])
