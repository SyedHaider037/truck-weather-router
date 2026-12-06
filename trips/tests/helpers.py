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
