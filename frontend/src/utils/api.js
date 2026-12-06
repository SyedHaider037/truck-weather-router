// The search request and its errors in plain words. The API answers errors as {"error": {"code", "message"}}.

export function buildSearchBody(form) {
  const departure = new Date(form.departure) // a datetime-local value is read as the browser's local time
  if (Number.isNaN(departure.getTime())) throw new Error('Choose a departure date and time.')
  return {
    origin: form.origin.trim(),
    destination: form.destination.trim(),
    departure: departure.toISOString(), // UTC, with that date's own offset applied, so daylight saving is right
    load_lb: Number(form.loadLb),
    interval_miles: Number(form.intervalMiles),
  }
}

export async function searchRoutes(body, fetchImpl = fetch) {
  let response
  try {
    response = await fetchImpl('/api/search/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Could not reach the server. Is the Django server running?')
  }
  let data = null
  try {
    data = await response.json()
  } catch {
    // not JSON: handled below
  }
  if (!response.ok) {
    throw new Error(data?.error?.message || `The server answered with an error (HTTP ${response.status}).`)
  }
  if (!data) throw new Error('The server sent an answer that could not be read.')
  return data
}
