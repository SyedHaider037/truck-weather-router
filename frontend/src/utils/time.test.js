import { describe, expect, it } from 'vitest'

import { defaultDeparture, formatDuration, formatLocal as rawFormatLocal, hourLabel as rawHourLabel } from './time'

// Intl puts a narrow no-break space before AM/PM; compare with plain spaces.
const plain = (text) => text.replace(/\s/g, ' ')
const formatLocal = (...args) => plain(rawFormatLocal(...args))
const hourLabel = (...args) => plain(rawHourLabel(...args))

describe('defaultDeparture', () => {
  it('is the next whole local hour as a datetime-local value', () => {
    expect(defaultDeparture(new Date('2026-12-08T18:20:00Z'))).toBe('2026-12-08T13:00') // 12:20 in Chicago
    expect(defaultDeparture(new Date('2026-12-09T05:59:00Z'))).toBe('2026-12-09T00:00') // 23:59 rolls over the day
  })
})

describe('formatLocal', () => {
  it('shows the time in the local zone with its abbreviation', () => {
    expect(formatLocal('2026-12-08T18:00:00Z')).toBe('Tue, Dec 8, 12:00 PM CST')
    expect(formatLocal('2026-12-09T09:05:00Z')).toBe('Wed, Dec 9, 3:05 AM CST')
    expect(formatLocal('2027-03-14T17:00:00Z')).toBe('Sun, Mar 14, 12:00 PM CDT')
    expect(formatLocal('2026-12-08T18:00:00Z', 'UTC')).toBe('Tue, Dec 8, 6:00 PM UTC')
  })
})

describe('formatDuration', () => {
  it('shows hours and minutes', () => {
    expect(formatDuration(4.62)).toBe('4 h 37 min')
    expect(formatDuration(0.5)).toBe('30 min')
    expect(formatDuration(18.999)).toBe('19 h 0 min')
  })
})

describe('hourLabel', () => {
  it('counts hours from the departure hour', () => {
    expect(hourLabel('2026-12-08T18:00:00Z', 0)).toBe('Tue, Dec 8, 12:00 PM CST')
    expect(hourLabel('2026-12-08T18:00:00Z', 48)).toBe('Thu, Dec 10, 12:00 PM CST')
  })
})
