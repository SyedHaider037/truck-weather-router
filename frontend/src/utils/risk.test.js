import { describe, expect, it } from 'vitest'

import { LEVELS, levelColor, levelName, routeColor } from './risk'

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
