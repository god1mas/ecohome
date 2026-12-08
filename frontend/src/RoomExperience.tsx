import { useState } from 'react'
import { ArrowLeft, ArrowRight, Clock3, Droplets, Lightbulb, Radio, Snowflake, Sun, Thermometer, Wind } from 'lucide-react'
import { DEVICES, ROOM_IDS, ROOMS } from './lib/contract'
import type { DeviceId, RoomId, SensorName } from './lib/contract'
import type { useEcoHome } from './hooks/useEcoHome'
import type { useSimulation } from './hooks/useSimulation'

type Home = ReturnType<typeof useEcoHome>
type Simulation = ReturnType<typeof useSimulation>
type Target = 'lamp' | 'cooling' | SensorName | 'clock' | null
const sensorLimits: Record<Exclude<SensorName, 'motion_detected'>, [number, number]> = {
  temperature_c: [-40, 80], humidity_pct: [0, 100], light_lux: [0, 100000],
}
const sensorNames: Record<SensorName, string> = { temperature_c: 'suhu', humidity_pct: 'kelembapan', light_lux: 'cahaya', motion_detected: 'gerakan' }
const spots: Record<RoomId, Record<string, { x: number; y: number }>> = {
  'living-room': { lamp: { x: 51, y: 38 }, cooling: { x: 85, y: 66 }, temperature_c: { x: 33, y: 37 }, humidity_pct: { x: 38, y: 37 }, light_lux: { x: 18, y: 29 }, motion_detected: { x: 44, y: 37 } },
  bedroom: { lamp: { x: 51, y: 38 }, cooling: { x: 83, y: 70 }, temperature_c: { x: 34, y: 39 }, humidity_pct: { x: 39, y: 39 }, light_lux: { x: 17, y: 30 }, motion_detected: { x: 44, y: 39 }, clock: { x: 80, y: 60 } },
  kitchen: { lamp: { x: 51, y: 38 }, cooling: { x: 82, y: 36 }, temperature_c: { x: 32, y: 36 }, humidity_pct: { x: 37, y: 36 }, light_lux: { x: 16, y: 29 }, motion_detected: { x: 42, y: 36 } },
}

function Scene({ room, lamp, cooling, hour }: { room: RoomId; lamp: boolean; cooling: boolean; hour: number }) {
  const night = hour < 6 || hour >= 19
  const evening = hour >= 17 && hour < 19
  const sky = night ? '#172f4c' : evening ? '#f6a574' : '#a9dbea'
  const wall = night && !lamp ? '#83959a' : evening ? '#f5eadb' : '#f0f3e7'
  return <svg viewBox="0 0 900 540" className="block w-full" role="img" aria-label={`Ilustrasi ${ROOMS[room].name}: ${lamp ? 'lampu menyala' : 'lampu mati'}, ${cooling ? 'pendingin menyala' : 'pendingin mati'}`}>
    <defs><linearGradient id="floor" x2="0" y2="1"><stop stopColor="#c2aa8b"/><stop offset="1" stopColor="#a88669"/></linearGradient><linearGradient id="glass" x2="0" y2="1"><stop stopColor={sky}/><stop offset="1" stopColor={night ? '#345574' : '#e8f6e7'}/></linearGradient></defs>
    <path d="M0 0H900V345L450 475 0 345Z" fill={wall}/><path d="M0 345L450 475 900 345V540H0Z" fill="url(#floor)"/>
    <path d="M0 345L450 475 900 345" fill="none" stroke="#8e7762" strokeWidth="9"/>
    <path d="M55 56H245V274H55Z" fill="#e0c1a0" stroke="#6e8774" strokeWidth="11"/><path d="M68 68H232V261H68Z" fill="url(#glass)"/>
    {night ? <circle cx="195" cy="112" r="23" fill="#fff1b9"/> : <circle cx="196" cy="113" r="26" fill={evening ? '#ef7850' : '#fff7c3'}/>}
    <path d="M150 64V267M61 168H239" stroke="#f7f0dc" strokeWidth="9"/><path d="M43 54Q73 98 47 289M258 54Q225 98 253 289" fill="none" stroke="#9cb69f" strokeWidth="19"/>
    <rect x="745" y="75" width="126" height="50" rx="14" fill="#f7faf7" stroke="#8fa9a0" strokeWidth="4"/><path d="M760 90H852" stroke="#a9b5b2" strokeWidth="3"/>
    {cooling && <g className="airflow" fill="none" stroke="#5faed4" strokeWidth="4" strokeLinecap="round" opacity=".8"><path d="M774 139q-25 21 0 43t0 38"/><path d="M807 139q-25 21 0 43t0 38"/><path d="M840 139q-25 21 0 43t0 38"/></g>}
    <path d="M332 0V102" stroke="#746855" strokeWidth="6"/><path d="M310 100H354L372 134H292Z" fill="#b9b18c"/><ellipse cx="332" cy="136" rx="42" ry="7" fill={lamp ? '#ffe99b' : '#8d8b7d'}/>
    {lamp && <path d="M332 132L190 360H494Z" fill="#fff3b1" opacity=".35"/>}
    {room === 'living-room' && <>
      <ellipse cx="466" cy="463" rx="241" ry="50" fill="#e4cbaa" opacity=".8"/>
      <path d="M260 306Q260 276 295 276H592Q626 276 626 308V390H260Z" fill="#478d78" stroke="#2f6659" strokeWidth="6"/><path d="M289 302H592V360H289Z" fill="#63a38e"/>
      <path d="M260 320Q220 313 220 350V407H273V339M626 320Q665 313 665 350V407H613V339" fill="#3b806d" stroke="#2f6659" strokeWidth="6"/>
      <rect x="293" y="381" width="301" height="38" rx="15" fill="#2f6f61"/><path d="M315 418V448M570 418V448" stroke="#4d4b3c" strokeWidth="13"/>
      <ellipse cx="454" cy="445" rx="110" ry="20" fill="#74553d" opacity=".3"/><path d="M357 410H555L575 439H337Z" fill="#b68c64" stroke="#755943" strokeWidth="5"/><path d="M369 440V468M543 440V468" stroke="#664c36" strokeWidth="8"/>
      <rect x="732" y="361" width="65" height="11" rx="5" fill="#d5ad80"/><path d="M745 372V431M784 372V431" stroke="#82634d" strokeWidth="7"/>
      <path d="M761 348h25" stroke="#3b4048" strokeWidth="8" strokeLinecap="round"/>
      <rect x="761" y="347" width="27" height="9" rx="3" fill="#303b40"/>
    </>}
    {room === 'bedroom' && <>
      <path d="M251 322Q251 286 291 286H630Q670 286 670 322V438H251Z" fill="#896a76" stroke="#604e62" strokeWidth="7"/>
      <path d="M287 340H635L694 443H230Z" fill="#c6aabe" stroke="#7a657b" strokeWidth="6"/><path d="M290 342H631L661 416H260Z" fill="#dcc7d5"/>
      <path d="M290 344Q314 315 374 336L390 369H290ZM530 338Q588 319 629 348V369H524Z" fill="#f6f2e9"/>
      <path d="M230 439H695V461H230Z" fill="#705c61"/>
      <rect x="679" y="325" width="85" height="83" rx="7" fill="#a98769" stroke="#725b49" strokeWidth="5"/><circle cx="723" cy="366" r="4" fill="#ead5ae"/>
      <rect x="688" y="310" width="58" height="24" rx="5" fill="#293b3c"/><text x="717" y="327" textAnchor="middle" fill="#b4efbb" fontSize="17" fontFamily="monospace">06:00</text>
      <rect x="733" y="370" width="17" height="31" rx="5" fill="#354952"/><circle cx="741" cy="378" r="2" fill="#91b9a9"/>
      <path d="M683 268H744L757 307H670Z" fill="#d9c09c"/><path d="M714 270V238" stroke="#726858" strokeWidth="5"/>
    </>}
    {room === 'kitchen' && <>
      <rect x="258" y="181" width="430" height="103" rx="7" fill="#d0b693" stroke="#78624f" strokeWidth="5"/>
      {[270, 407, 544].map((x) => <g key={x}><rect x={x} y="195" width="128" height="75" rx="4" fill="#eee4ce"/><circle cx={x+111} cy="233" r="4" fill="#94735c"/></g>)}
      <path d="M206 318H746L770 350H184Z" fill="#d9d6be" stroke="#75867d" strokeWidth="5"/>
      <path d="M210 351H744V453H210Z" fill="#e9e1cb" stroke="#8f9c8b" strokeWidth="6"/>
      {[218, 393, 568].map((x) => <g key={x}><path d={`M${x+171} 352V452`} stroke="#9eaa9b" strokeWidth="5"/><circle cx={x+149} cy="397" r="5" fill="#908267"/></g>)}
      <ellipse cx="435" cy="330" rx="91" ry="12" fill="#8fa4a4"/><ellipse cx="435" cy="332" rx="65" ry="8" fill="#647e82"/>
      <path d="M435 325v-35q0-13 17-13h19" fill="none" stroke="#9aa9a5" strokeWidth="9" strokeLinecap="round"/>
      <path d="M764 320V416" stroke="#56666a" strokeWidth="11"/><circle cx="764" cy="299" r="55" fill="#d7e3db" stroke="#6e8885" strokeWidth="8"/>
      <g className={cooling ? 'fan-blades' : ''} style={{ transformOrigin: '764px 299px' }} fill="#77a89b"><path d="M764 295q-26-62 2-59 26 3 4 61Z"/><path d="M767 299q61-30 57-2-4 25-58 5Z"/><path d="M764 302q-34 56-50 32-12-24 47-36Z"/></g><circle cx="764" cy="299" r="10" fill="#3f6f65"/>
      <path d="M725 418H806" stroke="#657b77" strokeWidth="10" strokeLinecap="round"/>
      <rect x="724" y="179" width="31" height="32" rx="5" fill="#f4f2e9" stroke="#8e9d90" strokeWidth="3"/><circle cx="739" cy="195" r="7" fill={cooling ? '#15803d' : '#94a3a0'}/>
    </>}
    <rect x="280" y="180" width="147" height="54" rx="9" fill="#f7f4e9" stroke="#a9b7aa" strokeWidth="4"/>
    <text x="354" y="213" textAnchor="middle" fill="#5d7167" fontSize="16" fontFamily="sans-serif">EcoHome</text>
    <rect x="441" y="186" width="34" height="36" rx="5" fill="#f7f4e9" stroke="#a9b7aa" strokeWidth="3"/><rect x="452" y="194" width="12" height="18" rx="2" fill={lamp ? '#15803d' : '#909b92'}/>
  </svg>
}

export function RoomExperience({ home, simulation, advisor }: { home: Home; simulation: Simulation; advisor: ReturnType<typeof import('./hooks/useAdvisor').useAdvisor> }) {
  const [room, setRoom] = useState<RoomId>('living-room')
  const [target, setTarget] = useState<Target>(null)
  const [input, setInput] = useState('')
  const [dateTime, setDateTime] = useState('')
  const sample = home.samples[room] ?? null
  const fresh = home.liveRooms.includes(room)
  const lampId = `${room}-lamp` as DeviceId
  const coolingId = (room === 'kitchen' ? 'kitchen-fan' : `${room}-ac`) as DeviceId
  const lamp = fresh ? home.confirmedOn(lampId, sample) === true : false
  const cooling = fresh ? home.confirmedOn(coolingId, sample) === true : false
  const hour = simulation.clock ? new Date(simulation.clock.now).getUTCHours() + 7 : 12
  const sensorReady = simulation.state?.mode === 'simulation' && simulation.state.confirmed && fresh && home.mqttConnected && !simulation.pending
  const deviceReady = fresh && home.mqttConnected
  const sensor = target && ['temperature_c', 'humidity_pct', 'light_lux', 'motion_detected'].includes(target) ? target as SensorName : null
  const device = target === 'lamp' ? lampId : target === 'cooling' ? coolingId : null
  const roomIndex = ROOM_IDS.indexOf(room)
  const sensorSource = sample?.sensor_sources
  const recommendations = advisor.data?.recommendations.recommendations.filter((item) => item.room_id === room && fresh && home.mqttConnected) ?? []
  const open = (next: Target) => { setTarget(next); setInput('') }
  return <div className="space-y-5">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-[0.16em] text-green-700">Rumah interaktif</p><h2 className="mt-1 text-2xl font-semibold">Simulasi Rumah</h2><p className="mt-1 text-sm text-slate-600">Sentuh objek dalam ruangan. Perangkat mengikuti ack dan telemetri ESP32.</p></div><span className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs">{simulation.state?.mode === 'simulation' ? 'Mode Simulasi' : simulation.state?.mode === 'live' ? 'Mode Langsung' : 'Mode belum terkonfirmasi'} · {simulation.clock?.source === 'virtual' ? 'Jam virtual' : 'Jam Jakarta'}</span></div>
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs"><span>Mode ESP32:</span><button type="button" disabled={!home.mqttConnected || !fresh || simulation.pending || simulation.state?.mode === 'live'} onClick={() => void simulation.sensor({ operation: 'mode', mode: 'live' })} className="rounded-lg border px-2 py-1 disabled:opacity-50">Langsung</button><button type="button" disabled={!home.mqttConnected || !fresh || simulation.pending || simulation.state?.mode === 'simulation'} onClick={() => void simulation.sensor({ operation: 'mode', mode: 'simulation' })} className="rounded-lg border px-2 py-1 disabled:opacity-50">Simulasi</button><span className="text-slate-500">Sensor asli dipulihkan saat kembali ke Mode Langsung.</span></div>
    <div className="flex items-center justify-between gap-2"><button type="button" onClick={() => { setRoom(ROOM_IDS[(roomIndex+2)%3]); setTarget(null) }} className="rounded-xl border border-slate-300 bg-white p-2" aria-label="Ruang sebelumnya"><ArrowLeft size={20}/></button><div className="flex flex-wrap justify-center gap-2">{ROOM_IDS.map((id) => <button key={id} type="button" onClick={() => { setRoom(id); setTarget(null) }} aria-current={room === id ? 'page' : undefined} className={'rounded-full px-3 py-1.5 text-sm ' + (room === id ? 'bg-green-700 text-white' : 'border border-slate-200 bg-white')}>{ROOMS[id].name}</button>)}</div><button type="button" onClick={() => { setRoom(ROOM_IDS[(roomIndex+1)%3]); setTarget(null) }} className="rounded-xl border border-slate-300 bg-white p-2" aria-label="Ruang berikutnya"><ArrowRight size={20}/></button></div>
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"><div className="flex flex-wrap justify-between gap-2 border-b border-slate-100 px-4 py-3 text-sm"><strong>{ROOMS[room].name}</strong><span className={fresh ? 'text-green-700' : 'text-amber-700'}>{fresh ? 'Telemetri ESP32 segar' : 'Data stale atau ESP32 offline · kontrol ditangguhkan'}</span></div>
      <div className="relative" style={{ background: '#ede7d5' }}><Scene room={room} lamp={lamp} cooling={cooling} hour={hour%24}/>
        {Object.entries(spots[room]).map(([key, position]) => { const Icon = key === 'lamp' ? Lightbulb : key === 'cooling' ? room === 'kitchen' ? Wind : Snowflake : key === 'temperature_c' ? Thermometer : key === 'humidity_pct' ? Droplets : key === 'light_lux' ? Sun : key === 'clock' ? Clock3 : Radio
          const name = key === 'lamp' ? 'sakelar lampu' : key === 'cooling' ? room === 'kitchen' ? 'sakelar kipas' : 'remote AC' : key === 'clock' ? 'jam kamar' : 'sensor ' + sensorNames[key as SensorName]
          const isSmallSensor = key === 'temperature_c' || key === 'humidity_pct' || key === 'motion_detected'
          return <button key={key} type="button" onClick={() => open(key as Target)} aria-label={`Buka ${name} ${ROOMS[room].name}`} title={name} style={{ left: `${position.x}%`, top: `${position.y}%` }} className={'absolute h-8 w-8 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border-2 border-white bg-green-700/95 text-white shadow-md transition-transform hover:scale-110 focus-visible:outline-4 focus-visible:outline-offset-2 focus-visible:outline-green-900 sm:h-10 sm:w-10 ' + (isSmallSensor ? 'hidden sm:grid' : 'grid')}><Icon size={18}/></button> })}
      </div><div className="flex flex-wrap gap-x-4 gap-y-1 border-t border-slate-100 px-4 py-3 text-xs text-slate-600"><span>Lampu: {fresh ? lamp ? 'ON' : 'OFF' : 'tidak diketahui'}</span><span>{room === 'kitchen' ? 'Kipas' : 'AC'}: {fresh ? cooling ? 'ON' : 'OFF' : 'tidak diketahui'}</span><span>Suhu: {fresh && sample?.temperature_c != null ? `${sample.temperature_c} °C` : '—'}</span><span>Cahaya: {fresh && sample?.light_lux != null ? `${sample.light_lux} lux` : '—'}</span></div></div>
    <div className="flex flex-wrap gap-2 sm:hidden" aria-label="Sensor ruangan">{(['temperature_c', 'humidity_pct', 'motion_detected'] as const).map((key) => <button key={key} type="button" onClick={() => open(key)} className="rounded-full border border-green-200 bg-white px-3 py-2 text-xs text-green-800">Sensor {sensorNames[key]}</button>)}</div>
    {target && <section aria-label="Kontrol objek" className="rounded-2xl border border-green-200 bg-white p-5 shadow-sm"><div className="flex items-center justify-between gap-2"><h3 className="font-semibold">{target === 'lamp' ? 'Sakelar lampu' : target === 'cooling' ? room === 'kitchen' ? 'Sakelar kipas' : 'Remote AC' : target === 'clock' ? 'Jam kamar' : `Sensor ${sensorNames[target as SensorName]}`}</h3><button type="button" onClick={() => setTarget(null)} className="rounded-lg border border-slate-300 px-2 py-1 text-xs">Tutup</button></div>
      {device && <><p className="mt-2 text-sm text-slate-600">Status terkonfirmasi: {fresh ? home.confirmedOn(device, sample) ? 'ON' : 'OFF' : 'tidak diketahui'}. Daya nominal {DEVICES[device].watts} W.</p><button type="button" disabled={!deviceReady || !!home.pending[device]} onClick={() => { const current = home.confirmedOn(device, sample); if (current !== null) void home.send(device, !current) }} className="mt-3 rounded-lg bg-green-700 px-4 py-2 text-sm text-white disabled:opacity-50">{home.pending[device] ? 'Menunggu ack ESP32…' : home.confirmedOn(device, sample) ? 'Matikan' : 'Nyalakan'}</button>{home.feedback[device] && <p role="status" className="mt-2 text-sm">{home.feedback[device]?.message}</p>}</>}
      {sensor && <><p className="mt-2 text-sm text-slate-600">Aktual: {String(sample?.raw_sensors?.[sensor] ?? '—')} · efektif: {String(sample?.[sensor] ?? '—')} · sumber: {sensorSource?.[sensor] === 'override' ? 'override ESP32' : 'sensor asli'}</p><div className="mt-3 flex flex-wrap gap-2">{sensor === 'motion_detected' ? <select aria-label="Nilai gerakan" value={input} onChange={(event) => setInput(event.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm"><option value="">Pilih gerakan</option><option value="true">Ada</option><option value="false">Tidak ada</option></select> : <input aria-label={`Nilai ${sensorNames[sensor]}`} type="number" step="any" min={sensorLimits[sensor][0]} max={sensorLimits[sensor][1]} value={input} onChange={(event) => setInput(event.target.value)} className="w-36 rounded-lg border border-slate-300 px-3 py-2 text-sm"/>}<button type="button" disabled={!sensorReady || input === '' || (sensor !== 'motion_detected' && (!Number.isFinite(Number(input)) || Number(input) < sensorLimits[sensor][0] || Number(input) > sensorLimits[sensor][1]))} onClick={() => void simulation.sensor({ operation: 'set', room_id: room, sensor, value: sensor === 'motion_detected' ? input === 'true' : Number(input) })} className="rounded-lg bg-green-700 px-3 py-2 text-sm text-white disabled:opacity-50">Terapkan ke ESP32</button><button type="button" disabled={!sensorReady || sensorSource?.[sensor] !== 'override'} onClick={() => void simulation.sensor({ operation: 'clear', room_id: room, sensor })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-50">Pulihkan sensor</button></div><p className="mt-2 text-xs text-slate-500">Override hanya tersedia saat Mode Simulasi terkonfirmasi dan telemetri segar.</p>{simulation.feedback && <p role="status" className="mt-2 text-sm">{simulation.feedback}</p>}</>}
      {target === 'clock' && <div className="mt-3 space-y-3 text-sm"><p>{simulation.clock?.now ? new Date(simulation.clock.now).toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' }) : 'Jam belum tersedia'}</p><div className="flex flex-wrap gap-2">{([1,10,60,120] as const).map((speed) => <button key={speed} type="button" disabled={!sensorReady} onClick={() => void simulation.controlClock({ action: 'speed', speed })} className="rounded border px-2 py-1 disabled:opacity-50">{speed}×</button>)}{(['play','pause','reset'] as const).map((action) => <button key={action} type="button" disabled={!sensorReady} onClick={() => void simulation.controlClock({ action })} className="rounded border px-2 py-1 disabled:opacity-50">{action === 'play' ? 'Putar' : action === 'pause' ? 'Jeda' : 'Reset'}</button>)}</div><form onSubmit={(event) => { event.preventDefault(); if (dateTime) void simulation.controlClock({ action: 'seek', at: dateTime + ':00+07:00' }) }} className="flex flex-wrap gap-2"><input aria-label="Tanggal dan jam virtual" type="datetime-local" value={dateTime} onChange={(event) => setDateTime(event.target.value)} className="rounded border px-2 py-1"/><button type="submit" disabled={!sensorReady || !dateTime} className="rounded bg-green-700 px-3 py-1 text-white disabled:opacity-50">Atur waktu</button></form></div>}
    </section>}
    {recommendations.length > 0 && <section className="rounded-2xl border border-amber-200 bg-amber-50 p-5"><h3 className="font-semibold">Saran AI untuk ruangan ini</h3><p className="mt-1 text-xs text-amber-900">Decision Tree dilatih dengan data sintetis; penghematan hanya hipotetis. Tindakan memerlukan pilihan Anda.</p>{recommendations.map((item) => <div key={item.recommendation_id} className="mt-3 rounded-xl bg-white p-3 text-sm"><b>{DEVICES[item.device_id].name}</b><p>{item.explanation}</p><p className="mt-1 text-xs">Potensi {item.potential_power_reduction_w} W · Rp{item.hypothetical_one_hour_cost_rp}/jam</p><button type="button" disabled={!item.actionable || !!advisor.pending[item.device_id]} onClick={() => void advisor.apply(item.device_id)} className="mt-2 rounded-lg bg-green-700 px-3 py-1.5 text-xs text-white disabled:opacity-50">{advisor.pending[item.device_id] ? 'Menunggu ack…' : 'Terapkan: matikan'}</button><button type="button" onClick={() => void advisor.dismiss(item.device_id)} className="ml-2 rounded-lg border px-3 py-1.5 text-xs">Tutup saran</button>{advisor.feedback[item.device_id] && <p role="status">{advisor.feedback[item.device_id]?.message}</p>}</div>)}</section>}
  </div>
}
