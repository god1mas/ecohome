import { useCallback, useEffect, useState } from 'react'
import { request } from '../lib/api'
import type { DeviceId } from '../lib/contract'

type PriorityView = { manual_holds: DeviceId[]; schedule_holds: DeviceId[];
  manual_hold_minutes: number; manual_expires_at: Partial<Record<DeviceId, string | null>>; persistence: string }

export function usePriorities() {
  const [data, setData] = useState<PriorityView | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const refresh = useCallback(async () => {
    try {
      const view = await request('/api/schedules') as PriorityView
      if (!Array.isArray(view.manual_holds) || !Array.isArray(view.schedule_holds)) throw new Error('Status prioritas tidak valid')
      setData(view); setError(null)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Prioritas tidak tersedia') }
  }, [])
  useEffect(() => {
    const initial = window.setTimeout(() => void refresh(), 0)
    const timer = window.setInterval(() => void refresh(), 5000)
    return () => { window.clearTimeout(initial); window.clearInterval(timer) }
  }, [refresh])
  const release = async (id?: DeviceId) => {
    if (busy) return
    setBusy(true)
    try {
      if (id === undefined && !window.confirm('Lepaskan seluruh prioritas manual dan jadwal? Tidak ada perangkat yang akan berubah.')) return
      await request(id ? '/api/schedules/release/' + id : '/api/schedules/release-all', { method: 'POST' })
      await refresh()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Gagal melepas prioritas') }
    finally { setBusy(false) }
  }
  const label = (id: DeviceId) => data?.manual_holds.includes(id) ? 'Manual' :
    data?.schedule_holds.includes(id) ? 'Jadwal' : 'Otomasi sensor tersedia'
  const held = (id: DeviceId) => Boolean(data?.manual_holds.includes(id) || data?.schedule_holds.includes(id))
  return { data, busy, error, refresh, release, label, held }
}
