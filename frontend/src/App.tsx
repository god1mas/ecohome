
import { useState } from 'react'
import { Activity, BarChart3, CircleAlert, Clock3, Droplets, Fan, House, Leaf, Lightbulb, PlugZap, Radio, Server, Settings2, Snowflake, Sparkles, Sun, Thermometer, Wifi } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { API_BASE_URL } from './config'
import { useEcoHome } from './hooks/useEcoHome'
import { useEnergy } from './hooks/useEnergy'
import { useAdvisor } from './hooks/useAdvisor'
import { usePriorities } from './hooks/usePriorities'
import { useSimulation } from './hooks/useSimulation'
import { SimulationPanel } from './SimulationPanel'
import { SchedulesPanel } from './SchedulesPanel'
import { RoomExperience } from './RoomExperience'
import { HeaderClockControls } from './HeaderClockControls'
import { ConnectionMonitor } from './ConnectionMonitor'
import { AdvisorPage } from './AdvisorPage'
import { AutomationSettings, DeviceMode, EnergyPage } from './EnergyViews'
import { DEVICES, ROOM_IDS, ROOMS, sampleAgeSeconds } from './lib/contract'
import type { DeviceId, RoomId, Telemetry } from './lib/contract'

type Page = 'dashboard' | 'rooms' | 'devices' | 'energy' | 'advisor' | 'settings'
type Data = ReturnType<typeof useEcoHome>
const navigation = [
  { id: 'dashboard', label: 'Dashboard', mobileLabel: 'Beranda', icon: House },
  { id: 'rooms', label: 'Simulasi Rumah', mobileLabel: 'Rumah', icon: House },
  { id: 'devices', label: 'Perangkat', mobileLabel: 'Perangkat', icon: PlugZap },
  { id: 'energy', label: 'Energi', mobileLabel: 'Energi', icon: BarChart3 },
  { id: 'advisor', label: 'AI Advisor', mobileLabel: 'AI', icon: Sparkles },
  { id: 'settings', label: 'Pengaturan', mobileLabel: 'Setelan', icon: Settings2 },
] as const
const roomColors: Record<RoomId, string> = { 'living-room': '#15803d', bedroom: '#0f766e', kitchen: '#d97706' }
const format = (value: number, digits = 1) => new Intl.NumberFormat('id-ID', { maximumFractionDigits: digits }).format(value)
const sampleOf = (data: Data, id: RoomId) => data.samples[id] ?? null
function ageText(sample: Telemetry | null, now: number) {
  const age = sampleAgeSeconds(sample, now)
  return age === null ? 'Belum ada data' : age < 60 ? Math.floor(age) + ' detik lalu' : Math.floor(age / 60) + ' menit lalu'
}
function Dot({ on }: { on: boolean }) {
  return <span aria-hidden="true" className={'inline-block h-2 w-2 shrink-0 rounded-full ' + (on ? 'bg-green-700' : 'bg-slate-400')} />
}
function StatusPills({ data }: { data: Data }) {
  return <div className="flex flex-wrap gap-2 text-xs font-medium text-slate-700">
    <span className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5"><Dot on={data.backendOnline} />API {data.backendOnline ? 'terhubung' : 'terputus'}</span>
    <span className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5"><Dot on={data.mqttConnected} />MQTT {data.mqttConnected ? 'terhubung' : 'terputus'}</span>
    <span className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5"><Dot on={data.liveRooms.length === 3} />IoT {data.liveRooms.length}/3 ruang aktif</span>
  </div>
}
function Navigation({ page, setPage }: { page: Page; setPage: (page: Page) => void }) {
  return <>
    <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col border-r border-slate-200 bg-white px-4 py-7 lg:flex">
      <div className="flex items-center gap-3 px-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-green-700 text-white"><Leaf size={22} /></span><div><b className="text-lg tracking-tight">EcoHome</b><p className="text-xs text-slate-500">Rumah lebih cerdas</p></div></div>
      <p className="mb-3 mt-12 px-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">Menu utama</p>
      <nav aria-label="Navigasi utama" className="space-y-1">{navigation.map(({ id, label, icon: Icon }) =>
        <button key={id} type="button" onClick={() => setPage(id)} aria-current={page === id ? 'page' : undefined}
          className={'flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm font-medium focus-visible:outline-2 focus-visible:outline-green-700 ' + (page === id ? 'bg-green-50 text-green-800' : 'text-slate-600 hover:bg-slate-50')}><Icon size={19} />{label}</button>)}</nav>
      <p className="mt-auto rounded-2xl border border-green-100 bg-green-50 p-4 text-xs leading-relaxed text-green-900">Pantau rumah dan kendalikan perangkat dari satu tempat.</p>
    </aside>
    <nav aria-label="Navigasi seluler" className="mobile-nav fixed inset-x-0 bottom-0 z-30 grid grid-cols-6 border-t border-slate-200 bg-white/95 px-1 pt-2 backdrop-blur lg:hidden">{navigation.map(({ id, label, mobileLabel, icon: Icon }) =>
      <button key={id} type="button" onClick={() => setPage(id)} aria-current={page === id ? 'page' : undefined}
        aria-label={label} className={'flex min-w-0 flex-col items-center gap-1 rounded-lg px-1 py-1.5 text-[10px] font-medium focus-visible:outline-2 focus-visible:outline-green-700 ' + (page === id ? 'text-green-800' : 'text-slate-500')}><Icon size={20} /><span className="max-w-full truncate">{mobileLabel}</span></button>)}</nav>
  </>
}
function Metric({ title, value, unit, detail, icon: Icon }: { title: string; value: string; unit?: string; detail: string; icon: typeof Thermometer }) {
  return <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="mb-5 flex items-center justify-between gap-2"><span className="text-sm text-slate-500">{title}</span><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-green-50 text-green-700"><Icon size={18} /></span></div>
    <p className="text-2xl font-semibold tracking-tight sm:text-3xl">{value}<span className="ml-1 text-base font-medium text-slate-500">{unit}</span></p><p className="mt-2 text-xs text-slate-500">{detail}</p>
  </section>
}
function Sensor({ icon: Icon, name, value }: { icon: typeof Thermometer; name: string; value: string }) {
  return <div className="rounded-xl bg-slate-50 p-3"><p className="flex items-center gap-2 text-xs text-slate-500"><Icon size={15} />{name}</p><p className="mt-2 text-base font-semibold text-slate-800">{value}</p></div>
}
function RoomCard({ id, data }: { id: RoomId; data: Data }) {
  const sample = sampleOf(data, id)
  const fresh = data.liveRooms.includes(id)
  const live = fresh ? sample : null
  const count = live?.devices.filter((device) => data.confirmedOn(device.device_id, live)).length ?? 0
  return <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="mb-5 flex items-start justify-between gap-2"><div><h3 className="text-lg font-semibold">{ROOMS[id].name}</h3><p className="mt-1 text-xs text-slate-500">{ageText(sample, data.now)}</p></div>
      <span className={'rounded-full px-2.5 py-1 text-xs font-medium ' + (fresh ? 'bg-green-50 text-green-800' : 'bg-slate-100 text-slate-600')}>{fresh ? 'Segar' : sample ? 'Data lama' : 'Belum ada data'}</span></div>
    <div className="grid grid-cols-2 gap-2.5">
      <Sensor icon={Thermometer} name="Suhu" value={live?.temperature_c == null ? '—' : format(live.temperature_c) + ' °C'} />
      <Sensor icon={Droplets} name="Kelembapan" value={live?.humidity_pct == null ? '—' : format(live.humidity_pct) + ' %'} />
      <Sensor icon={Sun} name="Cahaya" value={live?.light_lux == null ? '—' : format(live.light_lux, 0) + ' lx'} />
      <Sensor icon={Activity} name="Gerakan" value={live?.motion_detected == null ? '—' : live.motion_detected ? 'Terdeteksi' : 'Tidak ada'} />
    </div>
    <div className="mt-4 flex justify-between border-t border-slate-100 pt-4 text-sm"><span className="text-slate-500">Perangkat menyala</span><b>{fresh ? count + ' dari 2' : '—'}</b></div>
  </section>
}
function Trend({ data, field, title, unit }: { data: Data; field: 'temperature_c' | 'humidity_pct'; title: string; unit: string }) {
  const entries = data.history.slice(-60)
  const points = entries.map((sample) => ({
    time: new Date(sample.received_at_utc).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
    [sample.room_id]: sample[field],
  }))
  return <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <h3 className="font-semibold">{title}</h3><p className="mb-5 mt-1 text-xs text-slate-500">Sampel sesi ini saja · tanpa riwayat buatan</p>
    {ROOM_IDS.some((id) => entries.filter((sample) => sample.room_id === id && sample[field] !== null).length >= 2) ? <>
      <div className="h-56 w-full min-w-0" role="img" aria-label={'Grafik ' + title.toLowerCase() + ' dari telemetri yang diterima'}>
        <ResponsiveContainer width="100%" height="100%"><LineChart data={points} margin={{ top: 5, right: 6, left: -24, bottom: 0 }}>
          <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="time" tick={{ fontSize: 10 }} minTickGap={30} /><YAxis tick={{ fontSize: 10 }} unit={unit} domain={['auto', 'auto']} />
          <Tooltip formatter={(value) => [typeof value === 'number' ? format(value) + ' ' + unit : '—', title]} />
          {ROOM_IDS.map((id) => <Line key={id} type="monotone" dataKey={id} name={ROOMS[id].name} stroke={roomColors[id]} strokeWidth={2} dot={false} connectNulls isAnimationActive={false} />)}
        </LineChart></ResponsiveContainer>
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">{ROOM_IDS.map((id) =>
        <span key={id} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ backgroundColor: roomColors[id] }} />{ROOMS[id].name}</span>)}</div>
    </> : <div className="grid h-56 place-items-center rounded-xl bg-slate-50 px-5 text-center text-sm text-slate-500">Grafik muncul setelah sampel telemetri valid diterima.</div>}
  </section>
}
function Dashboard({ data, openDevices }: { data: Data; openDevices: () => void }) {
  const fresh = data.liveRooms.map((id) => sampleOf(data, id)).filter((sample): sample is Telemetry => sample !== null)
  const temps = fresh.flatMap((sample) => sample.temperature_c === null ? [] : [sample.temperature_c])
  const humidity = fresh.flatMap((sample) => sample.humidity_pct === null ? [] : [sample.humidity_pct])
  const power = fresh.reduce((sum, sample) => sum + sample.devices.reduce((total, device) =>
    total + (data.confirmedOn(device.device_id, sample) ? device.rated_power_w : 0), 0), 0)
  const average = (values: number[]) => values.length ? format(values.reduce((a, b) => a + b, 0) / values.length) : '—'
  return <div className="space-y-7">
    <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-green-700">Ringkasan rumah</p><h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">Selamat datang di EcoHome</h2><p className="mt-2 text-sm text-slate-500">Pantau kondisi rumah secara langsung dari ESP32.</p></div><button onClick={openDevices} className="rounded-xl bg-green-700 px-4 py-2.5 text-sm font-medium text-white hover:bg-green-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-green-700">Kelola perangkat</button></div>
    {data.loading && <div role="status" className="rounded-xl border border-slate-200 bg-white p-4 text-sm">Memuat data sistem…</div>}
    {data.error && <div role="alert" className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"><CircleAlert size={18} />{data.error}</div>}
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Metric icon={Thermometer} title="Rata-rata suhu" value={average(temps)} unit={temps.length ? '°C' : ''} detail={temps.length + ' ruang dengan sensor valid'} />
      <Metric icon={Droplets} title="Rata-rata kelembapan" value={average(humidity)} unit={humidity.length ? '%' : ''} detail={humidity.length + ' ruang dengan sensor valid'} />
      <Metric icon={PlugZap} title="Daya aktif perkiraan" value={fresh.length ? format(power, 0) : '—'} unit={fresh.length ? 'W' : ''} detail="Berdasarkan status perangkat terkonfirmasi" />
      <Metric icon={Radio} title="Ruang aktif" value={data.liveRooms.length + '/3'} detail="Telemetri terbaru ≤ 15 detik" />
    </div>
    <div><h2 className="mb-4 text-lg font-semibold">Kondisi ruangan</h2><div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{ROOM_IDS.map((id) => <RoomCard key={id} id={id} data={data} />)}</div></div>
    <div><h2 className="mb-4 text-lg font-semibold">Tren telemetri</h2><div className="grid gap-4 xl:grid-cols-2"><Trend data={data} field="temperature_c" title="Suhu ruangan" unit="°C" /><Trend data={data} field="humidity_pct" title="Kelembapan ruangan" unit="%" /></div></div>
  </div>
}
function DeviceCard({ id, data, energy, priorities, simulationReady }: { id: DeviceId; data: Data; energy: ReturnType<typeof useEnergy>; priorities: ReturnType<typeof usePriorities>; simulationReady: boolean }) {
  const device = DEVICES[id]
  const sample = sampleOf(data, device.roomId)
  const fresh = data.liveRooms.includes(device.roomId)
  const state = fresh ? data.confirmedOn(id, sample) : null
  const pending = data.pending[id]
  const disabled = !fresh || !data.mqttConnected || !simulationReady || Boolean(pending)
  const Icon = device.kind === 'lamp' ? Lightbulb : device.kind === 'ac' ? Snowflake : Fan
  const reason = !data.mqttConnected ? 'MQTT terputus' : !fresh ? 'Telemetri ruang tidak segar' : !simulationReady ? 'Menunggu Mode Simulasi ESP32' : pending ? 'Menunggu konfirmasi ESP32' : null
  return <div className="flex min-w-0 items-start gap-3 rounded-xl border border-slate-200 p-4">
    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-green-50 text-green-700"><Icon size={20} /></span>
    <div className="min-w-0 flex-1"><p className="font-medium">{device.name}</p><p className="mt-0.5 text-xs text-slate-500">{device.watts} W · {state === null ? 'Status tidak tersedia' : state ? 'Menyala' : 'Mati'}</p><DeviceMode id={id} energy={energy} />
      <p className="mt-2 text-xs text-slate-600">Prioritas: {priorities.label(id)}{priorities.data?.manual_holds.includes(id) ? priorities.data.manual_expires_at[id] ? ' · sampai ' + new Date(priorities.data.manual_expires_at[id]!).toLocaleTimeString('id-ID') : ' · permanen' : ''}</p>
      {priorities.held(id) && <button type="button" disabled={priorities.busy} onClick={() => void priorities.release(id)} className="mt-1 rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-50">Lepaskan prioritas</button>}
      {pending && <p role="status" className="mt-2 text-xs text-amber-700">Perintah dikirim · menunggu konfirmasi…</p>}
      {!pending && data.feedback[id] && <p role={data.feedback[id]?.tone === 'error' ? 'alert' : 'status'} className={'mt-2 text-xs ' + (data.feedback[id]?.tone === 'error' ? 'text-red-700' : 'text-green-700')}>{data.feedback[id]?.message}</p>}
      {reason && !pending && <p className="mt-2 text-xs text-slate-500">{reason}</p>}
    </div>
    <button type="button" role="switch" aria-label={device.name} aria-checked={state ?? false} disabled={disabled}
      onClick={() => { if (state !== null) { void data.send(id, !state); window.setTimeout(() => void energy.refresh(), 1000) } }}
      className={'relative mt-1 h-7 w-12 shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-green-700 disabled:cursor-not-allowed disabled:opacity-50 ' + (state ? 'bg-green-700' : 'bg-slate-300')}>
      <span aria-hidden="true" className={'absolute top-1 h-5 w-5 rounded-full bg-white shadow-sm transition-transform ' + (state ? 'left-6' : 'left-1')} />
    </button>
  </div>
}
function Devices({ data, energy, priorities, simulationReady }: { data: Data; energy: ReturnType<typeof useEnergy>; priorities: ReturnType<typeof usePriorities>; simulationReady: boolean }) {
  return <div className="space-y-6"><div><h2 className="text-2xl font-semibold">Perangkat</h2><p className="mt-2 text-sm text-slate-500">Kendalikan enam perangkat virtual. Status berubah setelah konfirmasi ESP32.</p></div>
    <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600">Otomasi {energy.data?.automation.enabled ? 'aktif' : 'nonaktif'}. Melepas prioritas tidak mengaktifkan otomasi sensor atau mengubah status perangkat. <button type="button" disabled={priorities.busy || !priorities.data || ![...priorities.data.manual_holds, ...priorities.data.schedule_holds].length} onClick={() => void priorities.release()} className="mt-2 block rounded border border-slate-300 px-3 py-1.5 disabled:opacity-50">Lepaskan Semua Prioritas</button>{priorities.error && <span role="alert">{priorities.error}</span>}</div>
    {!data.mqttConnected && <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Broker MQTT tidak terhubung. Kontrol perangkat dinonaktifkan.</div>}
    <div className="grid gap-4 xl:grid-cols-2">{ROOM_IDS.map((roomId) => <section key={roomId} className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between gap-2"><h3 className="font-semibold">{ROOMS[roomId].name}</h3><span className={'text-xs ' + (data.liveRooms.includes(roomId) ? 'text-green-700' : 'text-slate-500')}>{data.liveRooms.includes(roomId) ? 'Data langsung' : 'Data tidak segar'}</span></div>
      <div className="space-y-3">{(Object.keys(DEVICES) as DeviceId[]).filter((id) => DEVICES[id].roomId === roomId).map((id) => <DeviceCard key={id} id={id} data={data} energy={energy} priorities={priorities} simulationReady={simulationReady} />)}</div>
    </section>)}</div>
  </div>
}
function Settings({ data, energy, simulation }: { data: Data; energy: ReturnType<typeof useEnergy>; simulation: ReturnType<typeof useSimulation> }) {
  const row = (label: string, value: string) => <div className="flex flex-wrap justify-between gap-2 border-b border-slate-100 py-3 last:border-0"><dt className="text-slate-500">{label}</dt><dd className="max-w-full break-all font-medium text-slate-800">{value}</dd></div>
  return <div className="space-y-6"><div><h2 className="text-2xl font-semibold">Pengaturan</h2><p className="mt-2 text-sm text-slate-500">Status sistem lokal dan panduan simulasi.</p></div>
    <div className="grid gap-4 xl:grid-cols-2">
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><h3 className="mb-3 flex items-center gap-2 font-semibold"><Server size={19} className="text-green-700" />Koneksi</h3><dl className="text-sm">
        {row('Backend URL', API_BASE_URL)}{row('API', data.backendOnline ? 'Terhubung' : 'Terputus')}
        {row('MQTT', data.status?.mqtt.connection ?? data.health?.mqtt ?? 'Tidak tersedia')}
        {row('WebSocket', data.socketConnected ? 'Terhubung' : 'Menyambung ulang / terputus')}
        {row('Langganan MQTT', data.status ? data.status.mqtt.confirmed_subscriptions.length + '/' + data.status.mqtt.expected_subscriptions : '—')}
        {row('Penyimpanan lokal', data.status?.persistence ?? '—')}
      </dl></section>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><h3 className="mb-3 flex items-center gap-2 font-semibold"><Clock3 size={19} className="text-green-700" />Kesegaran data</h3><dl className="text-sm">
        {ROOM_IDS.map((id) => <div key={id}>{row(ROOMS[id].name, (data.liveRooms.includes(id) ? 'Segar · ' : 'Tidak segar · ') + ageText(sampleOf(data, id), data.now))}</div>)}
        {row('Ambang kesegaran', '15 detik')}{row('Versi API', data.health?.version ?? '—')}
      </dl></section>
    </div>
    {energy.error && <p role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Pengaturan energi tidak tersedia: {energy.error}</p>}
    <SimulationPanel home={data} simulation={simulation} />
    <SchedulesPanel />
    <ConnectionMonitor home={data} simulation={simulation} />
    <AutomationSettings energy={energy} />
    <section className="rounded-2xl border border-green-100 bg-green-50 p-5 text-sm leading-relaxed text-green-900"><h3 className="mb-2 flex items-center gap-2 font-semibold"><Wifi size={18} />Wokwi di browser</h3>Chrome Incognito saat ini merupakan workaround simulasi ESP32 yang terbukti berfungsi. Penyebab masalah pada sesi browser biasa belum diketahui. Simpan kredensial MQTT hanya di berkas privat yang diabaikan Git.</section>
  </div>
}
export default function App() {
  const [page, setPage] = useState<Page>('dashboard')
  const data = useEcoHome()
  const energy = useEnergy()
  const advisor = useAdvisor()
  const simulation = useSimulation()
  const priorities = usePriorities()
  return <div className="min-h-screen bg-slate-50 text-slate-900">
    <Navigation page={page} setPage={setPage} />
    <div className="min-w-0 lg:pl-60">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50/95 px-4 py-3 backdrop-blur sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 lg:hidden"><span className="grid h-9 w-9 place-items-center rounded-xl bg-green-700 text-white"><Leaf size={19} /></span><b>EcoHome</b></div>
          <div className="hidden lg:block"><p className="text-xs text-slate-500">Sistem rumah pintar</p><h1 className="text-sm font-semibold">{navigation.find((item) => item.id === page)?.label}</h1></div>
          <div className="flex min-w-0 flex-wrap items-center gap-3"><HeaderClockControls simulation={simulation} /><StatusPills data={data} /></div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 pb-28 pt-7 sm:px-6 lg:px-8 lg:pb-10">
        {page === 'dashboard' && <Dashboard data={data} openDevices={() => setPage('devices')} />}
        {page === 'rooms' && <RoomExperience home={data} simulation={simulation} advisor={advisor} priorities={priorities} />}
        {page === 'devices' && <Devices data={data} energy={energy} priorities={priorities} simulationReady={simulation.state?.mode === 'simulation' && simulation.state.confirmed} />}
        {page === 'energy' && <EnergyPage energy={energy} mqttConnected={data.mqttConnected} />}
        {page === 'advisor' && <AdvisorPage advisor={advisor} home={data} simulationReady={simulation.state?.mode === 'simulation' && simulation.state.confirmed} />}
        {page === 'settings' && <Settings data={data} energy={energy} simulation={simulation} />}
      </main>
    </div>
  </div>
}
