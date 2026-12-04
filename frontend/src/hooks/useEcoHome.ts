import { useCallback, useEffect, useRef, useState } from 'react'
import { getCommandAck, getHealth, getLatestTelemetry, getRooms, getStatus, postCommand, websocketUrl } from '../lib/api'
import { DEVICES, isFresh, isTelemetry, ROOM_IDS } from '../lib/contract'
import type { DeviceId, Health, RoomId, Status, Telemetry } from '../lib/contract'

type Feedback = { tone: 'success' | 'error'; message: string }
type Pending = { desired: boolean; commandId: string | null }
type Override = { isOn: boolean; receivedAt: string }
const HISTORY_LIMIT = 90
const HISTORY_WINDOW_MS = 30 * 60 * 1000

export function useEcoHome() {
  const [health, setHealth] = useState<Health | null>(null)
  const [status, setStatus] = useState<Status | null>(null)
  const [backendOnline, setBackendOnline] = useState(false)
  const [socketConnected, setSocketConnected] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [samples, setSamples] = useState<Partial<Record<RoomId, Telemetry>>>({})
  const [history, setHistory] = useState<Telemetry[]>([])
  const [pending, setPending] = useState<Partial<Record<DeviceId, Pending>>>({})
  const [feedback, setFeedback] = useState<Partial<Record<DeviceId, Feedback>>>({})
  const [overrides, setOverrides] = useState<Partial<Record<DeviceId, Override>>>({})
  const [now, setNow] = useState(() => Date.now())
  const activeCommands = useRef(new Set<DeviceId>())
  const commandControllers = useRef(new Set<AbortController>())

  const ingest = useCallback((sample: unknown) => {
    if (!isTelemetry(sample)) return
    setSamples((previous) => {
      const current = previous[sample.room_id]
      if (current && Date.parse(current.received_at_utc) >= Date.parse(sample.received_at_utc)) return previous
      return { ...previous, [sample.room_id]: sample }
    })
    setHistory((previous) => {
      if (previous.some((entry) => entry.room_id === sample.room_id &&
        entry.received_at_utc === sample.received_at_utc)) return previous
      const cutoff = Date.now() - HISTORY_WINDOW_MS
      return [...previous, sample]
        .filter((entry) => Date.parse(entry.received_at_utc) >= cutoff)
        .sort((a, b) => Date.parse(a.received_at_utc) - Date.parse(b.received_at_utc))
        .slice(-HISTORY_LIMIT)
    })
  }, [])

  useEffect(() => {
    let disposed = false
    let currentRequest: AbortController | null = null
    const refresh = async () => {
      currentRequest?.abort()
      const controller = new AbortController()
      currentRequest = controller
      const results = await Promise.allSettled([
        getHealth(controller.signal), getStatus(controller.signal),
        getRooms(controller.signal), getLatestTelemetry(controller.signal),
      ])
      if (disposed || controller.signal.aborted) return
      const [healthResult, statusResult, roomsResult, latestResult] = results
      if (healthResult.status === 'fulfilled') {
        setHealth(healthResult.value)
        setBackendOnline(true)
      } else {
        setHealth(null)
        setBackendOnline(false)
      }
      if (statusResult.status === 'fulfilled') setStatus(statusResult.value)
      else setStatus(null)
      if (roomsResult.status === 'fulfilled') {
        roomsResult.value.forEach((room) => { if (room.telemetry) ingest(room.telemetry) })
      }
      if (latestResult.status === 'fulfilled') latestResult.value.forEach(ingest)
      setError(healthResult.status === 'rejected' ? 'Backend tidak dapat dihubungi.' :
        statusResult.status === 'rejected' ? 'Status sistem belum tersedia.' :
          roomsResult.status === 'rejected' && latestResult.status === 'rejected' ?
            'Data ruang belum dapat dimuat.' : null)
      setLoading(false)
    }
    void refresh()
    const poll = window.setInterval(() => { void refresh() }, 8000)
    return () => { disposed = true; currentRequest?.abort(); window.clearInterval(poll) }
  }, [ingest])

  useEffect(() => {
    let disposed = false
    let socket: WebSocket | null = null
    let retryTimer: number | undefined
    let delay = 1000
    const connect = () => {
      if (disposed) return
      try {
        socket = new WebSocket(websocketUrl())
        socket.onopen = () => { if (!disposed) { setSocketConnected(true); delay = 1000 } }
        socket.onmessage = (event) => {
          try {
            const message: unknown = JSON.parse(event.data as string)
            if (typeof message !== 'object' || message === null) return
            if ('type' in message && message.type === 'snapshot' && 'rooms' in message && Array.isArray(message.rooms))
              message.rooms.forEach(ingest)
            if ('type' in message && message.type === 'telemetry' && 'room' in message) ingest(message.room)
          } catch { /* Invalid events are ignored; HTTP polling remains active. */ }
        }
        socket.onerror = () => { socket?.close() }
        socket.onclose = () => {
          if (disposed) return
          setSocketConnected(false)
          retryTimer = window.setTimeout(connect, delay)
          delay = Math.min(delay * 2, 20000)
        }
      } catch {
        setSocketConnected(false)
        retryTimer = window.setTimeout(connect, delay)
        delay = Math.min(delay * 2, 20000)
      }
    }
    connect()
    return () => {
      disposed = true
      window.clearTimeout(retryTimer)
      socket?.close()
    }
  }, [ingest])

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    const controllers = commandControllers.current
    return () => { window.clearInterval(timer); controllers.forEach((controller) => controller.abort()) }
  }, [])

  const mqttConnected = backendOnline && status?.mqtt.connection === 'connected'
  const liveRooms = ROOM_IDS.filter((room) => mqttConnected && isFresh(samples[room] ?? null, now))

  const send = useCallback(async (deviceId: DeviceId, desired: boolean) => {
    if (activeCommands.current.has(deviceId) || !mqttConnected ||
        !isFresh(samples[DEVICES[deviceId].roomId] ?? null, Date.now())) return
    activeCommands.current.add(deviceId)
    const controller = new AbortController()
    commandControllers.current.add(controller)
    setPending((previous) => ({ ...previous, [deviceId]: { desired, commandId: null } }))
    setFeedback((previous) => ({ ...previous, [deviceId]: undefined }))
    try {
      const published = await postCommand(deviceId, desired, controller.signal)
      setPending((previous) => ({ ...previous, [deviceId]: { desired, commandId: published.command_id } }))
      const deadline = Date.now() + 15000
      while (Date.now() < deadline && !controller.signal.aborted) {
        const ack = await getCommandAck(published.command_id, controller.signal)
        if (ack) {
          if (ack.command_id !== published.command_id || ack.device_id !== deviceId || ack.is_on !== desired)
            throw new Error('Acknowledgment tidak cocok dengan perintah')
          if (!ack.ok) throw new Error('Perangkat menolak perintah')
          setOverrides((previous) => ({ ...previous, [deviceId]: { isOn: ack.is_on, receivedAt: ack.received_at_utc } }))
          setFeedback((previous) => ({ ...previous, [deviceId]: { tone: 'success', message: desired ? 'Berhasil dinyalakan' : 'Berhasil dimatikan' } }))
          return
        }
        await new Promise<void>((resolve) => window.setTimeout(resolve, 900))
      }
      if (!controller.signal.aborted)
        setFeedback((previous) => ({ ...previous, [deviceId]: { tone: 'error', message: 'Waktu tunggu habis; periksa perangkat' } }))
    } catch (cause) {
      if (!controller.signal.aborted)
        setFeedback((previous) => ({ ...previous, [deviceId]: { tone: 'error', message: cause instanceof Error ? cause.message : 'Perintah gagal' } }))
    } finally {
      activeCommands.current.delete(deviceId)
      commandControllers.current.delete(controller)
      if (!controller.signal.aborted) setPending((previous) => ({ ...previous, [deviceId]: undefined }))
    }
  }, [mqttConnected, samples])

  const confirmedOn = (deviceId: DeviceId, sample: Telemetry | null): boolean | null => {
    if (!sample) return null
    const override = overrides[deviceId]
    if (override && Date.parse(override.receivedAt) >= Date.parse(sample.received_at_utc)) return override.isOn
    return sample.devices.find((device) => device.device_id === deviceId)?.is_on ?? null
  }

  return { health, status, backendOnline, socketConnected, loading, error, samples, history,
    now, mqttConnected, liveRooms, pending, feedback, confirmedOn, send }
}
