import { describe, expect, it } from 'vitest'

import { RANKING_ORDER, rankingReason } from './ranking'

const route = (label, rank, miles = {}, averageRisk = 0, hours = 10) => ({
  label,
  rank,
  miles_by_level: { low: 100, moderate: 0, high: 0, severe: 0, no_travel: 0, ...miles },
  average_risk: averageRisk,
  duration_hours: hours,
})

describe('rankingReason', () => {
  it('names the first rule where the best route beats the runner-up', () => {
    const best = route('Direct', 1, { severe: 20 }, 0.3)
    expect(rankingReason([route('Via west', 2, { no_travel: 30 }), best])).toBe(
      'Fewer No Travel miles than Via west (0.0 vs 30.0 mi).',
    )
    expect(rankingReason([best, route('Via east', 2, { severe: 30 })])).toBe(
      'Fewer Severe miles than Via east (20.0 vs 30.0 mi).',
    )
    expect(rankingReason([route('A', 1, { high: 5 }), route('B', 2, { high: 5.1 })])).toBe(
      'Fewer High miles than B (5.0 vs 5.1 mi).',
    )
  })

  it('falls through to average risk and then drive time', () => {
    expect(rankingReason([route('Via east', 1, {}, 0.1, 19.13), route('Direct', 2, {}, 0.11, 18.1)])).toBe(
      'Lower average risk than Direct (0.10 vs 0.11).',
    )
    expect(rankingReason([route('Direct', 1, {}, 0, 18.1), route('Via east', 2, {}, 0, 19.13)])).toBe(
      'Shorter drive time than Via east (18 h 6 min vs 19 h 8 min).',
    )
  })

  it('handles a single route and a full tie', () => {
    expect(rankingReason([route('Direct', 1)])).toBe('It is the only route found.')
    expect(rankingReason([route('Direct', 1), route('Via north', 2)])).toBe('It ties Via north on every rule.')
  })

  it('states the order the server ranks by', () => {
    expect(RANKING_ORDER).toBe('Ranked by No Travel miles, then Severe, then High, then average risk, then drive time.')
  })
})
