import { request, ApiError } from './api'
import type { RoomId, SensorName, SensorReadings, SensorSources } from './contract'

export type SimulationMode = 'live' | 'simulation' | 'unknown'
export type SimulationState = {
  mode: SimulationMode
  confirmed: boolean
  mqtt_connected: boolean
  negotiation?: { status: string; attempts: number; acknowledged: boolean; command_id: string | null }
  rooms: { room_id: RoomId; fresh: boolean; sensor_mode: 'live' | 'simulation' | null;
    raw_sensors: SensorReadings | null; sensor_sources: SensorSources | null; received_at_utc: string | null }[]
}
export type ClockState = { mode: SimulationMode; ready: boolean; now: string; actual_now: string; virtual_now?: string;
  speed: 1 | 10 | 60 | 120; playing: boolean; epoch: number; timezone: 'Asia/Jakarta'; source: 'actual' | 'virtual' | 'unconfirmed' }
export type SensorCommand = { operation: 'mode'; mode: 'live' | 'simulation' } |
  { operation: 'set'; room_id: RoomId; sensor: SensorName; value: number | boolean } |
  { operation: 'clear'; room_id: RoomId; sensor: SensorName }
export type ClockCommand = { action: 'play' | 'pause' | 'reset' } |
  { action: 'speed'; speed: 1 | 10 | 60 | 120 } | { action: 'seek'; at: string }

export async function getSimulationState(): Promise<SimulationState> {
  const data = await request('/api/simulation/state') as SimulationState
  if (!data || !['live', 'simulation', 'unknown'].includes(data.mode) ||
      typeof data.confirmed !== 'boolean' || typeof data.mqtt_connected !== 'boolean' ||
      !Array.isArray(data.rooms) || data.rooms.length !== 3) throw new Error('Status simulasi tidak valid')
  return data
}
export async function getClock(): Promise<ClockState> {
  const data = await request('/api/clock') as ClockState
  if (!data || !['live', 'simulation', 'unknown'].includes(data.mode) ||
      !Number.isFinite(Date.parse(data.now)) || ![1, 10, 60, 120].includes(data.speed) ||
      typeof data.playing !== 'boolean') throw new Error('Jam backend tidak valid')
  return data
}
export async function postSensorCommand(command: SensorCommand): Promise<string> {
  const data = await request('/api/simulation/commands', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(command) }) as { status?: string; command_id?: string }
  if (data?.status !== 'published' || typeof data.command_id !== 'string') throw new Error('Perintah sensor tidak valid')
  return data.command_id
}
export async function waitSensorAck(id: string): Promise<void> {
  for (let attempt = 0; attempt < 30; attempt++) {
    try {
      const ack = await request(`/api/simulation/commands/${encodeURIComponent(id)}`) as
        { command_id?: string; message_type?: string; ok?: boolean; error?: string }
      if (ack.command_id !== id || ack.message_type !== 'sensor_ack' || typeof ack.ok !== 'boolean')
        throw new Error('Konfirmasi ESP32 tidak cocok')
      if (!ack.ok) throw new Error(`ESP32 menolak perintah: ${ack.error ?? 'tidak diketahui'}`)
      return
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error
    }
    await new Promise((resolve) => window.setTimeout(resolve, 500))
  }
  throw new Error('Waktu tunggu konfirmasi ESP32 habis')
}
export async function postClockCommand(command: ClockCommand): Promise<ClockState> {
  const data = await request('/api/clock', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(command) }) as ClockState
  if (!data || !Number.isFinite(Date.parse(data.now))) throw new Error('Respons jam tidak valid')
  return data
}
