/**
 * 数据清洗模块 TypeScript 类型定义
 */

// ── 清洗配置 ────────────────────────────────────────────────────────────────

export interface CleaningConfig {
  numeric_strategy: 'median' | 'mean' | 'zero'
  categorical_strategy: 'mode' | 'missing_label'
  outlier_method: 'cap' | 'remove' | 'none'
  iqr_multiplier: number
  enable_masking: boolean
  chunk_size: number
}

// ── 质量评分 ────────────────────────────────────────────────────────────────

export interface QualityScore {
  overall: number
  completeness: number
  uniqueness: number
  type_consistency: number
  financial_validity: number
  compliance: number
}

// ── 清洗报告 ────────────────────────────────────────────────────────────────

export interface CleaningReport {
  task_id: string
  original_shape: [number, number]
  final_shape: [number, number]
  duplicates_removed: number
  column_renames: Record<string, string>
  type_conversions: Record<string, TypeConversion>
  missing_values: Record<string, MissingValueAction>
  outliers: Record<string, OutlierAction>
  masking: MaskingReport | null
  quality_score: QualityScore | null
  preview_original: Record<string, any>[]
  preview_cleaned: Record<string, any>[]
  duration_seconds: number
}

export interface TypeConversion {
  original: string
  converted_to: string
  note?: string
}

export interface MissingValueAction {
  missing_pct: number
  action: string
}

export interface OutlierAction {
  n_outliers: number
  bounds: [number, number]
  action: string
}

export interface MaskingReport {
  masked_columns: MaskedColumn[]
  total_masked: number
}

export interface MaskedColumn {
  column: string
  category: string
  method: string
}

// ── 清洗进度（WebSocket 推送格式） ──────────────────────────────────────────

export interface CleaningProgress {
  task_id: string
  step: number
  total_steps: number
  step_name: string
  percent: number
  status: 'running' | 'completed' | 'failed'
  timestamp?: string
  error?: string
}

// ── API 响应 ────────────────────────────────────────────────────────────────

export interface CleaningResponse {
  task_id: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  progress: number
  report: CleaningReport | null
  error: string | null
  created_at: string
}

// ── 八步清洗流水线步骤常量 ──────────────────────────────────────────────────

export interface CleaningStepInfo {
  key: number
  label: string
  icon: string
}

export const CLEANING_STEPS: CleaningStepInfo[] = [
  { key: 0, label: '标准化列名', icon: 'Edit' },
  { key: 1, label: '文本规范化', icon: 'Document' },
  { key: 2, label: '移除重复行', icon: 'CopyDocument' },
  { key: 3, label: '智能类型检测', icon: 'Search' },
  { key: 4, label: '二次文本规范化', icon: 'Refresh' },
  { key: 5, label: '缺失值处理', icon: 'Warning' },
  { key: 6, label: '异常值处理', icon: 'WarningFilled' },
  { key: 7, label: '数据脱敏', icon: 'Lock' },
]
