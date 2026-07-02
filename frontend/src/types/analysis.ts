/**
 * 金融分析 TypeScript 类型定义
 */

export interface PriceDataPoint {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface MACDData {
  macd: (number | null)[]
  signal: (number | null)[]
  histogram: (number | null)[]
}

export interface BollingerData {
  upper: (number | null)[]
  middle: (number | null)[]
  lower: (number | null)[]
}

export interface TechnicalIndicators {
  ma: Record<string, (number | null)[]>
  macd: MACDData | null
  rsi: (number | null)[] | null
  bollinger: BollingerData | null
}

export interface TrendAnalysis {
  overall_change_pct: number
  recent_20d_change_pct: number
  trend: 'bullish' | 'bearish' | 'sideways' | 'unknown'
  sma_20: number | null
  sma_60: number | null
  price_vs_sma20: number | null
}

export interface PricesResponse {
  symbol: string
  prices: PriceDataPoint[]
  count: number
}

export interface IndicatorsResponse {
  symbol: string
  indicators: TechnicalIndicators
}

export interface FullAnalysisResponse {
  symbol: string
  prices: PriceDataPoint[]
  indicators: TechnicalIndicators
  trend: TrendAnalysis
  fetched_at: string
}

/** 可切换的技术指标类型 */
export type IndicatorType = 'ma' | 'macd' | 'rsi' | 'bollinger'

export const INDICATOR_LABELS: Record<IndicatorType, string> = {
  ma: '移动平均线 MA',
  macd: 'MACD',
  rsi: 'RSI (14)',
  bollinger: '布林带',
}

/** 技术指标颜色映射 */
export const INDICATOR_COLORS: Record<string, string> = {
  ma5: '#3b82f0',
  ma10: '#f59e0b',
  ma20: '#a855f7',
  ma60: '#ef4444',
  macd_line: '#3b82f0',
  signal: '#ef4444',
  histogram_up: '#22c55e',
  histogram_down: '#ef4444',
  rsi: '#a855f7',
  bb_upper: '#64748b',
  bb_middle: '#f59e0b',
  bb_lower: '#64748b',
}
