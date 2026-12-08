import { useState } from 'react'
import { ROOM_IDS, ROOMS } from './lib/contract'
import type { SensorName } from './lib/contract'
import type { useEcoHome } from './hooks/useEcoHome'
import type { useSimulation } from './hooks/useSimulation'

type Home = ReturnType<typeof useEcoHome>
type Simulation = ReturnType<typeof useSimulation>
const sensors: { key: SensorName; label: string; min?: number; max?: number; step?: string }[] = [
  { key: 'temperature_c', label: 'Suhu (°C)', min: -40, max: 80, step: '0.1' },
  { key: 'humidity_pct', label: 'Kelembapan (%)', min: 0, max: 100, step: '0.1' },
  { key: 'light_lux', label: 'Cahaya (lux)', min: 0, max: 100000, step: '1' },
  { key: 'motion_detected', label: 'Gerakan' },
]
const display = (value: number | boolean | null | undefined) => value == null ? '—' : typeof value === 'boolean' ? value ? 'Ada' : 'Tidak ada' : String(value)

export function SimulationPanel({ home, simulation }: { home: Home; simulation: Simulation }) {
  const [values, setValues] = useState<Record<string, string>>({})
  const [seek, setSeek] = useState('')
  const mode = simulation.state?.mode ?? 'unknown'
  const ready = simulation.state?.confirmed && simulation.state.mqtt_connected
  const enabled = mode === 'simulation' && ready && !simulation.pending
  const clock = simulation.clock
  return <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div><h3 className="text-lg font-semibold">Mode dan jam rumah</h3><p className="mt-1 text-sm text-slate-500">Simulasi tetap memakai ESP32 Wokwi dan MQTT. Nilai baru berlaku hanya setelah konfirmasi serta telemetri ESP32.</p></div>
    {simulation.error && <p role="alert" className="text-sm text-amber-700">{simulation.error}</p>}
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="rounded-full bg-slate-100 px-3 py-1">Mode: {mode === 'live' ? 'Langsung' : mode === 'simulation' ? 'Simulasi' : 'Belum terkonfirmasi'}</span>
      <span className="rounded-full bg-slate-100 px-3 py-1">Sumber jam: {clock?.source === 'virtual' ? 'Virtual' : clock?.source === 'actual' ? 'Asia/Jakarta aktual' : 'Belum terkonfirmasi'}</span>
      <span className="font-semibold">{clock && clock.mode !== 'unknown' ? new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'Asia/Jakarta' }).format(new Date(clock.now)) : '—'}</span>
    </div>
    <div className="flex flex-wrap gap-2">
      <button type="button" disabled={!ready || simulation.pending || mode === 'live'} onClick={() => void simulation.sensor({ operation: 'mode', mode: 'live' })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:opacity-50">Mode Langsung</button>
      <button type="button" disabled={!ready || simulation.pending || mode === 'simulation'} onClick={() => void simulation.sensor({ operation: 'mode', mode: 'simulation' })} className="rounded-xl bg-green-700 px-3 py-2 text-sm text-white disabled:opacity-50">Mode Simulasi</button>
      {simulation.pending && <span role="status" className="self-center text-sm text-amber-700">Menunggu ack ESP32…</span>}
    </div>
    {simulation.feedback && <p role="status" className="text-sm text-slate-700">{simulation.feedback}</p>}
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="rounded-xl bg-slate-50 p-4"><p className="mb-3 text-sm font-medium">Waktu virtual</p>
        <div className="flex flex-wrap gap-2">{([1, 10, 60, 120] as const).map((speed) => <button key={speed} type="button" disabled={!enabled} onClick={() => void simulation.controlClock({ action: 'speed', speed })} className={'rounded-lg border px-2.5 py-1.5 text-sm disabled:opacity-50 ' + (clock?.speed === speed ? 'border-green-700 text-green-800' : 'border-slate-300')}>{speed}×</button>)}</div>
        <div className="mt-3 flex flex-wrap gap-2">{(['play', 'pause', 'reset'] as const).map((action) => <button key={action} type="button" disabled={!enabled} onClick={() => void simulation.controlClock({ action })} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:opacity-50">{action === 'play' ? 'Putar' : action === 'pause' ? 'Jeda' : 'Atur ulang'}</button>)}</div>
        <p className="mt-2 text-xs text-slate-500">{clock?.playing ? 'Jam berjalan' : 'Jam dijeda'} · perubahan waktu tidak membuat energi fiktif.</p>
      </div>
      <form className="rounded-xl bg-slate-50 p-4" onSubmit={(event) => { event.preventDefault(); if (seek) void simulation.controlClock({ action: 'seek', at: seek + ':00+07:00' }) }}>
        <label htmlFor="virtual-seek" className="text-sm font-medium">Tanggal dan jam virtual (WIB)</label>
        <input id="virtual-seek" type="datetime-local" value={seek} onChange={(event) => setSeek(event.target.value)} disabled={!enabled} className="mt-3 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:opacity-50" />
        <button type="submit" disabled={!enabled || !seek} className="mt-3 rounded-lg bg-green-700 px-3 py-2 text-sm text-white disabled:opacity-50">Terapkan waktu</button>
      </form>
    </div>
    <div className="grid gap-4 lg:grid-cols-3">{ROOM_IDS.map((roomId) => {
      const room = simulation.state?.rooms.find((item) => item.room_id === roomId)
      const sample = home.samples[roomId]
      const roomReady = enabled && room?.fresh && home.liveRooms.includes(roomId)
      return <div key={roomId} className="min-w-0 rounded-xl border border-slate-200 p-4"><h4 className="font-semibold">{ROOMS[roomId].name}</h4><p className="mb-3 text-xs text-slate-500">{room?.fresh ? 'Telemetri segar' : 'Telemetri tidak segar'} · sumber: {room?.sensor_mode ?? '—'}</p>
        <div className="space-y-3">{sensors.map(({ key, label, min, max, step }) => {
          const id = roomId + ':' + key
          const current = values[id] ?? ''
          const valid = key === 'motion_detected' ? current === 'true' || current === 'false' : current !== '' && Number.isFinite(Number(current)) && Number(current) >= (min ?? 0) && Number(current) <= (max ?? 0)
          return <div key={key} className="rounded-lg bg-slate-50 p-3 text-xs"><label htmlFor={id} className="font-medium">{label}</label>
            <p className="mt-1 text-slate-500">Aktual: {display(room?.raw_sensors?.[key])} · efektif: {display(sample?.[key])} · {room?.sensor_sources?.[key] === 'override' ? 'Override' : 'Sensor'}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">{key === 'motion_detected' ?
              <select id={id} value={current} disabled={!roomReady} onChange={(event) => setValues((old) => ({ ...old, [id]: event.target.value }))} className="min-w-0 flex-1 rounded border border-slate-300 bg-white px-2 py-1 disabled:opacity-50"><option value="">Pilih</option><option value="true">Ada</option><option value="false">Tidak ada</option></select> :
              <input id={id} type="number" min={min} max={max} step={step} value={current} disabled={!roomReady} onChange={(event) => setValues((old) => ({ ...old, [id]: event.target.value }))} className="min-w-0 flex-1 rounded border border-slate-300 bg-white px-2 py-1 disabled:opacity-50" />}
              <button type="button" disabled={!roomReady || !valid} onClick={() => void simulation.sensor({ operation: 'set', room_id: roomId, sensor: key, value: key === 'motion_detected' ? current === 'true' : Number(current) })} className="rounded bg-green-700 px-2 py-1 text-white disabled:opacity-50">Set</button>
              <button type="button" disabled={!roomReady || room?.sensor_sources?.[key] !== 'override'} onClick={() => void simulation.sensor({ operation: 'clear', room_id: roomId, sensor: key })} className="rounded border border-slate-300 px-2 py-1 disabled:opacity-50">Pulihkan</button>
            </div>
          </div>
        })}</div>
      </div>
    })}</div>
  </section>
}
