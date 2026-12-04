import { useCallback, useEffect, useState } from 'react'
import { getEnergy, putAutomation, putDeviceMode, putTariff } from '../lib/energy'
import type { AutomationConfig } from '../lib/energy'
import type { DeviceId } from '../lib/contract'

type EnergyData = Awaited<ReturnType<typeof getEnergy>>

export function useEnergy() {
  const [data, setData] = useState<EnergyData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const result = await getEnergy(signal)
      if (signal?.aborted) return
      setData(result)
      setError(null)
    } catch (cause) {
      if (signal?.aborted) return
      setError(cause instanceof Error ? cause.message : 'Data energi tidak tersedia')
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    const initial = window.setTimeout(() => void refresh(controller.signal), 0)
    const timer = window.setInterval(() => void refresh(controller.signal), 5000)
    return () => { controller.abort(); window.clearTimeout(initial); window.clearInterval(timer) }
  }, [refresh])
  const save = async (action: () => Promise<unknown>) => {
    if (saving) return false
    setSaving(true)
    try { await action(); await refresh(); return true }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Pengaturan gagal disimpan'); return false }
    finally { setSaving(false) }
  }
  return { data, loading, error, saving, refresh,
    saveTariff: (value: number) => save(() => putTariff(value)),
    saveAutomation: (config: AutomationConfig) => save(() => putAutomation(config)),
    setMode: (id: DeviceId, mode: 'manual' | 'automatic') => save(() => putDeviceMode(id, mode)),
  }
}
