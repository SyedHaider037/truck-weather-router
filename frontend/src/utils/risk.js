// Risk levels as the API sends them (0 Low ... 4 No Travel), with their names and colours.
export const LEVELS = [
  { name: 'Low', color: '#2f9e44' },
  { name: 'Moderate', color: '#f2c200' },
  { name: 'High', color: '#f76707' },
  { name: 'Severe', color: '#e03131' },
  { name: 'No Travel', color: '#5c0f3b' },
]

export const levelName = (level) => LEVELS[level]?.name ?? 'Unknown'
export const levelColor = (level) => LEVELS[level]?.color ?? '#868e96'

// Route lines use colours that are not risk colours, in the API's route order.
export const ROUTE_COLORS = ['#1971c2', '#7048e8', '#0b7285']
export const routeColor = (index) => ROUTE_COLORS[index % ROUTE_COLORS.length]

// The API's miles_by_level keys in level order (0 Low ... 4 No Travel).
export const LEVEL_KEYS = ['low', 'moderate', 'high', 'severe', 'no_travel']

// Each level's share of the route in percent, for the stacked bar on a route card (levels with 0 miles left out).
export function levelShares(milesByLevel) {
  const total = LEVEL_KEYS.reduce((sum, key) => sum + milesByLevel[key], 0)
  return LEVEL_KEYS.map((key, level) => ({ level, miles: milesByLevel[key], percent: total ? (100 * milesByLevel[key]) / total : 0 }))
    .filter((share) => share.miles > 0)
}

// A notice about No Travel is a danger; anything else (fewer routes, the backup router) is a warning.
export const noticeKind = (text) => (text.includes('No Travel') ? 'danger' : 'warning')

// The heatmap level of cell `index` at hour `hour` (0-48): one digit per hour in the API's levels strings.
export const levelAt = (heatmap, index, hour) => Number(heatmap.levels[index][hour])

// A heatmap cell's look: Low cells are not drawn, so the risky ones stand out over the (greyed) base map.
export const CELL_OPACITY = 0.65
export const cellStyle = (level) => ({ fillColor: levelColor(level), fillOpacity: level === 0 ? 0 : CELL_OPACITY })
