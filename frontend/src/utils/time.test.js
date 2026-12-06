import { describe, expect, it } from 'vitest'

import { defaultDeparture } from './time'

describe('defaultDeparture', () => {
  it('is the next whole local hour as a datetime-local value', () => {
    expect(defaultDeparture(new Date('2026-12-08T18:20:00Z'))).toBe('2026-12-08T13:00') // 12:20 in Chicago
    expect(defaultDeparture(new Date('2026-12-09T05:59:00Z'))).toBe('2026-12-09T00:00') // 23:59 rolls over the day
  })
})
