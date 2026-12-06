import { describe, expect, it } from 'vitest'

import { LEVELS } from './risk'

// WCAG relative luminance of a "#rrggbb" colour.
function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

describe('risk colours', () => {
  it('get darker as the risk rises, so the order does not depend on hue', () => {
    const lum = LEVELS.map((level) => luminance(level.color))
    lum.slice(1).forEach((value, i) => expect(value).toBeLessThan(lum[i]))
  })

  it('ring the two worst levels only', () => {
    expect(LEVELS.map((level) => Boolean(level.ring))).toEqual([false, false, false, true, true])
  })
})
