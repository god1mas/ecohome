import { useCallback, useEffect, useState } from 'react'
import { DEVICES } from './lib/contract'
import type { DeviceId } from './lib/contract'
import { request } from './lib/api'

type Schedule = { id: string; name: string; time: string; devices: Partial<Record<DeviceId, boolean>>; enabled: boolean }
type ScheduleView = { live_enabled: boolean; schedules: Schedule[]; manual_holds: DeviceId[];
  schedule_holds: DeviceId[]; manual_hold_minutes: number; manual_expires_at: Partial<Record<DeviceId, string | null>>;
  pending: { command_id: string; schedule_id: string; device_id: DeviceId }[]; persistence: string }
const ids = Object.keys(DEVICES) as DeviceId[]

export function SchedulesPanel() {
  const [view, setView] = useState<ScheduleView | null>(null)
  const [drafts, setDrafts] = useState<Record<string, Schedule>>({})
  const [newName, setNewName] = useState('')
  const [newTime, setNewTime] = useState('18:00')
  const [newDevice, setNewDevice] = useState<DeviceId>('living-room-lamp')
  const [newDesired, setNewDesired] = useState(true)
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [duration, setDuration] = useState<number | null>(null)
  const refresh = useCallback(async () => {
    try {
      const data = await request('/api/schedules') as ScheduleView
      if (Array.isArray(data?.schedules) && typeof data.manual_hold_minutes === 'number') { setView(data); setDuration((previous) => previous ?? data.manual_hold_minutes) }
    } catch { setFeedback('Jadwal belum tersedia dari backend.') }
  }, [])
  useEffect(() => {
    const first = window.setTimeout(() => { void refresh() }, 0)
    const timer = window.setInterval(() => { void refresh() }, 8000)
    return () => { window.clearTimeout(first); window.clearInterval(timer) }
  }, [refresh])
  const mutate = async (path: string, method: string, body?: object) => {
    if (busy) return
    setBusy(true); setFeedback(null)
    try {
      await request(path, { method, ...(body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}) })
      await refresh()
      setFeedback('Pengaturan jadwal tersimpan. Tindakan perangkat tetap menunggu ack ESP32 saat waktunya tiba.')
    } catch (error) { setFeedback(error instanceof Error ? error.message : 'Jadwal gagal disimpan') }
    finally { setBusy(false) }
  }
  return <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div><h3 className="text-lg font-semibold">Jadwal harian</h3><p className="mt-1 text-sm text-slate-500">Jadwal hanya mengikuti jam virtual. Prioritas manual dapat membuat jadwal dilewati; alasannya dicatat di aktivitas. Publikasi perintah menunggu ack ESP32.</p></div>
    <div className="flex flex-wrap items-end gap-2 text-sm"><label>Durasi prioritas manual (menit; 0 = permanen)<input type="number" min="0" max="1440" step="1" value={duration ?? 30} onChange={(event) => setDuration(Number(event.target.value))} className="mt-1 block w-32 rounded border border-slate-300 px-2 py-1.5" /></label><button type="button" disabled={busy || duration === null || !Number.isInteger(duration) || duration < 0 || duration > 1440} onClick={() => void mutate('/api/schedules/manual-duration', 'PUT', { minutes: duration })} className="rounded bg-green-700 px-3 py-1.5 text-white disabled:opacity-50">Simpan durasi</button></div>
    {feedback && <p role="status" className="text-sm text-slate-600">{feedback}</p>}
    <div className="grid gap-3">{view?.schedules.map((entry) => {
      const draft = drafts[entry.id] ?? entry
      return <div key={entry.id} className="rounded-xl border border-slate-200 p-3">
        <div className="flex flex-wrap gap-2"><input aria-label="Nama jadwal" value={draft.name} onChange={(event) => setDrafts((old) => ({ ...old, [entry.id]: { ...draft, name: event.target.value } }))} className="min-w-0 flex-1 rounded border border-slate-300 px-2 py-1.5 text-sm" />
          <input aria-label="Waktu jadwal" type="time" value={draft.time} onChange={(event) => setDrafts((old) => ({ ...old, [entry.id]: { ...draft, time: event.target.value } }))} className="rounded border border-slate-300 px-2 py-1.5 text-sm" />
          <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={draft.enabled} onChange={(event) => setDrafts((old) => ({ ...old, [entry.id]: { ...draft, enabled: event.target.checked } }))} />Aktif</label></div>
        <div className="mt-2 flex flex-wrap gap-2">{ids.map((id) => <label key={id} className="rounded bg-slate-50 px-2 py-1 text-xs"><input type="checkbox" checked={id in draft.devices} onChange={(event) => setDrafts((old) => { const devices = { ...draft.devices }; if (event.target.checked) devices[id] = true; else delete devices[id]; return { ...old, [entry.id]: { ...draft, devices } } })} /> {DEVICES[id].name} {id in draft.devices && <select aria-label={'Aksi ' + DEVICES[id].name} value={draft.devices[id] ? 'on' : 'off'} onChange={(event) => setDrafts((old) => ({ ...old, [entry.id]: { ...draft, devices: { ...draft.devices, [id]: event.target.value === 'on' } } }))} className="ml-1 bg-white"><option value="on">ON</option><option value="off">OFF</option></select>}</label>)}</div>
        <div className="mt-3 flex gap-2"><button type="button" disabled={busy || !draft.name.trim() || Object.keys(draft.devices).length === 0} onClick={() => void mutate('/api/schedules/' + entry.id, 'PUT', { name: draft.name, time: draft.time, devices: draft.devices, enabled: draft.enabled })} className="rounded-lg bg-green-700 px-3 py-1.5 text-xs text-white disabled:opacity-50">Simpan</button>
          <button type="button" disabled={busy} onClick={() => void mutate('/api/schedules/' + entry.id, 'DELETE')} className="rounded-lg border border-red-200 px-3 py-1.5 text-xs text-red-700 disabled:opacity-50">Hapus</button></div>
      </div>
    })}</div>
    <form className="rounded-xl bg-slate-50 p-4" onSubmit={(event) => { event.preventDefault(); void mutate('/api/schedules', 'POST', { name: newName, time: newTime, devices: { [newDevice]: newDesired }, enabled: true }); setNewName('') }}>
      <p className="mb-2 text-sm font-medium">Tambah jadwal</p><div className="flex flex-wrap gap-2"><input aria-label="Nama jadwal baru" placeholder="Nama jadwal" value={newName} onChange={(event) => setNewName(event.target.value)} className="min-w-0 flex-1 rounded border border-slate-300 px-2 py-1.5 text-sm" />
        <input aria-label="Waktu baru" type="time" value={newTime} onChange={(event) => setNewTime(event.target.value)} className="rounded border border-slate-300 px-2 py-1.5 text-sm" />
        <select aria-label="Perangkat baru" value={newDevice} onChange={(event) => setNewDevice(event.target.value as DeviceId)} className="min-w-0 rounded border border-slate-300 bg-white px-2 py-1.5 text-sm">{ids.map((id) => <option key={id} value={id}>{DEVICES[id].name}</option>)}</select>
        <select aria-label="Aksi baru" value={newDesired ? 'on' : 'off'} onChange={(event) => setNewDesired(event.target.value === 'on')} className="rounded border border-slate-300 bg-white px-2 py-1.5 text-sm"><option value="on">ON</option><option value="off">OFF</option></select>
        <button type="submit" disabled={busy || !newName.trim()} className="rounded bg-green-700 px-3 py-1.5 text-sm text-white disabled:opacity-50">Tambah</button></div>
    </form>
    {view && <div className="text-xs text-slate-600">Prioritas manual: {view.manual_holds.length ? view.manual_holds.join(', ') : 'tidak ada'} · Prioritas jadwal: {view.schedule_holds.length ? view.schedule_holds.join(', ') : 'tidak ada'} · Menunggu ack: {view.pending.length}</div>}
    {view && [...new Set([...view.manual_holds, ...view.schedule_holds])].length > 0 && <div className="flex flex-wrap gap-2">{[...new Set([...view.manual_holds, ...view.schedule_holds])].map((id) => <button key={id} type="button" disabled={busy} onClick={() => void mutate('/api/schedules/release/' + id, 'POST')} className="rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-50">Lepas prioritas {DEVICES[id].shortName} · {DEVICES[id].roomId}</button>)}<button type="button" disabled={busy} onClick={() => { if (window.confirm('Lepaskan seluruh prioritas? Status perangkat tidak berubah dan otomasi sensor tidak diaktifkan.')) void mutate('/api/schedules/release-all', 'POST') }} className="rounded border border-amber-300 px-2 py-1 text-xs disabled:opacity-50">Lepaskan Semua Prioritas</button></div>}
    <p className="text-xs text-slate-500">Melepas prioritas tidak menyalakan atau mematikan perangkat, dan tidak mengaktifkan otomasi sensor. Atur mode otomasi secara terpisah.</p>
  </section>
}
