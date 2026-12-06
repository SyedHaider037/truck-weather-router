// Dates for the form and the screen. Times are shown in the browser's time zone; the API speaks UTC.

const pad = (n) => String(n).padStart(2, '0')

// The next whole hour, local, as a datetime-local input value ("2026-12-08T13:00").
export function defaultDeparture(now = new Date()) {
  const next = new Date(now)
  next.setMinutes(0, 0, 0)
  next.setHours(next.getHours() + 1)
  return `${next.getFullYear()}-${pad(next.getMonth() + 1)}-${pad(next.getDate())}T${pad(next.getHours())}:00`
}

// "Tue, Dec 8, 12:00 PM CST" in the browser's time zone (or `timeZone`): the one time format of the app, 12-hour
// like the US departure field.
export function formatLocal(iso, timeZone) {
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
    timeZoneName: 'short',
    timeZone,
  }).format(new Date(iso))
}

// 4.62 hours -> "4 h 37 min".
export function formatDuration(hours) {
  const minutes = Math.round(hours * 60)
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return h ? `${h} h ${m} min` : `${m} min`
}

// The local time of heatmap hour `hour`, counted from the departure hour (`startIso`).
export const hourLabel = (startIso, hour) => formatLocal(new Date(Date.parse(startIso) + hour * 3600 * 1000).toISOString())
