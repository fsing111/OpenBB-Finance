/**
 * ECharts 亮色主题 — OpenBB 金融终端风格
 *
 * 全局图表配色方案，用于所有 ECharts 实例。
 */

import type { EChartsOption } from 'echarts'

export const theme: any = {
  color: [
    '#3385ff', // accent
    '#2dd4bf', // teal
    '#22c861', // success
    '#f59e0b', // warning
    '#ef4444', // danger
    '#a78bfa', // purple
    '#f472b6', // pink
  ],
  backgroundColor: 'transparent',
  textStyle: {
    color: '#606266',
    fontSize: 11,
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
  },
  title: {
    textStyle: {
      color: '#303133',
      fontSize: 13,
      fontWeight: 600,
    },
    subtextStyle: {
      color: '#909399',
      fontSize: 11,
    },
  },
  legend: {
    textStyle: {
      color: '#606266',
      fontSize: 11,
    },
    inactiveColor: '#c0c4cc',
  },
  tooltip: {
    backgroundColor: '#ffffff',
    borderColor: '#e4e7ed',
    borderWidth: 1,
    textStyle: {
      color: '#303133',
      fontSize: 12,
    },
    axisPointer: {
      lineStyle: {
        color: '#dcdfe6',
      },
      crossStyle: {
        color: '#dcdfe6',
      },
    },
  },
  grid: {
    borderColor: '#ebeef5',
  },
  xAxis: {
    axisLine: {
      lineStyle: { color: '#dcdfe6' },
    },
    axisTick: {
      lineStyle: { color: '#dcdfe6' },
    },
    axisLabel: {
      color: '#909399',
      fontSize: 10,
    },
    splitLine: {
      lineStyle: { color: '#ebeef5', type: 'dashed' as const },
    },
  },
  yAxis: {
    axisLine: {
      lineStyle: { color: '#dcdfe6' },
    },
    axisTick: {
      lineStyle: { color: '#dcdfe6' },
    },
    axisLabel: {
      color: '#909399',
      fontSize: 10,
    },
    splitLine: {
      lineStyle: { color: '#ebeef5', type: 'dashed' as const },
    },
    nameTextStyle: {
      color: '#909399',
      fontSize: 10,
    },
  },
  dataZoom: {
    backgroundColor: 'rgba(255, 255, 255, 0.85)',
    dataBackground: {
      lineStyle: { color: '#3385ff', opacity: 0.3 },
      areaStyle: { color: '#3385ff', opacity: 0.05 },
    },
    selectedDataBackground: {
      lineStyle: { color: '#3385ff', opacity: 0.5 },
      areaStyle: { color: '#3385ff', opacity: 0.1 },
    },
    borderColor: '#e4e7ed',
    handleStyle: { color: '#c0c4cc' },
    textStyle: { color: '#909399' },
  },
  visualMap: {
    textStyle: { color: '#909399', fontSize: 10 },
  },
  markLine: {
    lineStyle: { type: 'dashed' as const },
    label: { color: '#606266', fontSize: 10 },
  },
}
