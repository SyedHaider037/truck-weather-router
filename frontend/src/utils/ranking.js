// Why the recommended route won: the server's ranking rules in order, compared with the runner-up. The API's
// values are already rounded the way the server compares them (miles to 0.1, average risk to 0.01).
import { formatDuration } from './time'

export const RANKING_ORDER = 'Ranked by No Travel miles, then Severe, then High, then average risk, then drive time.'

const miles = (key, name) => ({
  value: (r) => r.miles_by_level[key],
  text: (a, b, other) => `Fewer ${name} miles than ${other} (${a.toFixed(1)} vs ${b.toFixed(1)} mi).`,
})
const RULES = [
  miles('no_travel', 'No Travel'),
  miles('severe', 'Severe'),
  miles('high', 'High'),
  {
    value: (r) => r.average_risk,
    text: (a, b, other) => `Lower average risk than ${other} (${a.toFixed(2)} vs ${b.toFixed(2)}).`,
  },
  {
    value: (r) => r.duration_hours,
    text: (a, b, other) => `Shorter drive time than ${other} (${formatDuration(a)} vs ${formatDuration(b)}).`,
  },
]

export function rankingReason(routes) {
  const [best, next] = [...routes].sort((a, b) => a.rank - b.rank)
  if (!next) return 'It is the only route found.'
  const rule = RULES.find((r) => r.value(best) !== r.value(next))
  return rule ? rule.text(rule.value(best), rule.value(next), next.label) : `It ties ${next.label} on every rule.`
}
