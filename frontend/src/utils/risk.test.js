import { describe, expect, it } from 'vitest'

import { LEVELS, cellStyle, levelAt, levelColor, levelName, levelShares, noticeKind, routeColor } from './risk'

describe('risk levels', () => {
  it('names the five API levels in order', () => {
    expect([0, 1, 2, 3, 4].map(levelName)).toEqual(['Low', 'Moderate', 'High', 'Severe', 'No Travel'])
  })

  it('gives each level its own colour and a grey for anything else', () => {
    expect(new Set(LEVELS.map((l) => l.color)).size).toBe(5)
    expect(levelColor(3)).toBe('#e03131')
    expect(levelColor(9)).toBe('#868e96')
    expect(levelName(undefined)).toBe('Unknown')
  })

  it('never colours a route like a risk level', () => {
    const risk = new Set(LEVELS.map((l) => l.color))
    expect([0, 1, 2].map(routeColor).some((c) => risk.has(c))).toBe(false)
  })
})

describe('levelShares', () => {
  it('gives each level with miles its share of the route', () => {
    const shares = levelShares({ low: 150, moderate: 0, high: 25, severe: 25, no_travel: 0 })
    expect(shares).toEqual([
      { level: 0, miles: 150, percent: 75 },
      { level: 2, miles: 25, percent: 12.5 },
      { level: 3, miles: 25, percent: 12.5 },
    ])
  })

  it('copes with a route of no miles', () => {
    expect(levelShares({ low: 0, moderate: 0, high: 0, severe: 0, no_travel: 0 })).toEqual([])
  })
})

describe('noticeKind', () => {
  it('marks the No Travel warning as a danger', () => {
    expect(noticeKind('The recommended route still has No Travel miles.')).toBe('danger')
    expect(noticeKind('Only 2 distinct routes found.')).toBe('warning')
  })
})

describe('levelAt', () => {
  it('reads one digit per hour', () => {
    const heatmap = { levels: ['0123401234', '4444444444'] }
    expect(levelAt(heatmap, 0, 0)).toBe(0)
    expect(levelAt(heatmap, 0, 3)).toBe(3)
    expect(levelAt(heatmap, 1, 9)).toBe(4)
  })
})

describe('cellStyle', () => {
  it('leaves Low cells empty and fills risky ones at 65 %', () => {
    expect(cellStyle(0).fillOpacity).toBe(0)
    expect([1, 2, 3, 4].map((level) => cellStyle(level))).toEqual(
      [1, 2, 3, 4].map((level) => ({ fillColor: levelColor(level), fillOpacity: 0.65 })),
    )
  })
})
