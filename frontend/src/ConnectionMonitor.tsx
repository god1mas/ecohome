import { useCallback, useEffect, useState } from 'react'
import { getCommandAck, postCommand, request } from './lib/api'
import { postClockCommand, postSensorCommand, waitSensorAck } from './lib/simulation'
import { DEVICES, ROOM_IDS, ROOMS } from './lib/contract'
import type { RoomId } from './lib/contract'
import type { useEcoHome } from './hooks/useEcoHome'
import type { useSimulation } from './hooks/useSimulation'

type Home = ReturnType<typeof useEcoHome>
type Simulation = ReturnType<typeof useSimulation>
type Room = { room_id: RoomId; fresh: boolean; age_seconds: number | null; received_at_utc: string | null;
  sequence: number | null; sensor_mode: string | null; sensor_sources: Record<string, string> | null }
type Command = { command_id: string; status: 'pending' | 'confirmed' | 'rejected' | 'timeout'; device_id?: string;
  operation?: string; ack_at_utc: string | null }
type Monitor = { mqtt: { connection: string; expected_subscriptions: number; confirmed_subscriptions: string[]; failed_subscriptions: string[] };
  websocket_clients: number; rooms: Room[]; commands: { device_commands: Command[]; sensor_commands: Command[] };
  activity: { id: string; at_utc: string; kind: string; message: string; command_id: string | null }[] }
const panel = 'rounded-2xl border border-slate-200 bg-white p-5 shadow-sm'

export function ConnectionMonitor({ home, simulation }: { home: Home; simulation: Simulation }) {
  const [monitor, setMonitor] = useState<Monitor | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<string | null>(null)
  const refresh = useCallback(async () => {
    try {
      const data = await request('/api/monitor') as Monitor
      if (!Array.isArray(data?.rooms) || data.rooms.length !== 3 || !data.mqtt || !data.commands) throw new Error('Respons monitor tidak valid')
      setMonitor(data); setError(null)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Monitor tidak tersedia') }
  }, [])
  useEffect(() => { const first = window.setTimeout(() => { void refresh() }, 0)
    const timer = window.setInterval(() => { void refresh() }, 5000)
    return () => { window.clearTimeout(first); window.clearInterval(timer) }
  }, [refresh])
  const ready = home.mqttConnected && home.liveRooms.length === 3 && simulation.state?.mode === 'simulation' && simulation.state.confirmed && !busy
  const sensor = async (room_id: RoomId, key: 'temperature_c' | 'light_lux' | 'motion_detected', value: number | boolean) => {
    const id = await postSensorCommand({ operation: 'set', room_id, sensor: key, value })
    await waitSensorAck(id)
  }
  const waitDevice = async (id: string) => {
    for (let attempt = 0; attempt < 20; attempt++) {
      const ack = await getCommandAck(id)
      if (ack) { if (ack.command_id !== id || ack.device_id !== 'living-room-lamp' || !ack.is_on || !ack.ok) throw new Error('Ack lampu tidak sesuai'); return }
      await new Promise((resolve) => window.setTimeout(resolve, 600))
    }
    throw new Error('Ack lampu tidak diterima')
  }
  const preset = async (name: string) => {
    if (busy) return
    if (name === 'offline') { setResult('Jeda simulasi Wokwi secara manual sedikitnya 20 detik. Pastikan tiga ruang menjadi stale dan kontrol nonaktif; lanjutkan Wokwi untuk menguji pemulihan. Tidak ada koneksi palsu yang dibuat.'); return }
    if (!ready) { setResult('Butuh Mode Simulasi ESP32, MQTT tersambung, dan tiga ruang segar.'); return }
    setBusy(true); setResult(null)
    try {
      const day = (simulation.clock?.virtual_now ?? simulation.clock?.now ?? new Date().toISOString()).slice(0, 10)
      if (name === 'morning' || name === 'evening' || name === 'bedtime') {
        const time = name === 'morning' ? '05:50' : name === 'evening' ? '17:55' : '20:55'
        await postClockCommand({ action: 'pause' })
        await postClockCommand({ action: 'seek', at: `${day}T${time}:00+07:00` })
        await postClockCommand({ action: 'speed', speed: name === 'morning' ? 1 : 60 })
        setResult(`Jam virtual diatur ke ${time} WIB. ${name === 'morning' ? 'Tekan Putar pada jam kamar saat siap.' : 'Tekan Putar pada jam kamar untuk melewati jadwal; cek ack perangkat dan LED.'}`)
      } else if (name === 'hot') {
        await sensor('living-room', 'temperature_c', 35)
        await sensor('living-room', 'motion_detected', true)
        setResult('ESP32 mengonfirmasi suhu 35°C dan gerakan. Tunggu telemetri efektif; otomasi hanya bekerja bila diaktifkan.')
      } else if (name === 'waste') {
        await sensor('living-room', 'light_lux', 900)
        await sensor('living-room', 'motion_detected', false)
        const published = await postCommand('living-room-lamp', true)
        await waitDevice(published.command_id)
        await request('/api/schedules/release/living-room-lamp', { method: 'POST' })
        setResult('ESP32 mengonfirmasi lampu ON dan override cahaya terang. Prioritas manual dilepas untuk memungkinkan saran AI. Tunggu telemetri baru; model sintetis dapat menghasilkan saran yang perlu Anda setujui.')
      }
      await Promise.all([simulation.refresh(), refresh()])
    } catch (cause) { setResult('Preset gagal atau sebagian selesai: ' + (cause instanceof Error ? cause.message : 'tidak diketahui') + '. Periksa telemetri dan status ack sebelum melanjutkan.') }
    finally { setBusy(false) }
  }
  const commands = [...(monitor?.commands.device_commands ?? []), ...(monitor?.commands.sensor_commands ?? [])]
    .sort((a, b) => (b.ack_at_utc ?? '').localeCompare(a.ack_at_utc ?? '')).slice(0, 12)
  return <div className="space-y-5"><section className={panel}><h3 className="text-lg font-semibold">Monitor koneksi IoT</h3><p className="mt-1 text-sm text-slate-500">Koneksi broker dan telemetri ESP32 ditampilkan terpisah. Visual ruangan mengikuti ack/perangkat terkonfirmasi.</p>
    {error && <p role="alert" className="mt-3 text-sm text-amber-700">{error}</p>}
    <div className="mt-4 grid gap-2 text-sm sm:grid-cols-2 lg:grid-cols-4"><p>API: <b>{home.backendOnline ? 'terhubung' : 'terputus'}</b></p><p>MQTT: <b>{monitor?.mqtt.connection ?? 'tidak tersedia'}</b></p><p>ESP32: <b>{home.liveRooms.length}/3 ruang segar</b></p><p>WebSocket: <b>{home.socketConnected ? 'terhubung' : 'terputus'}</b></p><p>Langganan: <b>{monitor?.mqtt.confirmed_subscriptions.length ?? 0}/{monitor?.mqtt.expected_subscriptions ?? '—'}</b></p><p>Klien WebSocket: <b>{monitor?.websocket_clients ?? '—'}</b></p><p>Simulasi: <b>{simulation.state?.mode === 'simulation' ? 'terkonfirmasi' : `menunggu ESP32 (${simulation.state?.mode ?? 'unknown'})`}</b></p><p>Sinkronisasi: <b>{home.liveRooms.length === 3 && home.mqttConnected ? 'telemetri segar' : 'ditangguhkan'}</b></p></div>
    {monitor?.mqtt.failed_subscriptions.length ? <p role="alert" className="mt-2 text-sm text-red-700">Langganan gagal: {monitor.mqtt.failed_subscriptions.join(', ')}</p> : null}
    <div className="mt-4 grid gap-3 lg:grid-cols-3">{ROOM_IDS.map((id) => { const row = monitor?.rooms.find((item) => item.room_id === id)
      return <div key={id} className="rounded-xl bg-slate-50 p-3 text-xs"><b>{ROOMS[id].name}</b><p className="mt-1">{row?.fresh && home.liveRooms.includes(id) ? 'Segar' : 'Stale/offline'} · seq {row?.sequence ?? '—'} · {row?.age_seconds ?? '—'} detik</p><p>{row?.received_at_utc ? new Date(row.received_at_utc).toLocaleString('id-ID') : 'Belum ada telemetry'}</p><p className="mt-1">Sumber: {row?.sensor_mode ?? 'tidak diketahui'}</p><p>{row?.sensor_sources ? Object.entries(row.sensor_sources).map(([key,value]) => `${key}: ${value}`).join(' · ') : 'Sumber sensor belum tersedia'}</p></div> })}</div>
  </section><section className={panel}><h3 className="font-semibold">ID perintah dan ack ESP32</h3><div className="mt-3 max-h-60 divide-y overflow-auto text-xs">{commands.length ? commands.map((row) => <div key={row.command_id} className="flex flex-wrap justify-between gap-2 py-2"><span className="break-all">{row.command_id} · {row.device_id && row.device_id in DEVICES ? DEVICES[row.device_id as keyof typeof DEVICES].name : row.operation}</span><b>{row.status}</b></div>) : <p>Belum ada perintah dalam memori backend ini.</p>}</div><h4 className="mt-4 font-medium">Aktivitas terbaru</h4><div className="mt-2 max-h-52 divide-y overflow-auto text-xs">{monitor?.activity.length ? monitor.activity.slice(0, 12).map((item) => <p key={item.id} className="py-2">{new Date(item.at_utc).toLocaleString('id-ID')} · {item.kind} · {item.message}</p>) : <p>Belum ada aktivitas.</p>}</div></section>
    <section className={panel}><h3 className="font-semibold">Skenario demonstrasi</h3><p className="mt-1 text-xs text-slate-500">Preset sensor melewati MQTT dan menunggu ack ESP32. Jam virtual diatur di backend. Keberhasilan akhir tetap harus diperiksa dari telemetri, ack perangkat, dan LED Wokwi.</p><div className="mt-4 flex flex-wrap gap-2">{[['morning','Pagi 05:50'],['hot','Siang panas'],['evening','Sore 17:55'],['bedtime','Malam 20:55'],['waste','Potensi boros'],['offline','Uji offline']] .map(([key,label]) => <button key={key} type="button" disabled={busy || (key !== 'offline' && !ready)} onClick={() => void preset(key)} className="rounded-lg border border-green-200 bg-green-50 px-3 py-2 text-xs text-green-800 disabled:opacity-50">{label}</button>)}</div>{busy && <p role="status" className="mt-2 text-xs">Menunggu konfirmasi backend/ESP32…</p>}{result && <p role="status" className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">{result}</p>}</section>
  </div>
}
