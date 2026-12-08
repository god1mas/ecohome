import type { Recommendation } from './lib/advisor'
import type { useAdvisor } from './hooks/useAdvisor'

export function AdvisorAction({ item, advisor, ready, compact = false }: {
  item: Recommendation; advisor: ReturnType<typeof useAdvisor>; ready: boolean; compact?: boolean
}) {
  const busy = Boolean(advisor.pending[item.device_id])
  const priorityOnly = item.action_block_reason === 'Prioritas jadwal/manual aktif untuk perangkat ini'
  const enabled = ready && !busy && (item.actionable || priorityOnly)
  const run = () => {
    if (priorityOnly) {
      if (!window.confirm(`Ambil alih prioritas ${item.device_id} dan kirim perintah OFF ke ESP32? Prioritas perangkat lain tidak berubah.`)) return
      void advisor.apply(item.device_id, true)
    } else if (item.actionable) void advisor.apply(item.device_id)
  }
  return <div className={compact ? 'mt-2' : 'mt-4'}>
    {item.action_block_reason && <p className="mb-2 text-xs text-amber-700">Tindakan tertahan: {item.action_block_reason}</p>}
    <button type="button" disabled={!enabled} onClick={run} className={'rounded-lg bg-green-700 px-3 py-2 text-sm text-white disabled:opacity-50 ' + (compact ? '' : 'font-medium')}>
      {busy ? 'Menunggu ack ESP32…' : priorityOnly ? 'Konfirmasi ambil alih & matikan' : 'Terapkan: matikan'}
    </button>
  </div>
}
