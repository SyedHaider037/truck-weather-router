import { useState } from 'react'

import { defaultDeparture } from '../utils/time'

const INTERVALS = [10, 25, 50]

export default function SearchForm({ onSearch, loading }) {
  const [form, setForm] = useState(() => ({
    origin: 'Dallas, TX',
    destination: 'Houston, TX',
    departure: defaultDeparture(),
    loadLb: '35000',
    intervalMiles: '25',
  }))
  const set = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  return (
    <form
      className="search-form"
      onSubmit={(event) => {
        event.preventDefault()
        onSearch(form)
      }}
    >
      <label>
        From
        <input value={form.origin} onChange={set('origin')} required maxLength={200} placeholder="City, ST" />
      </label>
      <label>
        To
        <input value={form.destination} onChange={set('destination')} required maxLength={200} placeholder="City, ST" />
      </label>
      <p className="hint">"City, ST" (e.g. Dallas, TX), an address, or "lat,lng".</p>
      <label>
        Departure (your local time)
        <input type="datetime-local" value={form.departure} onChange={set('departure')} required />
      </label>
      <label>
        Load weight (lb)
        <input type="number" value={form.loadLb} onChange={set('loadLb')} required min={1} max={80000} step={500} />
      </label>
      <fieldset className="interval">
        <legend>Check the weather every</legend>
        {INTERVALS.map((miles) => (
          <label key={miles} className={String(miles) === form.intervalMiles ? 'selected' : ''}>
            <input type="radio" name="interval" value={miles} checked={String(miles) === form.intervalMiles} onChange={set('intervalMiles')} />
            {miles} mi
          </label>
        ))}
      </fieldset>
      <button type="submit" disabled={loading}>
        {loading ? 'Finding routes and weather…' : 'Find routes'}
      </button>
    </form>
  )
}
