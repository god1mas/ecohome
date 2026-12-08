export const ROOM_IDS = ['living-room', 'bedroom', 'kitchen'] as const
export type RoomId = (typeof ROOM_IDS)[number]

export const ROOMS: Record<RoomId, { name: string; shortName: string }> = {
  'living-room': { name: 'Ruang Tamu', shortName: 'Tamu' },
  bedroom: { name: 'Kamar Tidur', shortName: 'Kamar' },
  kitchen: { name: 'Dapur', shortName: 'Dapur' },
}

export const DEVICES = {
  'living-room-lamp': { roomId: 'living-room', name: 'Lampu Ruang Tamu', shortName: 'Lampu', watts: 12, kind: 'lamp' },
  'living-room-ac': { roomId: 'living-room', name: 'AC Ruang Tamu', shortName: 'AC', watts: 750, kind: 'ac' },
  'bedroom-lamp': { roomId: 'bedroom', name: 'Lampu Kamar Tidur', shortName: 'Lampu', watts: 12, kind: 'lamp' },
  'bedroom-ac': { roomId: 'bedroom', name: 'AC Kamar Tidur', shortName: 'AC', watts: 500, kind: 'ac' },
  'kitchen-lamp': { roomId: 'kitchen', name: 'Lampu Dapur', shortName: 'Lampu', watts: 10, kind: 'lamp' },
  'kitchen-fan': { roomId: 'kitchen', name: 'Kipas Dapur', shortName: 'Kipas', watts: 45, kind: 'fan' },
} as const
export type DeviceId = keyof typeof DEVICES

export type MqttConnection = 'unconfigured' | 'connecting' | 'connected' | 'disconnected'
export type DeviceState = { device_id: DeviceId; rated_power_w: number; is_on: boolean }
export type SensorName = 'temperature_c' | 'humidity_pct' | 'light_lux' | 'motion_detected'
export type SensorReadings = Pick<Telemetry, SensorName>
export type SensorSources = Record<SensorName, 'raw' | 'override'>
export type Telemetry = {
  schema_version: 1 | 2
  message_type: 'telemetry'
  node_id: 'ecohome-esp32-01'
  room_id: RoomId
  sequence: number
  uptime_ms: number
  wifi_connected: boolean
  temperature_c: number | null
  humidity_pct: number | null
  light_lux: number | null
  motion_detected: boolean | null
  devices: [DeviceState, DeviceState]
  sensor_mode?: 'live' | 'simulation' | null
  raw_sensors?: SensorReadings | null
  sensor_sources?: SensorSources | null
  received_at_utc: string
}
export type Health = { status: 'ok'; service: 'ecohome-api'; version: string; mqtt: MqttConnection }
export type Status = {
  service: 'ecohome-api'
  mqtt: {
    connection: MqttConnection
    client_id: string
    expected_subscriptions: number
    confirmed_subscriptions: string[]
    failed_subscriptions: string[]
  }
  fresh_rooms: number
  rooms_with_telemetry: number
  persistence: 'ok' | 'error' | 'disabled'
  websocket_clients: number
}
export type RoomResponse = { room_id: RoomId; fresh: boolean; age_seconds: number | null; telemetry: Telemetry | null }
export type CommandPublished = { command_id: string; status: 'published'; device_id: DeviceId; is_on: boolean }
export type CommandAck = {
  schema_version: 1
  message_type: 'command_ack'
  node_id: 'ecohome-esp32-01'
  command_id: string
  device_id: DeviceId
  is_on: boolean
  ok: boolean
  received_at_utc: string
}

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)
const isRoomId = (value: unknown): value is RoomId => ROOM_IDS.some((room) => room === value)
const isFiniteInRange = (value: unknown, min: number, max: number) =>
  value === null || (typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max)

export function isTelemetry(value: unknown): value is Telemetry {
  if (!isObject(value) || (value.schema_version !== 1 && value.schema_version !== 2) || value.message_type !== 'telemetry' ||
      value.node_id !== 'ecohome-esp32-01' || !isRoomId(value.room_id) ||
      !Number.isInteger(value.sequence) || !(Number(value.sequence) > 0) ||
      !Number.isInteger(value.uptime_ms) || !(Number(value.uptime_ms) >= 0) ||
      typeof value.wifi_connected !== 'boolean' || typeof value.received_at_utc !== 'string' ||
      !Number.isFinite(Date.parse(value.received_at_utc)) ||
      !isFiniteInRange(value.temperature_c, -40, 80) ||
      !isFiniteInRange(value.humidity_pct, 0, 100) ||
      !isFiniteInRange(value.light_lux, 0, Number.MAX_VALUE) ||
      !(value.motion_detected === null || typeof value.motion_detected === 'boolean') ||
      !Array.isArray(value.devices) || value.devices.length !== 2) return false
  const expected = Object.entries(DEVICES).filter(([, device]) => device.roomId === value.room_id)
  if (value.schema_version === 2) {
    if (!['live', 'simulation'].includes(String(value.sensor_mode)) ||
        !isObject(value.raw_sensors) || !isObject(value.sensor_sources) ||
        !isFiniteInRange(value.raw_sensors.temperature_c, -40, 80) ||
        !isFiniteInRange(value.raw_sensors.humidity_pct, 0, 100) ||
        !isFiniteInRange(value.raw_sensors.light_lux, 0, Number.MAX_VALUE) ||
        !(value.raw_sensors.motion_detected === null || typeof value.raw_sensors.motion_detected === 'boolean')) return false
    for (const key of ['temperature_c', 'humidity_pct', 'light_lux', 'motion_detected'] as const) {
      const source = value.sensor_sources[key]
      if (source !== 'raw' && source !== 'override') return false
      if (source === 'override' && value.sensor_mode !== 'simulation') return false
      if (source === 'raw' && value[key] !== value.raw_sensors[key]) return false
    }
  }
  return value.devices.every((device: unknown, index: number) => isObject(device) &&
    device.device_id === expected[index][0] && device.rated_power_w === expected[index][1].watts &&
    typeof device.is_on === 'boolean')
}

export function isCommandAck(value: unknown): value is CommandAck {
  return isObject(value) && value.schema_version === 1 && value.message_type === 'command_ack' &&
    value.node_id === 'ecohome-esp32-01' && typeof value.command_id === 'string' &&
    typeof value.device_id === 'string' && value.device_id in DEVICES &&
    typeof value.is_on === 'boolean' && typeof value.ok === 'boolean' &&
    typeof value.received_at_utc === 'string' && Number.isFinite(Date.parse(value.received_at_utc))
}

export function sampleAgeSeconds(sample: Telemetry | null, now: number): number | null {
  if (!sample) return null
  const age = (now - Date.parse(sample.received_at_utc)) / 1000
  return Number.isFinite(age) ? Math.max(0, age) : null
}

export function isFresh(sample: Telemetry | null, now: number): boolean {
  const age = sampleAgeSeconds(sample, now)
  return age !== null && age >= 0 && age <= 15
}
