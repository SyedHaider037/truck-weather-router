import { useState } from 'react'

import { LEVELS, cellStyle } from '../utils/risk'
import { hourLabel } from '../utils/time'

// The 0-48 hour slider. It owns the hour, so a move re-renders only this panel; the map layer hears about it
// through the hour store. Everything was fetched with the search: no request is made here.
export default function HeatmapPanel({ heatmap, hourStore }) {
  const [hour, setHour] = useState(hourStore.get())
  const label = hourLabel(heatmap.start_hour_utc, hour)

  return (
    <section className="heatmap-panel" aria-label="Weather heatmap">
      <div className="heatmap-head">
        <strong>Weather heatmap</strong>
        <span>
          Hour +{hour} · {label}
        </span>
      </div>
      <input
        type="range"
        min={0}
        max={48}
        step={1}
        value={hour}
        aria-label="Hours after departure"
        aria-valuetext={`${hour} hours after departure, ${label}`}
        onChange={(event) => {
          const next = Number(event.target.value)
          setHour(next)
          hourStore.set(next)
        }}
      />
      <div className="heatmap-foot">
        <span className="heatmap-legend">
          {LEVELS.map((level) => (
            <span key={level.name} className="legend-row">
              <span className="legend-square" style={cellStyle(LEVELS.indexOf(level)).fillOpacity ? { background: level.color } : undefined} />
              {level.name}
            </span>
          ))}
        </span>
        <span className="hint">Risk at that hour for your load. Hour 0 is the departure hour.</span>
      </div>
    </section>
  )
}
