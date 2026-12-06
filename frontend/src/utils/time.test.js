import { describe, expect, it } from 'vitest'

import { defaultDeparture, formatLocal } from './time'

describe('defaultDeparture', () => {
  it('is the next whole local hour as a datetime-local value', () => {
    expect(defaultDeparture(new Date('2026-12-08T18:20:00Z'))).toBe('2026-12-08T13:00') // 12:20 in Chicago
    expect(defaultDeparture(new Date('2026-12-09T05:59:00Z'))).toBe('2026-12-09T00:00') // 23:59 rolls over the day
  })
})

describe('formatLocal', () => {
  it('shows the time in the local zone with its abbreviation', () => {
    expect(formatLocal('2026-12-08T18:00:00Z')).toBe('Tue, Dec 8, 12:00 CST')
    expect(formatLocal('2027-03-14T17:00:00Z')).toBe('Sun, Mar 14, 12:00 CDT')
    expect(formatLocal('2026-12-08T18:00:00Z', 'UTC')).toBe('Tue, Dec 8, 18:00 UTC')
  })
})
