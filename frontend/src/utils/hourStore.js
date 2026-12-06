// The heatmap hour, shared by the slider and the map layer without React state, so moving the slider repaints
// the heatmap cells directly and never re-renders the map.
export function createHourStore(initial = 0) {
  let hour = initial
  const listeners = new Set()
  return {
    get: () => hour,
    set(next) {
      if (next === hour) return
      hour = next
      listeners.forEach((listener) => listener(hour))
    },
    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
  }
}
