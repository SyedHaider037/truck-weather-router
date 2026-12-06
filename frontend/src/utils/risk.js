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
