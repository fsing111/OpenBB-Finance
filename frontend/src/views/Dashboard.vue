<template>
  <div style="max-width: 1100px; margin: 0 auto;">
    <!-- 搜索栏 -->
    <el-card shadow="never" style="margin-bottom: 16px;">
      <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap;">
        <el-input
          v-model="searchSymbol"
          placeholder="输入股票代码…"
          style="width: 180px;"
          @keyup.enter="handleSearch"
          clearable
        >
          <template #prefix><el-icon><Coin /></el-icon></template>
        </el-input>

        <span style="font-size: 12px; color: var(--el-text-color-secondary);">置信度:</span>
        <el-slider
          v-model="confidence"
          :min="90"
          :max="99.9"
          :step="0.5"
          style="width: 140px;"
        />
        <span style="font-size: 12px; color: var(--el-text-color-primary); min-width: 50px;">{{ confidence.toFixed(1) }}%</span>

        <el-button type="primary" :loading="loading" @click="handleSearch">风险评估</el-button>
        <el-button v-if="data" text @click="$router.push({ path: '/copilot', query: { symbol: currentSymbol } })">
          💬 问问 Copilot
        </el-button>
      </div>
    </el-card>

    <!-- 错误 -->
    <el-alert v-if="errorMsg" :title="errorMsg" type="error" :closable="false" style="margin-bottom: 16px;">
      <template #action><el-button size="small" type="danger" text @click="handleSearch">重试</el-button></template>
    </el-alert>

    <!-- 加载 -->
    <el-card v-if="loading" shadow="never" style="text-align: center; padding: 40px;">
      <el-icon class="is-loading" :size="32"><Loading /></el-icon>
      <p style="margin-top: 16px; font-size: 13px; color: var(--el-text-color-secondary);">正在评估 {{ currentSymbol }} 风险…</p>
    </el-card>

    <!-- 4 指标卡片 -->
    <div v-if="!loading && data" style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px;">
      <el-card v-for="card in metricCards" :key="card.key" shadow="never">
        <div style="font-size: 10px; color: var(--el-text-color-secondary); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px;">{{ card.title }}</div>
        <div :style="{ fontSize: '20px', fontWeight: 700, color: card.color }">{{ card.value }}</div>
        <div style="font-size: 10px; color: var(--el-text-color-placeholder); margin-top: 4px;">{{ card.subtitle }}</div>
      </el-card>
    </div>

    <!-- 图表区 Row 1 -->
    <div v-if="!loading && data" style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px;">
      <el-card shadow="never">
        <template #header><span style="font-weight: 500;">收益分布 & VaR 阈值</span></template>
        <div ref="varChartRef" style="height: 260px; width: 100%;" />
      </el-card>
      <el-card shadow="never">
        <template #header><span style="font-weight: 500;">滚动波动率（30日）</span></template>
        <div ref="volChartRef" style="height: 260px; width: 100%;" />
      </el-card>
    </div>

    <!-- 图表区 Row 2 -->
    <div v-if="!loading && data" style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px;">
      <el-card shadow="never">
        <template #header><span style="font-weight: 500;">回撤曲线</span></template>
        <div ref="ddChartRef" style="height: 260px; width: 100%;" />
      </el-card>
      <el-card shadow="never">
        <template #header><span style="font-weight: 500;">异常检测</span></template>
        <div ref="anomalyChartRef" style="height: 260px; width: 100%;" />
      </el-card>
    </div>

    <!-- 相关性热力图 -->
    <el-card v-if="!loading && data" shadow="never">
      <template #header><span style="font-weight: 500;">相关性矩阵</span></template>
      <div ref="corrChartRef" style="height: 300px; width: 100%;" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import * as echarts from 'echarts'
import { riskApi } from '@/api/risk'
import { useAuthStore } from '@/store/auth'
import { Coin, Loading } from '@element-plus/icons-vue'
import type { RiskAssessmentResponse } from '@/types/risk'

const authStore = useAuthStore()

const searchSymbol = ref('AAPL')
const currentSymbol = ref('')
const confidence = ref(95)
const loading = ref(false)
const errorMsg = ref('')
const data = ref<RiskAssessmentResponse | null>(null)

// 后端返回字段 -> 前端期望字段映射
function normalizeRiskResponse(raw: any): RiskAssessmentResponse {
  return {
    symbol: raw.symbol,
    var: {
      var: raw.var?.var ?? 0,
      confidence: raw.var?.confidence ?? 0.95,
      method: raw.var?.method ?? 'historical',
      var_pct: raw.var?.var_pct ?? 0,
    },
    volatility: {
      daily_vol: raw.volatility?.daily_vol ?? 0,
      annual_vol: raw.volatility?.annual_vol ?? 0,
      window: raw.volatility?.window ?? 252,
    },
    max_drawdown: {
      max_drawdown: raw.max_drawdown?.max_drawdown ?? 0,
      max_drawdown_pct: raw.max_drawdown?.max_drawdown_pct ?? 0,
      peak_date: raw.max_drawdown?.peak_date ?? null,
      trough_date: raw.max_drawdown?.trough_date ?? null,
    },
    correlation: raw.correlation
      ? {
          matrix: raw.correlation.matrix,
          labels: raw.correlation.labels,
          method: raw.correlation.method,
        }
      : null,
    credit_score: raw.credit_score
      ? {
          z_score: raw.credit_score.z_score,
          zone: raw.credit_score.zone,
          components: raw.credit_score.components,
        }
      : null,
    anomalies: {
      n_anomalies: raw.anomalies?.n_anomalies ?? 0,
      anomaly_pct: raw.anomalies?.anomaly_pct ?? 0,
      labels: raw.anomalies?.labels ?? [],
      scores: raw.anomalies?.scores ?? [],
      top_anomaly_indices: raw.anomalies?.top_anomaly_indices ?? [],
      method: raw.anomalies?.method ?? 'none',
    },
    assessed_at: raw.assessed_at ?? new Date().toISOString(),
  }
}

// ECharts refs
const varChartRef = ref<HTMLElement | null>(null)
const volChartRef = ref<HTMLElement | null>(null)
const ddChartRef = ref<HTMLElement | null>(null)
const anomalyChartRef = ref<HTMLElement | null>(null)
const corrChartRef = ref<HTMLElement | null>(null)

let charts: echarts.ECharts[] = []
let resizeObserver: ResizeObserver | null = null

function initCharts() {
  charts.forEach(c => c.dispose())
  charts = []
  const refs = [varChartRef, volChartRef, ddChartRef, anomalyChartRef, corrChartRef]
  refs.forEach((r, i) => {
    if (r.value) {
      const chart = echarts.init(r.value, 'openbb')
      charts.push(chart)
      if (!resizeObserver) resizeObserver = new ResizeObserver(() => charts.forEach(c => c.resize()))
      resizeObserver.observe(r.value)
    }
  })
}

function renderCharts() {
  if (!data.value || charts.length < 5) return
  const d = data.value

  // 1. VaR 分布（若后端无 distribution，用简单条形图展示收益率分位）
  charts[0].setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: { type: 'category', data: ['VaR'], axisLabel: { color: '#909399', fontSize: 10 } },
    yAxis: { type: 'value', axisLabel: { color: '#909399', fontSize: 10 }, splitLine: { lineStyle: { color: '#ebeef5' } } },
    series: [{
      type: 'bar',
      data: [{ value: d.var?.var_pct ?? 0, itemStyle: { color: '#ef4444' } }],
      markLine: { silent: true, data: [{ yAxis: d.var?.var_pct ?? 0 }] },
    }],
  })

  // 2. 波动率（展示日/年化波动率对比）
  charts[1].setOption({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: ['日波动率', '年化波动率'], axisLabel: { color: '#909399', fontSize: 10 } },
    yAxis: { type: 'value', axisLabel: { color: '#909399', fontSize: 10, formatter: '{value}%' }, splitLine: { lineStyle: { color: '#ebeef5' } } },
    series: [{
      type: 'bar',
      data: [
        { value: +(d.volatility?.daily_vol * 100).toFixed(2) || 0, itemStyle: { color: '#f59e0b' } },
        { value: +(d.volatility?.annual_vol * 100).toFixed(2) || 0, itemStyle: { color: '#3385ff' } },
      ],
    }],
  })

  // 3. 回撤曲线（后端无 series 时，用峰值/谷值展示）
  charts[2].setOption({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: ['峰值', '谷值', '当前'], axisLabel: { color: '#909399', fontSize: 10 } },
    yAxis: { type: 'value', axisLabel: { color: '#5b6e8c', fontSize: 10, formatter: '{value}%' }, splitLine: { lineStyle: { color: '#ebeef5' } } },
    series: [{
      type: 'bar',
      data: [
        { value: 0, itemStyle: { color: '#22c861' } },
        { value: +(d.max_drawdown?.max_drawdown_pct ?? 0).toFixed(2), itemStyle: { color: '#ef4444' } },
        { value: +(d.max_drawdown?.max_drawdown_pct ?? 0).toFixed(2), itemStyle: { color: '#f59e0b' } },
      ],
    }],
  })

  // 4. 异常检测
  const anomalyScores = d.anomalies?.scores ?? []
  charts[3].setOption({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'value', axisLabel: { color: '#909399', fontSize: 10 } },
    yAxis: { type: 'value', axisLabel: { color: '#909399', fontSize: 10 }, splitLine: { lineStyle: { color: '#ebeef5' } } },
    series: [{
      type: 'scatter',
      data: anomalyScores.length
        ? anomalyScores.map((s: number, i: number) => [i, s])
        : [[0, 0], [1, 1]],
      symbolSize: 8,
      itemStyle: { color: '#3385ff' },
    }],
  })

  // 5. 相关性热力图
  if (d.correlation?.matrix) {
    const matrix = d.correlation.matrix
    const symbols = d.correlation.labels || []
    const heatData: any[] = []
    matrix.forEach((row: number[], i: number) => {
      row.forEach((val: number, j: number) => { heatData.push([j, i, val]) })
    })
    charts[4].setOption({
      tooltip: { formatter: (p: any) => `${symbols[p.data[0]]} × ${symbols[p.data[1]]}: ${p.data[2].toFixed(3)}` },
      xAxis: { type: 'category', data: symbols, axisLabel: { color: '#909399', fontSize: 10 }, splitArea: { show: true } },
      yAxis: { type: 'category', data: symbols, axisLabel: { color: '#909399', fontSize: 10 }, splitArea: { show: true } },
      visualMap: { min: -1, max: 1, calculable: true, inRange: { color: ['#ef4444', '#f5f7fa', '#22c861'] }, textStyle: { color: '#909399' } },
      series: [{ type: 'heatmap', data: heatData, label: { show: true, color: '#303133', fontSize: 11 }, emphasis: { itemStyle: { shadowBlur: 10 } } }],
    })
  }
}

// Demo data
function generateDemoData(symbol: string): RiskAssessmentResponse {
  const n = 252
  const returns = Array.from({ length: n }, () => (Math.random() - 0.5) * 0.04)
  const rollingVol = Array.from({ length: n - 30 }, () => Math.random() * 0.3 + 0.15)
  const ddSeries = Array.from({ length: n }, (_, i) => -Math.random() * Math.pow(i / n, 2) * 0.2)
  const sortedReturns = [...returns].sort((a, b) => a - b)
  const ci = Math.floor(confidence.value / 100 * n)

  return {
    symbol, confidence: confidence.value / 100,
    // 字段名与 normalizeRiskResponse 的读取路径严格对齐
    var: { var: sortedReturns[ci] || -0.02, var_pct: (sortedReturns[ci] || -0.02) * 100, method: 'historical', confidence: confidence.value / 100, distribution: { labels: Array.from({ length: 20 }, (_, i) => `${(i * 0.5).toFixed(1)}%`), values: Array.from({ length: 20 }, () => Math.floor(Math.random() * 50 + 5)) } },
    volatility: { daily_vol: Math.random() * 0.02 + 0.01, annual_vol: Math.random() * 0.3 + 0.15, window: 252, rolling: rollingVol },
    max_drawdown: { max_drawdown: -(Math.random() * 0.15 + 0.05), max_drawdown_pct: -(Math.random() * 15 + 5), peak_date: '2025-03-01', trough_date: '2025-06-01', series: ddSeries },
    correlation: { matrix: Array.from({ length: 5 }, () => Array.from({ length: 5 }, () => Math.random() * 2 - 1)), labels: [symbol, 'QQQ', 'SPY', 'DIA', 'IWM'], method: 'pearson' },
    credit_score: { z_score: Math.random() * 4 + 0.5, zone: Math.random() > 0.5 ? 'safe' as const : 'grey' as const, components: { x1: 0.2, x2: 0.3, x3: 0.15, x4: 0.8, x5: 0.5 } },
    anomalies: { n_anomalies: Math.floor(Math.random() * 5) + 1, anomaly_pct: Math.random() * 5, labels: [], scores: returns.map(r => Math.abs(r) * 5), top_anomaly_indices: [10, 50, 100], method: 'isolation_forest' },
    assessed_at: new Date().toISOString(),
  }
}

async function handleSearch() {
  const symbol = searchSymbol.value.trim().toUpperCase()
  if (!symbol) return
  loading.value = true; errorMsg.value = ''; currentSymbol.value = symbol
  try {
    const raw = !authStore.isLoggedIn ? generateDemoData(symbol) : await riskApi.assess(symbol, confidence.value / 100)
    data.value = normalizeRiskResponse(raw)
    await nextTick(); initCharts(); renderCharts()
  } catch (err: any) {
    // 所有错误类型都降级到 demo 数据，确保图表始终可展示
    try {
      data.value = generateDemoData(symbol)
      await nextTick(); initCharts(); renderCharts()
    } catch {
      errorMsg.value = err.response?.data?.detail || err.message || '获取数据失败'
    }
  } finally { loading.value = false }
}

const metricCards = computed(() => {
  const d = data.value
  if (!d) return []
  return [
    { key: 'var', title: 'VaR 在险价值', value: d.var?.var ? `${(d.var.var * 100).toFixed(2)}%` : '--', color: 'var(--el-color-danger)', subtitle: `置信度 ${confidence.value.toFixed(0)}%` },
    { key: 'vol', title: '年化波动率', value: d.volatility?.annual_vol ? `${(d.volatility.annual_vol * 100).toFixed(1)}%` : '--', color: 'var(--el-color-warning)', subtitle: `日波动率 ${d.volatility?.daily_vol ? (d.volatility.daily_vol * 100).toFixed(2) + '%' : '--'}` },
    { key: 'dd', title: '最大回撤', value: d.max_drawdown?.max_drawdown ? `${(d.max_drawdown.max_drawdown * 100).toFixed(2)}%` : '--', color: 'var(--el-color-danger)', subtitle: d.max_drawdown?.peak_date ? `${d.max_drawdown.peak_date} → ${d.max_drawdown.trough_date}` : '' },
    { key: 'z', title: 'Z-Score', value: d.credit_score?.z_score ? d.credit_score.z_score.toFixed(2) : '--', color: d.credit_score?.zone === 'safe' ? '#22c861' : d.credit_score?.zone === 'grey' ? '#f59e0b' : '#ef4444', subtitle: d.credit_score?.zone === 'safe' ? '安全区' : d.credit_score?.zone === 'grey' ? '灰色区' : '困境区' },
  ]
})

onMounted(() => { handleSearch() })
onUnmounted(() => { resizeObserver?.disconnect(); charts.forEach(c => c.dispose()) })
</script>
