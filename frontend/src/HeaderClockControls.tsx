import { useState } from 'react'
import type { useSimulation } from './hooks/useSimulation'

export function HeaderClockControls({ simulation }: { simulation: ReturnType<typeof useSimulation> }) {
  const [seek, setSeek] = useState('')
  const clock = simulation.clock
  const ready = Boolean(clock?.ready && !simulation.pending)
  return <div className="flex min-w-0 flex-wrap items-center gap-2 text-xs">
    <span className="font-medium text-slate-600">Jam virtual {clock?.playing ? `berjalan ${clock.speed}×` : 'dijeda'} · {clock ? new Intl.DateTimeFormat('id-ID', { dateStyle: 'short', timeStyle: 'short', timeZone: 'Asia/Jakarta' }).format(new Date(clock.now)) : '—'}</span>
    <button type="button" disabled={!ready} onClick={() => void simulation.controlClock({ action: clock?.playing ? 'pause' : 'play' })} className="rounded border border-slate-300 px-2 py-1 disabled:opacity-50">{clock?.playing ? 'Jeda' : 'Putar'}</button>
    <button type="button" disabled={!ready} onClick={() => void simulation.controlClock({ action: 'reset' })} className="rounded border border-slate-300 px-2 py-1 disabled:opacity-50">Reset</button>
    <select aria-label="Kecepatan jam virtual" value={clock?.speed ?? 1} disabled={!ready} onChange={(event) => void simulation.controlClock({ action: 'speed', speed: Number(event.target.value) as 1 | 10 | 60 | 120 })} className="rounded border border-slate-300 bg-white px-2 py-1 disabled:opacity-50">{[1, 10, 60, 120].map((speed) => <option key={speed} value={speed}>{speed}×</option>)}</select>
    <details className="relative"><summary className="cursor-pointer rounded border border-slate-300 px-2 py-1">Atur waktu</summary><form onSubmit={(event) => { event.preventDefault(); if (seek) void simulation.controlClock({ action: 'seek', at: seek + ':00+07:00' }) }} className="absolute right-0 z-20 mt-2 flex w-64 flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-3 shadow-lg"><label className="w-full">Tanggal dan jam virtual WIB<input type="datetime-local" value={seek} onChange={(event) => setSeek(event.target.value)} disabled={!ready} className="mt-1 w-full rounded border px-2 py-1" /></label><button type="submit" disabled={!ready || !seek} className="rounded bg-green-700 px-2 py-1 text-white disabled:opacity-50">Terapkan</button></form></details>
  </div>
}
