/**
 * LLM Copilot 模块 TypeScript 类型定义
 */

// ── 聊天消息 ──────────────────────────────────────────────────────────────────

export interface CopilotMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  chart?: ChartData | null
  toolCalls?: ToolCallInfo[] | null
  timestamp: string
  isStreaming?: boolean
}

// ── 工具调用 ──────────────────────────────────────────────────────────────────

export interface ToolCallInfo {
  name: string
  arguments: Record<string, any>
  result?: string | Record<string, any>
  status: 'pending' | 'running' | 'done' | 'error'
}

// ── 图表数据（LLM 输出的 chart JSON，前端映射到 ECharts 配置） ─────────────────

export type ChartType = 'line' | 'bar' | 'radar' | 'pie' | 'heatmap' | 'gauge' | 'scatter' | 'table'

export interface ChartData {
  chart_type: ChartType
  title: string
  data: {
    labels?: string[]
    series?: ChartSeries[]
    indicators?: { name: string; max: number }[] // radar
    xLabels?: string[]  // heatmap
    yLabels?: string[]  // heatmap
    value?: number      // gauge
    max?: number        // gauge
    label?: string      // gauge
    columns?: string[]  // table
    rows?: any[][]      // table
    [key: string]: any
  }
  options?: Record<string, any>
}

export interface ChartSeries {
  name: string
  data: (number | null)[]
  type?: string
}

// ── SSE 事件 ──────────────────────────────────────────────────────────────────

export type CopilotEventType = 'intent' | 'tool_call' | 'content' | 'chart' | 'done' | 'error' | 'mode'

export interface CopilotStreamEvent {
  event: CopilotEventType
  data: any
}

// ── Copilot 报告 ─────────────────────────────────────────────────────────────

export interface CopilotReport {
  id: string
  user_id: string
  title: string
  content: string
  summary?: string | null
  cleaning_task_id?: string | null
  analysis_symbol?: string | null
  risk_symbol?: string | null
  tags?: string[] | null
  chart_data?: ChartData | null
  created_at: string
}

// ── 图表类型中文标签 ──────────────────────────────────────────────────────────

export const CHART_TYPE_LABELS: Record<ChartType, string> = {
  line: '折线图',
  bar: '柱状图',
  radar: '雷达图',
  pie: '饼图',
  heatmap: '热力图',
  gauge: '仪表盘',
  scatter: '散点图',
  table: '数据表格',
}
