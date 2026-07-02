/**
 * 金融风控 TypeScript 类型定义
 */

export interface VaRResult {
  var: number
  confidence: number
  method: string
  var_pct: number
}

export interface VolatilityResult {
  daily_vol: number
  annual_vol: number
  window: number
}

export interface MaxDrawdownResult {
  max_drawdown: number
  max_drawdown_pct: number
  peak_date: string | null
  trough_date: string | null
}

export interface CorrelationResult {
  matrix: number[][]
  labels: string[]
  method: string
}

export interface CreditScoreResult {
  z_score: number
  zone: 'safe' | 'grey' | 'distress'
  components: Record<string, number>
}

export interface AnomalyResult {
  n_anomalies: number
  anomaly_pct: number
  labels: number[]
  scores: number[]
  top_anomaly_indices: number[]
  method: string
}

export interface RiskAssessmentResponse {
  symbol: string
  var: VaRResult
  volatility: VolatilityResult
  max_drawdown: MaxDrawdownResult
  correlation: CorrelationResult | null
  credit_score: CreditScoreResult | null
  anomalies: AnomalyResult
  assessed_at: string
}

/** 风险区间颜色映射 */
export const RISK_ZONE_COLORS: Record<string, string> = {
  safe: '#22c55e',
  grey: '#f59e0b',
  distress: '#ef4444',
}

/** 风险区间中文标签 */
export const RISK_ZONE_LABELS: Record<string, string> = {
  safe: '安全区',
  grey: '灰色区',
  distress: '困境区',
}

/** 风控指标卡片类型 */
export type RiskMetricKey = 'var' | 'volatility' | 'maxDrawdown' | 'anomalies'

export interface RiskMetricCard {
  key: RiskMetricKey
  title: string
  value: string
  subtitle: string
  color: string
}
