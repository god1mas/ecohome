import { useCallback, useEffect, useRef, useState } from 'react'
import { getCommandAck } from '../lib/api'
import { applyRecommendation, dismissRecommendation, getAdvisor } from '../lib/advisor'
import type { DeviceId } from '../lib/contract'

type AdvisorData = Awaited<ReturnType<typeof getAdvisor>>
type Feedback = { tone: 'success' | 'error'; message: string }

export function useAdvisor() {
  const [data, setData] = useState<AdvisorData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<Partial<Record<DeviceId, boolean>>>({})
  const [feedback, setFeedback] = useState<Partial<Record<DeviceId, Feedback>>>({})
  const active = useRef(new Set<DeviceId>())
  const controllers = useRef(new Set<AbortController>())
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const next = await getAdvisor(signal)
      if (!signal?.aborted) { setData(next); setError(null) }
    } catch (cause) {
      if (!signal?.aborted) setError(cause instanceof Error ? cause.message : 'Layanan AI tidak tersedia')
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    const initial = window.setTimeout(() => void refresh(controller.signal), 0)
    const timer = window.setInterval(() => void refresh(controller.signal), 5000)
    const current = controllers.current
    return () => { controller.abort(); window.clearTimeout(initial); window.clearInterval(timer); current.forEach((item) => item.abort()) }
  }, [refresh])
  const apply = async (id: DeviceId, takeoverPriority = false) => {
    if (active.current.has(id)) return
    active.current.add(id)
    const controller = new AbortController()
    controllers.current.add(controller)
    setPending((previous) => ({ ...previous, [id]: true }))
    setFeedback((previous) => ({ ...previous, [id]: undefined }))
    try {
      const command = await applyRecommendation(id, takeoverPriority)
      const deadline = Date.now() + 15000
      while (Date.now() < deadline && !controller.signal.aborted) {
        const ack = await getCommandAck(command.command_id, controller.signal)
        if (ack) {
          if (ack.command_id !== command.command_id || ack.device_id !== id || ack.is_on !== false) throw new Error('Ack tidak cocok')
          if (!ack.ok) throw new Error('ESP32 menolak perintah')
          setFeedback((previous) => ({ ...previous, [id]: { tone: 'success', message: 'ESP32 mengonfirmasi perangkat mati.' } }))
          await refresh(controller.signal)
          return
        }
        await new Promise<void>((resolve) => window.setTimeout(resolve, 800))
      }
      if (!controller.signal.aborted) throw new Error('Ack tidak diterima dalam 15 detik')
    } catch (cause) {
      if (!controller.signal.aborted) setFeedback((previous) => ({ ...previous, [id]: { tone: 'error', message: cause instanceof Error ? cause.message : 'Gagal menerapkan saran' } }))
    } finally {
      active.current.delete(id)
      controllers.current.delete(controller)
      if (!controller.signal.aborted) setPending((previous) => ({ ...previous, [id]: false }))
    }
  }
  const dismiss = async (id: DeviceId) => {
    if (active.current.has(id)) return
    active.current.add(id)
    setPending((previous) => ({ ...previous, [id]: true }))
    try { await dismissRecommendation(id); await refresh(); setFeedback((previous) => ({ ...previous, [id]: { tone: 'success', message: 'Saran ditutup.' } })) }
    catch (cause) { setFeedback((previous) => ({ ...previous, [id]: { tone: 'error', message: cause instanceof Error ? cause.message : 'Gagal menutup saran' } })) }
    finally { active.current.delete(id); setPending((previous) => ({ ...previous, [id]: false })) }
  }
  return { data, loading, error, pending, feedback, refresh, apply, dismiss }
}
