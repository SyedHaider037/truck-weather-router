import { memo, useEffect, useMemo } from 'react'
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'

import { decodePolyline } from '../utils/polyline'
import { LEVELS, RING_COLOR, dotStyle, hasRing, levelColor, levelName, routeColor } from '../utils/risk'
import { formatLocal } from '../utils/time'
import HeatmapLayer from './HeatmapLayer'

const LOWER_48 = [
  [24.4, -124.8],
  [49.4, -66.9],
]

function FitToRoutes({ lines }) {
  const map = useMap()
  useEffect(() => {
    const points = lines.flat()
    if (points.length) map.fitBounds(points, { padding: [30, 30] })
  }, [map, lines])
  return null
}

function CheckpointPopup({ route, checkpoint: c }) {
  return (
    <Popup>
      <div className="popup">
        <strong>
          {route.label} · mile {c.mile}
        </strong>
        <span className="level-tag" style={{ background: levelColor(c.level), color: LEVELS[c.level]?.text }}>
          {levelName(c.level)}
        </span>
        <dl>
          <dt>ETA</dt>
          <dd>{formatLocal(c.eta_utc)}</dd>
          <dt>Wind</dt>
          <dd>{c.wind_mph.toFixed(2)} mph</dd>
          <dt>Rain</dt>
          <dd>{c.rain_in_hr.toFixed(2)} in/hr</dd>
          <dt>Snow</dt>
          <dd>{c.snow_in_hr.toFixed(2)} in/hr</dd>
          <dt>Forecast</dt>
          <dd>{formatLocal(c.forecast_hour_utc)}</dd>
        </dl>
      </div>
    </Popup>
  )
}

function Legend({ routes, recommendedId }) {
  return (
    <div className="map-legend" aria-label="Map legend">
      {routes.map((route, i) => (
        <div key={route.id} className="legend-row">
          <span className="legend-line" style={{ background: routeColor(i), height: route.id === recommendedId ? 6 : 3 }} />
          {route.label}
          {route.id === recommendedId && ' (recommended)'}
        </div>
      ))}
      <div className="legend-levels">
        {LEVELS.map((level, i) => (
          <span key={level.name} className="legend-row">
            <span className="legend-dot" style={dotStyle(i)} />
            {level.name}
          </span>
        ))}
      </div>
    </div>
  )
}

// Routes and checkpoints share Leaflet's canvas (preferCanvas), so a long trip with hundreds of checkpoints stays fast.
function RouteMap({ routes, recommendedId, selectedId, heatmap, hourStore }) {
  const lines = useMemo(() => routes.map((route) => decodePolyline(route.geometry)), [routes])
  // The selected route is drawn last, so it is on top. Canvas draws layers in the order they were added, so the
  // keys below change with the selection: the newly selected route's layers are added again, after the others.
  const order = routes.map((_, i) => i).sort((a, b) => (routes[a].id === selectedId) - (routes[b].id === selectedId))

  return (
    <div className="map-wrap">
      <MapContainer bounds={LOWER_48} preferCanvas className="map">
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          referrerPolicy="strict-origin-when-cross-origin" // OSM's tile policy needs a Referer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        />
        <HeatmapLayer heatmap={heatmap} hourStore={hourStore} />
        {order.map((i) => (
          <Polyline
            key={`${routes[i].id}-${routes[i].id === selectedId}`}
            positions={lines[i]}
            pathOptions={{
              color: routeColor(i),
              weight: routes[i].id === recommendedId ? 8 : 4,
              opacity: routes[i].id === selectedId ? 0.95 : 0.45,
            }}
          />
        ))}
        {order.map((i) => {
          const route = routes[i]
          const selected = route.id === selectedId
          return route.checkpoints.map((c) => (
            <CircleMarker
              key={`${route.id}-${selected}-${c.mile}`}
              center={[c.lat, c.lng]}
              radius={selected ? 5 : 3} // small enough that the route line shows between dots at a 10 mi interval
              pathOptions={{
                color: hasRing(c.level) ? RING_COLOR : '#fff',
                weight: hasRing(c.level) ? 2 : 1,
                fillColor: levelColor(c.level),
                fillOpacity: selected ? 1 : 0.7,
              }}
            >
              <CheckpointPopup route={route} checkpoint={c} />
            </CircleMarker>
          ))
        })}
        <FitToRoutes lines={lines} />
      </MapContainer>
      {routes.length > 0 && <Legend routes={routes} recommendedId={recommendedId} />}
    </div>
  )
}

export default memo(RouteMap)
