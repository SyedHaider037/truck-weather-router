import { RANKING_ORDER, rankingReason } from '../utils/ranking'
import { LEVEL_KEYS, dotStyle, levelColor, levelName, levelShares, routeColor } from '../utils/risk'
import { formatDuration, formatLocal } from '../utils/time'

function RiskBar({ milesByLevel }) {
  return (
    <div className="risk-bar" aria-hidden="true">
      {levelShares(milesByLevel).map((share) => (
        <span key={share.level} style={{ width: `${share.percent}%`, background: levelColor(share.level) }} />
      ))}
    </div>
  )
}

// One card per route, best rank first. Clicking a card highlights its route on the map.
export default function RouteCards({ routes, recommendedId, selectedId, onSelect }) {
  const ranked = routes.map((route, index) => ({ route, index })).sort((a, b) => a.route.rank - b.route.rank)
  return (
    <ol className="route-cards">
      {ranked.map(({ route, index }) => {
        const recommended = route.id === recommendedId
        return (
          <li key={route.id}>
            <button
              type="button"
              className={`route-card${route.id === selectedId ? ' selected' : ''}`}
              style={{ '--route-color': routeColor(index) }}
              aria-pressed={route.id === selectedId}
              onClick={() => onSelect(route.id)}
            >
              <span className="card-head">
                <span className="swatch" />
                <strong>{route.label}</strong>
                <span className="rank">#{route.rank}</span>
                {recommended && <span className="badge">Recommended</span>}
              </span>
              <span className="card-stats">
                <span>{route.distance_miles.toFixed(1)} mi</span>
                <span>{formatDuration(route.duration_hours)} driving</span>
                <span>Arrive {formatLocal(route.arrival_utc)}</span>
              </span>
              <RiskBar milesByLevel={route.miles_by_level} />
              <span className="level-miles">
                {LEVEL_KEYS.map((key, level) => (
                  <span key={key} className={route.miles_by_level[key] > 0 ? '' : 'zero'}>
                    <span className="legend-dot" style={dotStyle(level)} />
                    {levelName(level)} {route.miles_by_level[key].toFixed(1)} mi
                  </span>
                ))}
              </span>
              <span className="avg-risk">Average risk {route.average_risk.toFixed(2)} (0 Low – 4 No Travel)</span>
              {recommended && (
                <span className="why">
                  {RANKING_ORDER} {rankingReason(routes)}
                </span>
              )}
            </button>
          </li>
        )
      })}
    </ol>
  )
}
