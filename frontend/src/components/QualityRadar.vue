<template>
  <el-card shadow="never" style="margin-bottom: 16px;">
    <template #header>
      <div style="display: flex; justify-content: space-between; align-items: center;">
        <span style="font-weight: 600;">数据质量评分</span>
        <span :style="{ fontSize: '16px', fontWeight: 700, color: scoreColor }">{{ overallScore }} 分</span>
      </div>
    </template>
    <div ref="chartRef" style="height: 320px; width: 100%;" />
  </el-card>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import type { QualityScore } from '@/types/cleaning'

const props = defineProps<{ qualityScore: QualityScore | null }>()

const chartRef = ref<HTMLDivElement | null>(null)
let chartInstance: echarts.ECharts | null = null
let resizeObserver: ResizeObserver | null = null

const overallScore = computed(() => props.qualityScore?.overall ?? 0)

const scoreColor = computed(() => {
  const s = overallScore.value
  if (s >= 90) return '#22c861'
  if (s >= 70) return '#f59e0b'
  return '#ef4444'
})

const indicators = [
  { name: '完整性', max: 100 },
  { name: '唯一性', max: 100 },
  { name: '类型一致性', max: 100 },
  { name: '金融有效性', max: 100 },
  { name: '合规性', max: 100 },
]

function getOption(): echarts.EChartsOption {
  const score = props.qualityScore
  return {
    radar: {
      indicator: indicators,
      center: ['50%', '50%'],
      radius: '60%',
      axisName: { color: '#606266', fontSize: 12, fontWeight: 500 },
      splitArea: { areaStyle: { color: ['rgba(51,133,255,0.04)', 'rgba(51,133,255,0.08)'] } },
      splitLine: { lineStyle: { color: '#ebeef5' } },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: score ? [score.completeness, score.uniqueness, score.type_consistency, score.financial_validity, score.compliance] : [0, 0, 0, 0, 0],
        name: '质量评分',
        areaStyle: { color: 'rgba(59,130,246,0.15)' },
        lineStyle: { color: '#3385ff', width: 2 },
        itemStyle: { color: '#3385ff' },
      }],
      symbol: 'circle',
      symbolSize: 5,
    }],
    graphic: [{
      type: 'text', left: 'center', top: '38%',
      style: { text: `${overallScore.value}`, fontSize: 32, fontWeight: 'bold', fill: '#303133', textAlign: 'center' },
    }, {
      type: 'text', left: 'center', top: '50%',
      style: { text: '综合评分', fontSize: 12, fill: '#909399', textAlign: 'center' },
    }],
  }
}

function initChart() {
  if (!chartRef.value) return
  chartInstance = echarts.init(chartRef.value, 'openbb')
  chartInstance.setOption(getOption())
  resizeObserver = new ResizeObserver(() => chartInstance?.resize())
  resizeObserver.observe(chartRef.value)
}

watch(() => props.qualityScore, () => chartInstance?.setOption(getOption()), { deep: true })
onMounted(initChart)
onUnmounted(() => { resizeObserver?.disconnect(); chartInstance?.dispose() })
</script>
