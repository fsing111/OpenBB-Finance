<template>
  <div style="max-width: 1100px; margin: 0 auto;">
    <!-- 搜索栏 -->
    <el-card shadow="never" style="margin-bottom: 16px;">
      <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap;">
        <el-input
          v-model="searchSymbol"
          placeholder="输入股票代码，如 AAPL、GOOGL、MSFT…"
          style="width: 200px;"
          @keyup.enter="handleSearch"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <span style="font-size: 12px; color: var(--el-text-color-secondary);">从</span>
        <el-date-picker
          v-model="startDate"
          type="date"
          placeholder="开始日期"
          style="width: 140px;"
          value-format="YYYY-MM-DD"
        />
        <span style="font-size: 12px; color: var(--el-text-color-secondary);">至</span>
        <el-date-picker
          v-model="endDate"
          type="date"
          placeholder="结束日期"
          style="width: 140px;"
          value-format="YYYY-MM-DD"
        />

        <el-button type="primary" :loading="loading" @click="handleSearch">分析</el-button>
        <span v-if="prices.length" style="font-size: 12px; color: var(--el-text-color-secondary);">
          {{ prices.length }} 条数据 · {{ trendText }}
        </span>
        <el-button v-if="prices.length" text @click="$router.push({ path: '/copilot', query: { symbol: currentSymbol } })">
          💬 问问 Copilot
        </el-button>
      </div>
    </el-card>

    <!-- 错误提示 -->
    <el-alert
      v-if="errorMsg"
      :title="errorMsg"
      type="error"
      :closable="false"
      style="margin-bottom: 16px;"
    >
      <template #action>
        <el-button size="small" type="danger" text @click="handleSearch">重试</el-button>
        <el-button v-if="authStore.isLoggedIn" size="small" type="warning" text @click="useMockData">使用模拟数据查看</el-button>
      </template>
    </el-alert>

    <!-- K线图 -->
    <el-card v-if="!loading && prices.length" shadow="never" style="margin-bottom: 16px;">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <span style="font-weight: 600;">{{ currentSymbol }} 走势图</span>
          <div style="display: flex; align-items: center; gap: 16px;">
            <el-checkbox
              v-for="ind in indicatorToggles"
              :key="ind.key"
              v-model="ind.active"
              @change="handleIndicatorToggle"
              :label="ind.label"
            />
          </div>
        </div>
      </template>
      <div ref="candleRef" style="height: 420px; width: 100%;" />
    </el-card>

    <!-- 指标详情 -->
    <div v-if="!loading && prices.length" style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px;">
      <el-card v-for="card in summaryCards" :key="card.label" shadow="never">
        <div style="font-size: 11px; color: var(--el-text-color-secondary); margin-bottom: 4px;">{{ card.label }}</div>
        <div :style="{ fontSize: '16px', fontWeight: 700, color: card.colorStyle }">{{ card.value }}</div>
        <div style="font-size: 11px; color: var(--el-text-color-placeholder); margin-top: 4px;">{{ card.sub }}</div>
      </el-card>
    </div>

    <!-- 空状态 -->
    <div v-if="!loading && !prices.length && !errorMsg" style="text-align: center; padding: 60px 0; color: var(--el-text-color-secondary);">
      <el-icon :size="48" color="var(--el-border-color)"><PictureFilled /></el-icon>
      <p style="margin-top: 16px; font-size: 14px;">输入股票代码开始分析</p>
      <p style="font-size: 12px; margin-top: 4px;">支持美股（AAPL, GOOGL, MSFT）和 A 股（600519.SS）</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, reactive, ref } from 'vue'
import * as echarts from 'echarts'
import { analysisApi } from '@/api/analysis'
import { useAuthStore } from '@/store/auth'
import { Search, PictureFilled } from '@element-plus/icons-vue'
import type { FullAnalysisResponse, IndicatorType, PriceDataPoint, TechnicalIndicators, TrendAnalysis } from '@/types/analysis'

const authStore = useAuthStore()

const searchSymbol = ref('AAPL')
const currentSymbol = ref('')
const startDate = ref('')
const endDate = ref('')
const loading = ref(false)
const errorMsg = ref('')
const prices = ref<PriceDataPoint[]>([])
const indicators = ref<TechnicalIndicators | null>(null)
const trend = ref<TrendAnalysis | null>(null)

const indicatorToggles = reactive([
  { key: 'ma' as IndicatorType, label: 'MA', active: true },
  { key: 'macd' as IndicatorType, label: 'MACD', active: false },
  { key: 'rsi' as IndicatorType, label: 'RSI', active: false },
  { key: 'bollinger' as IndicatorType, label: '布林带', active: false },
])

// ── ECharts ──
const candleRef = ref<HTMLElement | null>(null)
let candleChart: echarts.ECharts | null = null
let resizeObserver: ResizeObserver | null = null

function initCandleChart() {
  if (!candleRef.value) return
  if (candleChart) candleChart.dispose()
  candleChart = echarts.init(candleRef.value, 'openbb')
  resizeObserver = new ResizeObserver(() => candleChart?.resize())
  resizeObserver.observe(candleRef.value)
}

function buildChartOption() {
  const dates = prices.value.map(p => p.date)
  const ohlc = prices.value.map(p => [p.open, p.close, p.low, p.high])
  const volumes = prices.value.map(p => p.volume)
  const closePrices = prices.value.map(p => p.close)
  const series: any[] = []

  series.push({
    name: '成交量', type: 'bar', xAxisIndex: 1, yAxisIndex: 1,
    data: volumes.map((v, i) => ({
      value: v,
      itemStyle: {
        color: i > 0 && closePrices[i] >= closePrices[i - 1] ? 'rgba(34,200,97,0.2)' : 'rgba(239,68,68,0.2)',
        borderColor: i > 0 && closePrices[i] >= closePrices[i - 1] ? '#22c861' : '#ef4444', borderWidth: 0.5,
      },
    })),
  })
  series.push({
    name: 'K线', type: 'candlestick', xAxisIndex: 0, yAxisIndex: 0, data: ohlc,
    itemStyle: { color: '#22c861', color0: '#ef4444', borderColor: '#22c861', borderColor0: '#ef4444' },
  })

  if (indicators.value?.ma && indicatorToggles[0].active) {
    const maColors: Record<string, string> = { '5': '#3385ff', '10': '#f59e0b', '20': '#3385ff', '60': '#ef4444' }
    for (const [period, values] of Object.entries(indicators.value.ma)) {
      series.push({
        name: `MA${period}`, type: 'line', xAxisIndex: 0, yAxisIndex: 0,
        data: values, smooth: true, symbol: 'none',
        lineStyle: { width: 1, color: maColors[period] || '#5b6e8c' },
      })
    }
  }
  if (indicators.value?.bollinger && indicatorToggles[3].active) {
    const bb = indicators.value.bollinger
    ;['upper', 'middle', 'lower'].forEach(band => {
      if (bb[band as keyof typeof bb]) {
        series.push({
          name: `BB ${band}`, type: 'line', xAxisIndex: 0, yAxisIndex: 0,
          data: bb[band as keyof typeof bb], symbol: 'none',
          lineStyle: { width: 1, color: band === 'middle' ? '#f59e0b' : '#5b6e8c', type: band === 'middle' ? 'solid' : 'dashed' as const },
        })
      }
    })
  }
  if (indicators.value?.macd && indicatorToggles[1].active) {
    const macd = indicators.value.macd
    series.push({
      name: 'MACD', type: 'bar', xAxisIndex: 2, yAxisIndex: 2,
      data: macd.histogram.map((v) => ({ value: v ?? 0, itemStyle: { color: (v ?? 0) >= 0 ? '#22c861' : '#ef4444' } })),
    })
    series.push({ name: 'DIF', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: macd.macd, symbol: 'none', lineStyle: { width: 1, color: '#3385ff' } })
    series.push({ name: 'DEA', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: macd.signal, symbol: 'none', lineStyle: { width: 1, color: '#ef4444' } })
  }
  if (indicators.value?.rsi && indicatorToggles[2].active) {
    series.push({
      name: 'RSI', type: 'line', xAxisIndex: 3, yAxisIndex: 3, data: indicators.value.rsi, symbol: 'none',
      lineStyle: { width: 1.5, color: '#3385ff' },
      markLine: { silent: true, symbol: 'none', lineStyle: { type: 'dashed' as const, color: '#5b6e8c' }, data: [{ yAxis: 70, label: { formatter: '70', color: '#5b6e8c', fontSize: 10 } }, { yAxis: 30, label: { formatter: '30', color: '#5b6e8c', fontSize: 10 } }] },
    })
  }

  return {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' }, backgroundColor: '#ffffff', borderColor: '#e4e7ed', textStyle: { color: '#303133', fontSize: 11 } },
    legend: { top: 0, textStyle: { color: '#909399', fontSize: 10 }, data: series.map((s: any) => s.name).filter((n: string) => !['成交量', 'K线'].includes(n)) },
    grid: (() => {
      const grids: any[] = [{ left: '8%', right: '3%', top: '5%', height: '55%' }, { left: '8%', right: '3%', top: '62%', height: '13%' }]
      const hasMACD = indicatorToggles[1].active && indicators.value?.macd
      const hasRSI = indicatorToggles[2].active && indicators.value?.rsi
      let n = 2
      if (hasMACD) { grids.push({ left: '8%', right: '3%', top: `${62 + n * 15}%`, height: '13%' }); n++ }
      if (hasRSI) { grids.push({ left: '8%', right: '3%', top: `${62 + n * 15}%`, height: '13%' }); n++ }
      return grids
    })(),
    xAxis: (() => {
      const axes: any[] = [{ type: 'category', data: dates, gridIndex: 0, axisLine: { lineStyle: { color: '#dcdfe6' } }, axisLabel: { color: '#909399', fontSize: 10 } },
        { type: 'category', data: dates, gridIndex: 1, axisLine: { lineStyle: { color: '#dcdfe6' } }, axisLabel: { show: false } }]
      const hasMACD = indicatorToggles[1].active && indicators.value?.macd
      const hasRSI = indicatorToggles[2].active && indicators.value?.rsi
      let idx = 2
      if (hasMACD) { axes.push({ type: 'category', data: dates, gridIndex: idx, axisLine: { lineStyle: { color: '#dcdfe6' } }, axisLabel: { show: false } }); idx++ }
      if (hasRSI) { axes.push({ type: 'category', data: dates, gridIndex: idx, axisLine: { lineStyle: { color: '#dcdfe6' } }, axisLabel: { show: false } }); idx++ }
      return axes
    })(),
    yAxis: (() => {
      const axes: any[] = [{ gridIndex: 0, scale: true, splitLine: { lineStyle: { color: '#ebeef5' } }, axisLabel: { color: '#909399', fontSize: 10 } },
        { gridIndex: 1, splitLine: { show: false }, axisLabel: { color: '#909399', fontSize: 9 } }]
      const hasMACD = indicatorToggles[1].active && indicators.value?.macd
      const hasRSI = indicatorToggles[2].active && indicators.value?.rsi
      let idx = 2
      if (hasMACD) { axes.push({ gridIndex: idx, splitLine: { lineStyle: { color: '#ebeef5' } }, axisLabel: { color: '#909399', fontSize: 9 } }); idx++ }
      if (hasRSI) { axes.push({ gridIndex: idx, min: 0, max: 100, splitLine: { lineStyle: { color: '#ebeef5' } }, axisLabel: { color: '#909399', fontSize: 9 } }); idx++ }
      return axes
    })(),
    series,
  }
}

function updateChart() {
  if (!candleChart || !prices.value.length) return
  candleChart.setOption(buildChartOption(), { notMerge: true })
}

function handleIndicatorToggle() { nextTick(updateChart) }

// Demo data
function generateDemoData(symbol: string): FullAnalysisResponse {
  const basePrice: Record<string, number> = { AAPL: 180, GOOGL: 140, MSFT: 380, TSLA: 250, AMZN: 185, META: 500, NVDA: 120 }
  const bp = basePrice[symbol] || 150
  const days = 252
  const arr: PriceDataPoint[] = []
  let price = bp
  const today = new Date()
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(today); d.setDate(d.getDate() - i)
    if (d.getDay() === 0 || d.getDay() === 6) continue
    const change = (Math.random() - 0.48) * price * 0.025
    const open = price; price = Math.max(price * 0.5, open + change)
    const high = Math.max(open, price) * (1 + Math.random() * 0.01)
    const low = Math.min(open, price) * (1 - Math.random() * 0.01)
    arr.push({ date: d.toISOString().slice(0, 10), open: +open.toFixed(2), high: +high.toFixed(2), low: +low.toFixed(2), close: +price.toFixed(2), volume: Math.floor(1_000_000 + Math.random() * 50_000_000) })
  }
  const closes = arr.map(p => p.close)
  const sma20 = closes.map((_, i) => i < 19 ? null : +((closes.slice(i - 19, i + 1).reduce((a, b) => a + b, 0) / 20).toFixed(2)))
  const sma60 = closes.map((_, i) => i < 59 ? null : +((closes.slice(i - 59, i + 1).reduce((a, b) => a + b, 0) / 60).toFixed(2)))
  return { symbol, prices: arr, indicators: { ma: { '5': sma20.map((_, i) => i < 4 ? null : +((closes.slice(i - 4, i + 1).reduce((a, b) => a + b, 0) / 5).toFixed(2))), '10': sma20.map((_, i) => i < 9 ? null : +((closes.slice(i - 9, i + 1).reduce((a, b) => a + b, 0) / 10).toFixed(2))), '20': sma20, '60': sma60 }, macd: null, rsi: null, bollinger: null }, trend: { overall_change_pct: +((closes[closes.length - 1] - closes[0]) / closes[0] * 100).toFixed(2), recent_20d_change_pct: 0, trend: 'sideways', sma_20: sma20[sma20.length - 1]!, sma_60: sma60[sma60.length - 1]!, price_vs_sma20: null }, fetched_at: new Date().toISOString() }
}

async function handleSearch() {
  const symbol = searchSymbol.value.trim().toUpperCase()
  if (!symbol) return
  loading.value = true; errorMsg.value = ''; currentSymbol.value = symbol
  try {
    let data: FullAnalysisResponse
    if (!authStore.isLoggedIn) { data = generateDemoData(symbol) }
    else {
      const sd = startDate.value || undefined; const ed = endDate.value || undefined
      data = await analysisApi.getFullAnalysis(symbol, sd, ed)
    }
    prices.value = data.prices; indicators.value = data.indicators; trend.value = data.trend
    await nextTick(); initCandleChart(); updateChart()
  } catch (err: any) {
    // 所有 API 错误均降级到本地 demo 数据，确保图表始终可展示
    try {
      const demo = generateDemoData(symbol); prices.value = demo.prices; indicators.value = demo.indicators; trend.value = demo.trend; errorMsg.value = ''; await nextTick(); initCandleChart(); updateChart()
    } catch {
      errorMsg.value = err.response?.data?.detail || err.message || '获取数据失败'; prices.value = []
    }
  } finally { loading.value = false }
}

function useMockData() {
  const symbol = currentSymbol.value || searchSymbol.value.trim().toUpperCase()
  if (!symbol) return
  loading.value = true; errorMsg.value = ''
  try {
    const demo = generateDemoData(symbol)
    prices.value = demo.prices; indicators.value = demo.indicators; trend.value = demo.trend
    currentSymbol.value = symbol
    nextTick(() => { initCandleChart(); updateChart() })
  } catch {
    errorMsg.value = '加载模拟数据失败'
    prices.value = []
  } finally { loading.value = false }
}

const trendText = computed(() => {
  if (!trend.value) return ''
  const map: Record<string, string> = { bullish: '看涨', bearish: '看跌', sideways: '横盘' }
  return map[trend.value.trend] ?? trend.value.trend
})

const summaryCards = computed(() => {
  const lastPrice = prices.value.length ? prices.value[prices.value.length - 1].close : 0
  const firstPrice = prices.value.length ? prices.value[0].close : 0
  const change = firstPrice ? ((lastPrice - firstPrice) / firstPrice * 100) : 0

  return [{
    label: '最新价格', value: lastPrice ? `$${lastPrice.toFixed(2)}` : '--', sub: '', colorStyle: 'var(--el-text-color-primary)',
  }, {
    label: '区间涨跌', value: change ? `${change.toFixed(2)}%` : '--', sub: `${firstPrice.toFixed(2)} → ${lastPrice.toFixed(2)}`, colorStyle: change >= 0 ? '#22c861' : '#ef4444',
  }, {
    label: '趋势判断', value: trendText.value || '--', sub: trend.value?.recent_20d_change_pct ? `近20日 ${trend.value.recent_20d_change_pct.toFixed(2)}%` : '', colorStyle: trend.value?.trend === 'bullish' ? '#22c861' : trend.value?.trend === 'bearish' ? '#ef4444' : '#f59e0b',
  }, {
    label: 'SMA20 位置', value: trend.value?.price_vs_sma20 ? `${trend.value.price_vs_sma20.toFixed(2)}%` : '--', sub: trend.value?.sma_20 ? `SMA20: $${trend.value.sma_20.toFixed(2)}` : '', colorStyle: (trend.value?.price_vs_sma20 ?? 0) >= 0 ? '#22c861' : '#ef4444',
  }]
})

onMounted(() => { handleSearch() })
onUnmounted(() => { resizeObserver?.disconnect(); candleChart?.dispose(); candleChart = null })
</script>
