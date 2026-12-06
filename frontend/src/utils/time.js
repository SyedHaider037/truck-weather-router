// Dates for the form and the screen. Times are shown in the browser's time zone; the API speaks UTC.

const pad = (n) => String(n).padStart(2, '0')

// The next whole hour, local, as a datetime-local input value ("2026-12-08T13:00").
export function defaultDeparture(now = new Date()) {
  const next = new Date(now)
  next.setMinutes(0, 0, 0)
  next.setHours(next.getHours() + 1)
  return `${next.getFullYear()}-${pad(next.getMonth() + 1)}-${pad(next.getDate())}T${pad(next.getHours())}:00`
}
