import { useCallback, useEffect, useState } from 'react'
import { getClock, getSimulationState, postClockCommand, postSensorCommand, waitSensorAck } from '../lib/simulation'
import type { ClockCommand, ClockState, SensorCommand, SimulationState } from '../lib/simulation'

export function useSimulation() {
  const [state, setState] = useState<SimulationState | null>(null)
  const [clock, setClock] = useState<ClockState | null>(null)
  const [pending, setPending] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const refresh = useCallback(async () => {
    const [modeResult, clockResult] = await Promise.allSettled([getSimulationState(), getClock()])
    if (modeResult.status === 'fulfilled') setState(modeResult.value)
    if (clockResult.status === 'fulfilled') setClock(clockResult.value)
    setError(modeResult.status === 'rejected' || clockResult.status === 'rejected' ? 'Status simulasi belum tersedia' : null)
  }, [])
  useEffect(() => {
    const first = window.setTimeout(() => { void refresh() }, 0)
    const timer = window.setInterval(() => { void refresh() }, 1000)
    return () => { window.clearTimeout(first); window.clearInterval(timer) }
  }, [refresh])
  const sensor = async (command: SensorCommand) => {
    if (pending) return
    setPending(true); setFeedback(null)
    try {
      const id = await postSensorCommand(command)
      await waitSensorAck(id)
      await refresh()
      setFeedback('ESP32 mengonfirmasi perintah. Menunggu telemetri berikutnya untuk status akhir.')
    } catch (cause) { setFeedback(cause instanceof Error ? cause.message : 'Perintah sensor gagal') }
    finally { setPending(false) }
  }
  const controlClock = async (command: ClockCommand) => {
    if (pending) return
    setPending(true); setFeedback(null)
    try { setClock(await postClockCommand(command)) }
    catch (cause) { setFeedback(cause instanceof Error ? cause.message : 'Pengaturan jam gagal') }
    finally { setPending(false) }
  }
  return { state, clock, pending, feedback, error, refresh, sensor, controlClock }
}
