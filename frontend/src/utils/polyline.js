// Google encoded polyline (precision 5), as the API sends route lines, to [lat, lng] pairs for Leaflet.
export function decodePolyline(encoded, precision = 5) {
  const factor = 10 ** precision
  const points = []
  let index = 0
  let lat = 0
  let lng = 0
  while (index < encoded.length) {
    const deltas = [0, 0].map(() => {
      let shift = 0
      let result = 0
      let byte
      do {
        byte = encoded.charCodeAt(index++) - 63
        result |= (byte & 0x1f) << shift
        shift += 5
      } while (byte >= 0x20)
      return result & 1 ? ~(result >> 1) : result >> 1
    })
    lat += deltas[0]
    lng += deltas[1]
    points.push([lat / factor, lng / factor])
  }
  return points
}
