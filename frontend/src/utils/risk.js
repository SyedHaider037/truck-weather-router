// Risk levels as the API sends them (0 Low ... 4 No Travel), with their names and colours. The colours get darker
// as risk rises (CIELAB L* 90, 86, 61, 45, 11), so the order still reads for colour-blind users; Severe and No Travel
// dots also get a dark ring. `text` is the label colour on that background (contrast >= 4.5, see colors.test.js).
export const LEVELS = [
  { name: 'Low', color: '#b2f2bb', text: '#1f2933' },
  { name: 'Moderate', color: '#ffd43b', text: '#1f2933' },
  { name: 'High', color: '#f76707', text: '#1f2933' },
  { name: 'Severe', color: '#c92a2a', text: '#ffffff', ring: true },
  { name: 'No Travel', color: '#3b0a24', text: '#ffffff', ring: true },
]
export const RING_COLOR = '#212529'

export const levelName = (level) => LEVELS[level]?.name ?? 'Unknown'
export const levelColor = (level) => LEVELS[level]?.color ?? '#868e96'
export const hasRing = (level) => Boolean(LEVELS[level]?.ring)
// A legend or card dot: the level colour, with the dark ring where the map dot has one.
export const dotStyle = (level) => ({ background: levelColor(level), ...(hasRing(level) && { borderColor: RING_COLOR }) })

// Route lines use colours that are not risk colours, in the API's route order.
export const ROUTE_COLORS = ['#1864ab', '#6741d9', '#0b7285']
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
