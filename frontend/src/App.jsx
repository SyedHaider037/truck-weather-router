import { useState } from 'react'

import SearchForm from './components/SearchForm'
import { buildSearchBody, searchRoutes } from './utils/api'

export default function App() {
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  async function handleSearch(form) {
    setLoading(true)
    setError(null)
    try {
      setResult(await searchRoutes(buildSearchBody(form)))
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
        {result && <p>{result.summary.route_count} routes found.</p>}
      </aside>
      <main className="main" />
    </div>
  )
}
