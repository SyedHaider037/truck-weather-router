import { describe, expect, it, vi } from 'vitest'

import { buildSearchBody, searchRoutes } from './api'

const FORM = { origin: ' Dallas, TX ', destination: 'Houston, TX', departure: '2027-01-10T12:00', loadLb: '35000', intervalMiles: '25' }

describe('buildSearchBody', () => {
  it('trims places, converts numbers and sends the departure in UTC', () => {
    expect(buildSearchBody(FORM)).toEqual({
      origin: 'Dallas, TX', destination: 'Houston, TX', departure: '2027-01-10T18:00:00.000Z', load_lb: 35000, interval_miles: 25,
    })
  })

  it('uses the offset of the chosen date across a daylight saving change', () => {
    // Tests run in America/Chicago: CST (-6) on 13 March 2027, CDT (-5) from 14 March.
    expect(buildSearchBody({ ...FORM, departure: '2027-03-13T12:00' }).departure).toBe('2027-03-13T18:00:00.000Z')
    expect(buildSearchBody({ ...FORM, departure: '2027-03-14T12:00' }).departure).toBe('2027-03-14T17:00:00.000Z')
  })

  it('refuses an empty departure', () => {
    expect(() => buildSearchBody({ ...FORM, departure: '' })).toThrow('Choose a departure date and time.')
  })
})

const answer = (status, body) => ({ ok: status < 400, status, json: async () => body })

describe('searchRoutes', () => {
  it('posts JSON to the search endpoint and returns the answer', async () => {
    const fetchImpl = vi.fn(async () => answer(200, { summary: {} }))
    await expect(searchRoutes({ origin: 'A' }, fetchImpl)).resolves.toEqual({ summary: {} })
    expect(fetchImpl).toHaveBeenCalledWith('/api/search/', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"origin":"A"}',
    })
  })

  it("shows the API's own error message", async () => {
    const fetchImpl = async () => answer(422, { error: { code: 'NO_ROUTE', message: 'No truck route between these locations.' } })
    await expect(searchRoutes({}, fetchImpl)).rejects.toThrow('No truck route between these locations.')
  })

  it('explains an error without a JSON body', async () => {
    const fetchImpl = async () => ({ ok: false, status: 502, json: async () => { throw new Error('html') } })
    await expect(searchRoutes({}, fetchImpl)).rejects.toThrow('The server answered with an error (HTTP 502).')
  })

  it('explains a network failure', async () => {
    const fetchImpl = async () => { throw new TypeError('Failed to fetch') }
    await expect(searchRoutes({}, fetchImpl)).rejects.toThrow('Could not reach the server.')
  })
})
