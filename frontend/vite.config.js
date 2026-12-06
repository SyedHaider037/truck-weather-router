import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig(({ command }) => ({
  plugins: [react()],
  // The build is served by Django (WhiteNoise) under /static/; the dev server stays at /.
  base: command === 'build' ? '/static/' : '/',
  // In development the API runs on Django's dev server; the browser only ever talks to Vite.
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // A fixed time zone (with daylight saving) so date tests give the same result on every machine.
  test: { environment: 'node', env: { TZ: 'America/Chicago' } },
}))
