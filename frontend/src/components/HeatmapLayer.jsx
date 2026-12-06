import L from 'leaflet'
import { useEffect } from 'react'
import { useMap } from 'react-leaflet'

import { levelAt, levelColor } from '../utils/risk'

const PANE = 'heatmap'

// The corridor cells on their own canvas, under the routes and markers (pane z-index 350 < overlays at 400), and
// they take no clicks. The rectangles are made once per search; a slider move only restyles them.
export default function HeatmapLayer({ heatmap, hourStore }) {
  const map = useMap()

  useEffect(() => {
    if (!heatmap) return undefined
    if (!map.getPane(PANE)) {
      const pane = map.createPane(PANE)
      pane.style.zIndex = 350
      pane.style.pointerEvents = 'none'
    }
    const renderer = L.canvas({ pane: PANE })
    const half = heatmap.grid_step_deg / 2
    const cells = heatmap.cells.map(([lat, lng]) =>
      L.rectangle(
        [
          [lat - half, lng - half],
          [lat + half, lng + half],
        ],
        { renderer, pane: PANE, interactive: false, stroke: false },
      ).addTo(map),
    )
    const paint = (hour) =>
      cells.forEach((cell, i) => {
        const level = levelAt(heatmap, i, hour)
        cell.setStyle({ fillColor: levelColor(level), fillOpacity: level === 0 ? 0.18 : 0.5 }) // calm cells stay faint
      })
    paint(hourStore.get())
    const unsubscribe = hourStore.subscribe(paint)
    return () => {
      unsubscribe()
      cells.forEach((cell) => cell.remove())
      renderer.remove()
    }
  }, [map, heatmap, hourStore])

  return null
}
