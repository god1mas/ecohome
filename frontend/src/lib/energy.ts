import { request } from './api'
import { DEVICES, ROOM_IDS } from './contract'
import type { DeviceId, RoomId } from './contract'

export type EnergySummary = { estimated: true; date: string; current_power_w: number | null; power_coverage: 'complete' | 'partial' | 'none'; fresh_rooms: number; today_kwh: number; today_cost_rp: number; unknown_device_seconds: number; unknown_intervals: number; unresolved_restart_rooms: number; persistence: 'ok' | 'error' | 'disabled'; tariff_rp_per_kwh: number }
export type HistoryPoint = { bucket_start: string; energy_kwh: number; cost_rp: number }
export type DeviceEnergy = { device_id: DeviceId; room_id: RoomId; rated_power_w: number; is_on: boolean | null; current_power_w: number | null; today_duration_seconds: number; today_kwh: number; today_cost_rp: number }
export type RoomEnergy = { room_id: RoomId; current_power_w: number | null; today_kwh: number; today_cost_rp: number }
export type AutomationRules = { lamp_on_lux_below: number; lamp_off_lux_above: number; cooling_on_c_at_least: number; cooling_off_c_at_most: number; cooldown_seconds: number }
export type AutomationConfig = { schema_version: 1; enabled: boolean; modes: Record<DeviceId, 'manual' | 'automatic'>; rules: AutomationRules }
export type AutomationView = AutomationConfig & { pending_devices: DeviceId[]; persistence: 'ok' | 'error' | 'disabled' }
export type ActivityEvent = { id: string; at_utc: string; kind: string; message: string; device_id: DeviceId | null; command_id: string | null }
export type TariffSettings = { schema_version: 1; tariff_rp_per_kwh: number; is_simulation_tariff: true }
export type VirtualEnergy = { mode: 'simulation'; summary: Omit<EnergySummary, 'unknown_device_seconds' | 'unknown_intervals' | 'unresolved_restart_rooms'> & { unknown_device_seconds: null; unknown_intervals: null; unresolved_restart_rooms: null }; breakdown: { devices: DeviceEnergy[]; rooms: RoomEnergy[] }; history: { points: HistoryPoint[] }; clock: { mode: string; now: string; playing: boolean; speed: number } }

const object = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)
const nonnegative = (value: unknown): value is number => finite(value) && value >= 0
const deviceId = (value: unknown): value is DeviceId => typeof value === 'string' && value in DEVICES
const roomId = (value: unknown): value is RoomId => ROOM_IDS.some((id) => id === value)
function valid<T>(value: unknown, check: (value: unknown) => boolean): T {
  if (!check(value)) throw new Error('Respons energi backend tidak sesuai')
  return value as T
}
const optionalPower = (value: unknown) => value === null || nonnegative(value)

export async function getEnergy(signal?: AbortSignal) {
  const [rawSummary, rawHistory, rawBreakdown, rawSettings, rawAutomation, rawActivity] = await Promise.all([
    request('/api/energy/summary', { signal }), request('/api/energy/history?period=hourly&limit=48', { signal }),
    request('/api/energy/breakdown', { signal }), request('/api/energy/settings', { signal }),
    request('/api/automation', { signal }), request('/api/activity?limit=20', { signal }),
  ])
  const summary = valid<EnergySummary>(rawSummary, (v) => object(v) && v.estimated === true && typeof v.date === 'string' &&
    optionalPower(v.current_power_w) && ['complete', 'partial', 'none'].includes(String(v.power_coverage)) &&
    nonnegative(v.today_kwh) && nonnegative(v.today_cost_rp) && nonnegative(v.unknown_device_seconds) &&
    Number.isInteger(v.unknown_intervals) && ['ok', 'error', 'disabled'].includes(String(v.persistence)))
  const history = valid<HistoryPoint[]>(object(rawHistory) ? rawHistory.points : null, (v) => Array.isArray(v) &&
    v.every((p) => object(p) && typeof p.bucket_start === 'string' && Number.isFinite(Date.parse(p.bucket_start)) && nonnegative(p.energy_kwh) && nonnegative(p.cost_rp)))
  const devices = valid<DeviceEnergy[]>(object(rawBreakdown) ? rawBreakdown.devices : null, (v) => Array.isArray(v) && v.length === 6 &&
    v.every((d) => object(d) && deviceId(d.device_id) && roomId(d.room_id) && d.room_id === DEVICES[d.device_id].roomId &&
      d.rated_power_w === DEVICES[d.device_id].watts && (d.is_on === null || typeof d.is_on === 'boolean') &&
      optionalPower(d.current_power_w) && nonnegative(d.today_duration_seconds) && nonnegative(d.today_kwh) && nonnegative(d.today_cost_rp)))
  const rooms = valid<RoomEnergy[]>(object(rawBreakdown) ? rawBreakdown.rooms : null, (v) => Array.isArray(v) && v.length === 3 &&
    v.every((r) => object(r) && roomId(r.room_id) && optionalPower(r.current_power_w) && nonnegative(r.today_kwh) && nonnegative(r.today_cost_rp)))
  const settings = valid<TariffSettings>(rawSettings, (v) => object(v) && v.schema_version === 1 && v.is_simulation_tariff === true && nonnegative(v.tariff_rp_per_kwh))
  const automation = valid<AutomationView>(rawAutomation, (v) => object(v) && v.schema_version === 1 && typeof v.enabled === 'boolean' &&
    object(v.modes) && Object.keys(v.modes).length === 6 && Object.keys(DEVICES).every((id) => ['manual', 'automatic'].includes(String((v.modes as Record<string, unknown>)[id]))) &&
    object(v.rules) && ['lamp_on_lux_below', 'lamp_off_lux_above', 'cooling_on_c_at_least', 'cooling_off_c_at_most', 'cooldown_seconds'].every((key) => finite((v.rules as Record<string, unknown>)[key])) &&
    Array.isArray(v.pending_devices) && v.pending_devices.every(deviceId))
  const activity = valid<ActivityEvent[]>(object(rawActivity) ? rawActivity.events : null, (v) => Array.isArray(v) && v.every((event) => object(event) &&
    typeof event.id === 'string' && typeof event.at_utc === 'string' && typeof event.kind === 'string' && typeof event.message === 'string'))
  return { summary, history, devices, rooms, settings, automation, activity }
}

export async function getVirtualEnergy(signal?: AbortSignal): Promise<VirtualEnergy> {
  const data = await request('/api/energy/virtual?period=hourly&limit=48', { signal })
  return valid<VirtualEnergy>(data, (v) => object(v) && v.mode === 'simulation' && object(v.clock) &&
    typeof v.clock.now === 'string' && object(v.summary) && v.summary.estimated === true &&
    nonnegative(v.summary.today_kwh) && optionalPower(v.summary.current_power_w) &&
    v.summary.unknown_device_seconds === null && v.summary.unknown_intervals === null &&
    v.summary.unresolved_restart_rooms === null &&
    object(v.breakdown) && Array.isArray(v.breakdown.devices) && v.breakdown.devices.length === 6 &&
    v.breakdown.devices.every((row) => object(row) && deviceId(row.device_id) && nonnegative(row.today_kwh)) &&
    Array.isArray(v.breakdown.rooms) && v.breakdown.rooms.length === 3 &&
    v.breakdown.rooms.every((row) => object(row) && roomId(row.room_id) && nonnegative(row.today_kwh)) &&
    object(v.history) && Array.isArray(v.history.points) &&
    v.history.points.every((row) => object(row) && typeof row.bucket_start === 'string' && nonnegative(row.energy_kwh)))
}

const json = (body: unknown): RequestInit => ({ method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
export async function putTariff(value: number): Promise<TariffSettings> {
  return valid<TariffSettings>(await request('/api/energy/settings', json({ tariff_rp_per_kwh: value })),
    (v) => object(v) && v.is_simulation_tariff === true && v.tariff_rp_per_kwh === value)
}
export async function putAutomation(config: AutomationConfig): Promise<AutomationView> {
  return valid<AutomationView>(await request('/api/automation', json(config)),
    (v) => object(v) && v.schema_version === 1 && typeof v.enabled === 'boolean' && object(v.modes))
}
export async function putDeviceMode(id: DeviceId, mode: 'manual' | 'automatic'): Promise<AutomationView> {
  return valid<AutomationView>(await request(`/api/automation/devices/${id}`, json({ mode })),
    (v) => object(v) && object(v.modes) && v.modes[id] === mode)
}
