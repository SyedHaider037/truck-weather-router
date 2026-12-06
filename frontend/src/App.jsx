import { useState } from 'react'

import Notices from './components/Notices'
import RouteCards from './components/RouteCards'
import RouteMap from './components/RouteMap'
import SearchForm from './components/SearchForm'
import { buildSearchBody, searchRoutes } from './utils/api'

const NO_ROUTES = []

export default function App() {
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [selectedId, setSelectedId] = useState(null)

  const routes = result?.routes ?? NO_ROUTES

  async function handleSearch(form) {
    setLoading(true)
    setError(null)
    try {
      const data = await searchRoutes(buildSearchBody(form))
      setResult(data)
      setSelectedId(data.summary.recommended_route_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <header>
          <h1>Weather-Aware Truck Routing</h1>
          <p className="subtitle">Up to 3 US truck routes, checked against the forecast for when you will be there.</p>
        </header>
        <SearchForm onSearch={handleSearch} loading={loading} />
        {error && <div className="banner banner-error" role="alert">{error}</div>}
        {result && (
          <section className="results" aria-label="Routes">
            <Notices notices={result.summary.notices} />
            <RouteCards
              routes={routes}
              recommendedId={result.summary.recommended_route_id}
              selectedId={selectedId}
              onSelect={setSelectedId}
            />
          </section>
        )}
        {!result && !error && (
          <p className="empty">Enter a trip and press Find routes. The map shows each route, its weather checkpoints and a 48-hour risk heatmap.</p>
        )}
      </aside>
      <main className="main">
        <RouteMap routes={routes} recommendedId={result?.summary.recommended_route_id} selectedId={selectedId} />
      </main>
    </div>
  )
}
