import { useState } from 'react'
import { Activity, BarChart3, CircleAlert, Clock3, PlugZap, Settings2, Wallet } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DEVICES, ROOMS } from './lib/contract'
import type { DeviceId } from './lib/contract'
import type { AutomationConfig } from './lib/energy'
import type { useEnergy } from './hooks/useEnergy'

type Energy = ReturnType<typeof useEnergy>
const number = (value: number, digits = 3) => new Intl.NumberFormat('id-ID', { maximumFractionDigits: digits }).format(value)
const money = (value: number) => 'Rp' + number(value, 2)
const card = 'min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm'

function TariffForm({ initial, energy }: { initial: number; energy: Energy }) {
  const [value, setValue] = useState(String(initial))
  const [message, setMessage] = useState('')
  const parsed = Number(value)
  const valid = value.trim() !== '' && Number.isFinite(parsed) && parsed >= 0 && parsed <= 1_000_000
  return <form className={card} onSubmit={(event) => { event.preventDefault(); if (valid) void energy.saveTariff(parsed).then((ok) => setMessage(ok ? 'Tarif simulasi tersimpan.' : 'Gagal menyimpan tarif.')) }}>
    <h3 className="flex items-center gap-2 font-semibold"><Settings2 size={18} className="text-green-700" />Tarif listrik simulasi</h3>
    <p className="mt-2 text-sm text-slate-500">Tarif ini dapat diubah dan bukan tarif resmi PLN.</p>
    <div className="mt-4 flex flex-wrap items-end gap-2"><label className="text-sm text-slate-600">Rupiah per kWh<input type="number" min="0" max="1000000" step="0.01" value={value} onChange={(event) => setValue(event.target.value)} className="mt-1 block w-44 rounded-xl border border-slate-300 px-3 py-2 text-slate-900" /></label>
      <button type="submit" disabled={!valid || energy.saving} className="rounded-xl bg-green-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">Simpan tarif</button></div>
    {message && <p role="status" className="mt-2 text-sm text-slate-600">{message}</p>}
  </form>
}

export function EnergyPage({ energy, mqttConnected, sensorMode }: { energy: Energy; mqttConnected: boolean; sensorMode: 'live' | 'simulation' | 'unknown' }) {
  const [chosen, setChosen] = useState<'live' | 'simulation' | null>(null)
  const selected = chosen ?? (sensorMode === 'simulation' ? 'simulation' : 'live')
  const snapshot = selected === 'simulation' ? energy.virtual ? {
    summary: energy.virtual.summary, history: energy.virtual.history.points,
    devices: energy.virtual.breakdown.devices, rooms: energy.virtual.breakdown.rooms,
    settings: { tariff_rp_per_kwh: energy.virtual.summary.tariff_rp_per_kwh },
  } : null : energy.data
  const displayError = selected === 'simulation' ? energy.virtualError : energy.error
  const summary = snapshot?.summary
  const chart = snapshot?.history.filter((point) => point.bucket_start.slice(0, 10) === summary?.date).map((point) => ({
    hour: new Date(point.bucket_start).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Jakarta' }),
    kwh: point.energy_kwh,
  })) ?? []
  const metric = (title: string, value: string, detail: string, Icon: typeof PlugZap) => <section className={card}><span className="flex items-center justify-between gap-2 text-sm text-slate-500">{title}<Icon size={19} className="text-green-700" /></span><p className="mt-5 text-2xl font-semibold sm:text-3xl">{value}</p><p className="mt-2 text-xs text-slate-500">{detail}</p></section>
  return <div className="space-y-6"><div><p className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-green-700">Manajemen energi</p><h2 className="text-2xl font-semibold">Estimasi pemakaian energi</h2><p className="mt-2 text-sm text-slate-500">Dihitung dari status perangkat terkonfirmasi dan waktu penerimaan backend. Hari ini mengikuti WIB.</p></div>
    <div className="flex flex-wrap gap-2" role="group" aria-label="Pilih ledger energi"><button type="button" onClick={() => setChosen('live')} aria-pressed={selected === 'live'} className={'rounded-lg px-4 py-2 text-sm ' + (selected === 'live' ? 'bg-green-700 text-white' : 'border border-slate-300 bg-white')}>Energi Langsung</button><button type="button" onClick={() => setChosen('simulation')} aria-pressed={selected === 'simulation'} className={'rounded-lg px-4 py-2 text-sm ' + (selected === 'simulation' ? 'bg-green-700 text-white' : 'border border-slate-300 bg-white')}>Energi Simulasi</button><span className="self-center text-xs text-slate-500">ESP32 saat ini: {sensorMode === 'simulation' ? 'Simulasi' : sensorMode === 'live' ? 'Langsung' : 'belum terkonfirmasi'}</span></div>
    <p className="text-xs text-slate-500">Ledger Langsung memakai waktu backend; ledger Simulasi memakai jam virtual yang berjalan. Riwayat terpisah dan perkiraan ini hanya menghitung interval terkonfirmasi.</p>
    {energy.loading && <p role="status" className={card}>Memuat data energi…</p>}
    {displayError && <p role="alert" className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"><CircleAlert size={18} />{displayError}. Angka terakhir mungkin sudah lama.</p>}
    {!energy.loading && !snapshot && <p className={card}>Data energi belum tersedia. Periksa backend lokal.</p>}
    {summary && <><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {metric('Daya aktif perkiraan', mqttConnected && !displayError && summary.current_power_w !== null ? number(summary.current_power_w, 0) + ' W' : '—', summary.power_coverage === 'complete' && mqttConnected ? 'Semua ruang memiliki telemetri segar' : 'Cakupan ' + summary.fresh_rooms + '/3 ruang; daya tidak lengkap', PlugZap)}
      {metric('Konsumsi hari ini', number(summary.today_kwh, 6) + ' kWh', 'Estimasi dari interval yang diketahui', BarChart3)}
      {metric('Biaya hari ini', money(summary.today_cost_rp), 'Tarif simulasi ' + money(summary.tariff_rp_per_kwh) + '/kWh', Wallet)}
      {metric('Interval tidak diketahui', number(summary.unknown_device_seconds, 0) + ' dtk', summary.unknown_intervals + ' interval perangkat sejak ledger dimulai; tidak dihitung', Clock3)}
    </div>
    {(summary.power_coverage !== 'complete' || !mqttConnected) && <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">{!mqttConnected ? 'MQTT terputus. Daya saat ini tidak tersedia.' : 'Sebagian ruang tidak memiliki telemetri segar. Daya saat ini hanya mencakup ruang yang tersedia.'} Riwayat yang ditampilkan adalah estimasi tersimpan.</div>}
    {summary.persistence === 'error' && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">Penyimpanan energi lokal bermasalah.</p>}
    <div className="grid gap-4 xl:grid-cols-2"><section className={card}><h3 className="font-semibold">Konsumsi per jam</h3><p className="mt-1 text-xs text-slate-500">Hanya jam dengan energi terhitung; jam kosong tidak dibuat-buat.</p>
      {chart.length ? <div className="mt-5 h-60 min-w-0" role="img" aria-label="Grafik konsumsi energi per jam hari ini"><ResponsiveContainer width="100%" height="100%"><BarChart data={chart} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}><CartesianGrid stroke="#e2e8f0" vertical={false} strokeDasharray="3 3" /><XAxis dataKey="hour" tick={{ fontSize: 11 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip formatter={(value) => [typeof value === 'number' ? number(value, 6) + ' kWh' : '—', 'Energi']} /><Bar dataKey="kwh" fill="#15803d" radius={[4, 4, 0, 0]} isAnimationActive={false} /></BarChart></ResponsiveContainer></div> : <div className="mt-5 grid h-60 place-items-center rounded-xl bg-slate-50 p-5 text-center text-sm text-slate-500">Belum ada interval pemakaian yang cukup untuk grafik.</div>}
    </section><section className={card}><h3 className="font-semibold">Per ruangan</h3><div className="mt-4 divide-y divide-slate-100">{snapshot?.rooms.map((room) => <div key={room.room_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"><span className="font-medium">{ROOMS[room.room_id].name}</span><span className="text-slate-600">{number(room.today_kwh, 6)} kWh · {money(room.today_cost_rp)}</span></div>)}</div></section></div>
    <section className={card}><h3 className="font-semibold">Per perangkat</h3><div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{snapshot?.devices.map((device) => <div key={device.device_id} className="rounded-xl border border-slate-100 bg-slate-50 p-4"><p className="font-medium">{DEVICES[device.device_id].name}</p><p className="mt-1 text-xs text-slate-500">{device.rated_power_w} W · {device.is_on === null ? 'Status tidak tersedia' : device.is_on ? 'Menyala' : 'Mati'}</p><p className="mt-4 text-lg font-semibold">{number(device.today_kwh, 6)} kWh</p><p className="mt-1 text-xs text-slate-500">Hari ini: {number(device.today_duration_seconds, 0)} detik terhitung · {money(device.today_cost_rp)}</p></div>)}</div></section>
    <TariffForm key={snapshot?.settings.tariff_rp_per_kwh} initial={snapshot?.settings.tariff_rp_per_kwh ?? 1500} energy={energy} />
    </>}
  </div>
}

function AutomationForm({ initial, energy }: { initial: AutomationConfig; energy: Energy }) {
  const [config, setConfig] = useState(initial)
  const [message, setMessage] = useState('')
  const setRule = (key: keyof AutomationConfig['rules'], raw: string) => setConfig((current) => ({ ...current, rules: { ...current.rules, [key]: Number(raw) } }))
  const rules = config.rules
  const valid = Object.values(rules).every((value) => Number.isFinite(value)) && rules.lamp_on_lux_below >= 0 && rules.lamp_on_lux_below < rules.lamp_off_lux_above && rules.lamp_off_lux_above <= 100000 && rules.cooling_off_c_at_most < rules.cooling_on_c_at_least && rules.cooling_off_c_at_most >= -40 && rules.cooling_on_c_at_least <= 80 && Number.isInteger(rules.cooldown_seconds) && rules.cooldown_seconds >= 5 && rules.cooldown_seconds <= 3600
  const field = (label: string, key: keyof AutomationConfig['rules'], unit: string) => <label className="text-sm text-slate-600">{label}<span className="mt-1 flex items-center gap-2"><input type="number" step={key === 'cooldown_seconds' ? 1 : 'any'} value={rules[key]} onChange={(event) => setRule(key, event.target.value)} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-slate-900" /><span>{unit}</span></span></label>
  return <form className={card} onSubmit={(event) => { event.preventDefault(); if (valid) void energy.saveAutomation(config).then((ok) => setMessage(ok ? 'Otomasi tersimpan.' : 'Gagal menyimpan otomasi.')) }}><h3 className="font-semibold">Otomasi berbasis aturan</h3><p className="mt-2 text-sm text-slate-500">Nonaktif secara bawaan. Aktifkan sistem dan pilih mode otomatis pada perangkat di halaman Perangkat.</p>
    <label className="mt-5 flex items-center gap-3 text-sm font-medium"><input type="checkbox" checked={config.enabled} onChange={(event) => setConfig({ ...config, enabled: event.target.checked })} className="h-4 w-4 accent-green-700" />Aktifkan otomasi</label>
    <div className="mt-5 grid gap-4 sm:grid-cols-2">{field('Lampu ON: gerakan dan cahaya di bawah', 'lamp_on_lux_below', 'lux')}{field('Lampu OFF: cahaya di atas', 'lamp_off_lux_above', 'lux')}{field('Pendingin ON: gerakan dan suhu minimal', 'cooling_on_c_at_least', '°C')}{field('Pendingin OFF: suhu maksimal', 'cooling_off_c_at_most', '°C')}{field('Jeda antarperintah perangkat', 'cooldown_seconds', 'detik')}</div>
    <p className="mt-4 text-xs text-slate-500">Ketiadaan gerakan tidak pernah mematikan perangkat. Perintah hanya dikirim saat MQTT dan telemetri segar.</p><button type="submit" disabled={!valid || energy.saving} className="mt-4 rounded-xl bg-green-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">Simpan aturan</button>{!valid && <p role="alert" className="mt-2 text-xs text-red-700">Periksa ambang ON/OFF dan jeda perintah.</p>}{message && <p role="status" className="mt-2 text-sm">{message}</p>}
  </form>
}

export function AutomationSettings({ energy }: { energy: Energy }) {
  const data = energy.data
  return <div className="grid gap-4 xl:grid-cols-2"><div>{data && <AutomationForm key={JSON.stringify(data.automation.rules) + data.automation.enabled} initial={data.automation} energy={energy} />}</div><section className={card}><h3 className="flex items-center gap-2 font-semibold"><Activity size={18} className="text-green-700" />Aktivitas terbaru</h3>{data?.activity.length ? <div className="mt-4 max-h-80 divide-y divide-slate-100 overflow-auto">{data.activity.map((event) => <div key={event.id} className="py-3 text-sm"><p>{event.message}</p><p className="mt-1 text-xs text-slate-500">{new Date(event.at_utc).toLocaleString('id-ID')} · {event.device_id ? DEVICES[event.device_id]?.name ?? event.device_id : event.kind}</p></div>)}</div> : <p className="mt-4 text-sm text-slate-500">Belum ada aktivitas.</p>}</section></div>
}

export function DeviceMode({ id, energy }: { id: DeviceId; energy: Energy }) {
  const mode = energy.data?.automation.modes[id]
  return <div className="mt-3 flex flex-wrap items-center gap-2 text-xs"><span className="text-slate-500">Mode</span><button type="button" disabled={!mode || energy.saving} onClick={() => { if (mode) void energy.setMode(id, mode === 'automatic' ? 'manual' : 'automatic') }} className={'rounded-full border px-3 py-1 font-medium disabled:opacity-50 ' + (mode === 'automatic' ? 'border-green-200 bg-green-50 text-green-800' : 'border-slate-200 bg-white text-slate-600')}>{mode === 'automatic' ? 'Otomatis' : 'Manual'}</button>{energy.data?.automation.pending_devices.includes(id) && <span className="text-amber-700">Menunggu ack</span>}</div>
}
