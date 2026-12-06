import { readFileSync } from 'node:fs'

import { describe, expect, it } from 'vitest'

import { LEVELS } from './risk'

// WCAG relative luminance and contrast ratio of "#rrggbb" colours.
function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}
const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8')
const cssVar = (name) => css.match(new RegExp(`--${name}: *(#[0-9a-f]{6})`, 'i'))[1]

describe('risk colours', () => {
  it('get darker as the risk rises, so the order does not depend on hue', () => {
    const lum = LEVELS.map((level) => luminance(level.color))
    lum.slice(1).forEach((value, i) => expect(value).toBeLessThan(lum[i]))
  })

  it('ring the two worst levels only', () => {
    expect(LEVELS.map((level) => Boolean(level.ring))).toEqual([false, false, false, true, true])
  })
})

describe('text contrast is at least 4.5:1', () => {
  it.each(LEVELS.map((level) => [level.name, level.text, level.color]))('%s tag text', (_, text, background) => {
    expect(contrast(text, background)).toBeGreaterThanOrEqual(4.5)
  })

  it.each([
    ['Recommended badge', '#ffffff', cssVar('recommended')],
    ['zero rows on a card', cssVar('faint-text'), '#ffffff'],
    ['zero rows on a hovered card', cssVar('faint-text'), '#f8fafc'],
    ['muted text', cssVar('muted'), '#ffffff'],
    ['body text', cssVar('text'), '#ffffff'],
  ])('%s', (_, text, background) => {
    expect(contrast(text, background)).toBeGreaterThanOrEqual(4.5)
  })
})
