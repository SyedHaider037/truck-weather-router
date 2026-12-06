import { describe, expect, it, vi } from 'vitest'

import { createHourStore } from './hourStore'

describe('createHourStore', () => {
  it('tells listeners about a new hour, once', () => {
    const store = createHourStore()
    const listener = vi.fn()
    store.subscribe(listener)
    store.set(5)
    store.set(5)
    expect(store.get()).toBe(5)
    expect(listener).toHaveBeenCalledTimes(1)
    expect(listener).toHaveBeenCalledWith(5)
  })

  it('stops telling a listener after it unsubscribes', () => {
    const store = createHourStore(3)
    const listener = vi.fn()
    const unsubscribe = store.subscribe(listener)
    unsubscribe()
    store.set(4)
    expect(listener).not.toHaveBeenCalled()
    expect(store.get()).toBe(4)
  })
})
