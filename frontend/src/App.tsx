import { House, Leaf, PlugZap } from 'lucide-react'
import { API_BASE_URL } from './config'

export default function App() {
  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col justify-center px-6 py-16">
      <header className="mb-12 flex items-center gap-3 text-emerald-300">
        <Leaf size={32} aria-hidden="true" />
        <span className="text-2xl font-semibold tracking-tight">EcoHome</span>
      </header>
      <p className="mb-4 text-sm font-medium uppercase tracking-widest text-emerald-300">Phase 03 · MQTT bridge</p>
      <h1 className="max-w-2xl text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">A smarter home.<br />A clearer view of energy.</h1>
      <p className="mt-6 max-w-xl text-lg leading-relaxed text-slate-300">An academic smart home and energy management project. Device telemetry now has a local API; the monitoring interface is a later phase.</p>
      <div className="mt-10 grid gap-4 sm:grid-cols-2">
        <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6">
          <House className="mb-4 text-emerald-300" aria-hidden="true" />
          <h2 className="text-xl font-semibold">3 rooms · 6 devices</h2>
          <p className="mt-2 text-slate-300">Planned simulation scope. No live telemetry yet.</p>
        </section>
        <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6">
          <PlugZap className="mb-4 text-emerald-300" aria-hidden="true" />
          <h2 className="text-xl font-semibold">Local API</h2>
          <p className="mt-2 text-slate-300">Check the backend when it is running.</p>
          <a className="mt-4 inline-block rounded text-emerald-300 underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-emerald-300" href={`${API_BASE_URL}/api/health`}>Open health endpoint</a>
        </section>
      </div>
      <footer className="mt-12 text-sm text-slate-400">MQTT transport is implemented. Live broker and Wokwi operation still need manual verification; machine learning comes later.</footer>
    </main>
  )
}
