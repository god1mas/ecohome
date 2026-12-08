import { API_BASE_URL } from '../config'
import type { CommandAck, CommandPublished, DeviceId, Health, RoomResponse, Status, Telemetry } from './contract'
import { isCommandAck, isTelemetry, ROOM_IDS } from './contract'

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

export async function request(path: string, init?: RequestInit): Promise<unknown> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { cache: 'no-store', ...init })
  } catch {
    throw new ApiError(0, 'Backend tidak dapat dihubungi')
  }
  if (!response.ok) throw new ApiError(response.status, `Permintaan gagal (HTTP ${response.status})`)
  if (response.status === 204) return null
  try { return await response.json() } catch { throw new ApiError(response.status, 'Respons backend bukan JSON valid') }
}

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const data = await request('/api/health', { signal }) as Health
  if (data?.status !== 'ok' || data.service !== 'ecohome-api' ||
      typeof data.version !== 'string' ||
      !['unconfigured', 'connecting', 'connected', 'disconnected'].includes(data.mqtt))
    throw new Error('Respons health tidak sesuai')
  return data
}

export async function getStatus(signal?: AbortSignal): Promise<Status> {
  const data = await request('/api/status', { signal }) as Status
  if (data?.service !== 'ecohome-api' || !data.mqtt ||
      !['unconfigured', 'connecting', 'connected', 'disconnected'].includes(data.mqtt.connection) ||
      !Number.isInteger(data.mqtt.expected_subscriptions) ||
      !Array.isArray(data.mqtt.confirmed_subscriptions) ||
      !Array.isArray(data.mqtt.failed_subscriptions))
    throw new Error('Respons status tidak sesuai')
  return data
}

export async function getRooms(signal?: AbortSignal): Promise<RoomResponse[]> {
  const data = await request('/api/rooms', { signal }) as { rooms?: RoomResponse[] }
  if (!Array.isArray(data?.rooms)) throw new Error('Respons ruang tidak sesuai')
  return data.rooms.filter((room) => ROOM_IDS.some((id) => id === room?.room_id) &&
    (room.telemetry === null || (isTelemetry(room.telemetry) && room.telemetry.room_id === room.room_id)))
}

export async function getLatestTelemetry(signal?: AbortSignal): Promise<Telemetry[]> {
  const data = await request('/api/telemetry/latest', { signal }) as { rooms?: unknown[] }
  if (!Array.isArray(data?.rooms)) throw new Error('Respons telemetri tidak sesuai')
  return data.rooms.filter(isTelemetry)
}

export async function postCommand(deviceId: DeviceId, isOn: boolean, signal?: AbortSignal): Promise<CommandPublished> {
  const data = await request('/api/commands', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ device_id: deviceId, is_on: isOn }), signal,
  }) as CommandPublished
  if (data?.status !== 'published' || typeof data.command_id !== 'string' ||
      data.device_id !== deviceId || data.is_on !== isOn) throw new Error('Respons perintah tidak sesuai')
  return data
}

export async function getCommandAck(commandId: string, signal?: AbortSignal): Promise<CommandAck | null> {
  try {
    const data = await request(`/api/commands/${encodeURIComponent(commandId)}`, { signal })
    if (!isCommandAck(data)) throw new Error('Acknowledgment tidak valid')
    return data
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

export function websocketUrl(): string {
  const url = new URL(API_BASE_URL)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.pathname = '/ws/telemetry'
  url.search = ''
  return url.toString()
}
