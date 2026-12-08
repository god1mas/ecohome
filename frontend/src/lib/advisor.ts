import { request } from './api'
import { DEVICES, ROOM_IDS } from './contract'
import type { DeviceId, RoomId } from './contract'

export type Scores = { accuracy: number; precision: Record<'0' | '1', number>; recall: Record<'0' | '1', number>; f1: Record<'0' | '1', number>; support: Record<'0' | '1', number>; confusion_matrix: number[][] }
export type ModelMetadata = { model_type: 'DecisionTreeClassifier'; source: 'synthetic'; train_rows: number; test_rows: number; train_scenarios: number; test_scenarios: number; class_distribution: Record<'0' | '1', number>; metrics: Scores; majority_baseline: Scores; label_rule_baseline: Scores; feature_importance: Record<string, number>; tree_depth: number; tree_leaves: number; features: string[] }
export type ModelInfo = { status: 'available' | 'unavailable'; reason: string | null; metadata: ModelMetadata | null; score_note: string }
export type Assessment = { device_id: DeviceId; room_id: RoomId; status: 'predicted' | 'skipped'; reason: string | null; predicted_class: 0 | 1 | null; model_score: number | null }
export type Recommendation = { recommendation_id: DeviceId; device_id: DeviceId; room_id: RoomId; predicted_class: 1; model_score: number; explanation: string; proposed_is_on: false; potential_power_reduction_w: number; hypothetical_one_hour_kwh: number; hypothetical_one_hour_cost_rp: number; observations: { temperature_c: number; humidity_pct: number; light_lux: number; motion_detected: number; received_at_utc: string }; actionable: boolean; action_block_reason: string | null }
export type Recommendations = { model_status: 'available' | 'unavailable'; mqtt_connected: boolean; fresh_rooms: number; assessments: Assessment[]; recommendations: Recommendation[] }
export type Decision = { id: string; recommendation_id: DeviceId; device_id: DeviceId; at_utc: string; status: 'dismissed' | 'published' | 'confirmed' | 'rejected' | 'timeout' | 'unknown_after_restart'; command_id: string | null; detail: string }
export type History = { decisions: Decision[]; persistence: 'ok' | 'error' | 'disabled' }

const object = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const deviceId = (value: unknown): value is DeviceId => typeof value === 'string' && value in DEVICES
const roomId = (value: unknown): value is RoomId => ROOM_IDS.some((room) => room === value)
const numeric = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)
function valid<T>(value: unknown, check: (value: unknown) => boolean): T {
  if (!check(value)) throw new Error('Respons AI backend tidak sesuai')
  return value as T
}

export async function getAdvisor(signal?: AbortSignal) {
  const [rawModel, rawRec, rawHistory] = await Promise.all([
    request('/api/ai/model', { signal }), request('/api/ai/recommendations', { signal }),
    request('/api/ai/history?limit=30', { signal }),
  ])
  const model = valid<ModelInfo>(rawModel, (v) => object(v) && ['available', 'unavailable'].includes(String(v.status)) &&
    (v.metadata === null || (object(v.metadata) && object(v.metadata.metrics) && object(v.metadata.feature_importance))) && typeof v.score_note === 'string')
  const recommendations = valid<Recommendations>(rawRec, (v) => object(v) && typeof v.mqtt_connected === 'boolean' &&
    Number.isInteger(v.fresh_rooms) && Array.isArray(v.assessments) && v.assessments.length === 6 &&
    v.assessments.every((a) => object(a) && deviceId(a.device_id) && roomId(a.room_id) && ['predicted', 'skipped'].includes(String(a.status))) &&
    Array.isArray(v.recommendations) && v.recommendations.every((r) => object(r) && deviceId(r.device_id) && r.recommendation_id === r.device_id && roomId(r.room_id) &&
      r.predicted_class === 1 && numeric(r.model_score) && r.model_score >= 0 && r.model_score <= 1 && r.proposed_is_on === false &&
      numeric(r.potential_power_reduction_w) && numeric(r.hypothetical_one_hour_kwh) && numeric(r.hypothetical_one_hour_cost_rp) &&
      typeof r.explanation === 'string' && object(r.observations) && typeof r.actionable === 'boolean'))
  const history = valid<History>(rawHistory, (v) => object(v) && Array.isArray(v.decisions) && v.decisions.every((d) => object(d) &&
    deviceId(d.device_id) && typeof d.status === 'string' && typeof d.at_utc === 'string') && ['ok', 'error', 'disabled'].includes(String(v.persistence)))
  return { model, recommendations, history }
}

export async function applyRecommendation(id: DeviceId, takeoverPriority = false) {
  return valid<{ status: 'published'; command_id: string; device_id: DeviceId; is_on: false }>(
    await request(`/api/ai/recommendations/${id}/apply`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ takeover_priority: takeoverPriority }) }),
    (v) => object(v) && v.status === 'published' && v.device_id === id && v.is_on === false && typeof v.command_id === 'string')
}

export async function dismissRecommendation(id: DeviceId) {
  return valid<{ status: 'dismissed'; recommendation_id: DeviceId }>(
    await request(`/api/ai/recommendations/${id}/dismiss`, { method: 'POST' }),
    (v) => object(v) && v.status === 'dismissed' && v.recommendation_id === id)
}
