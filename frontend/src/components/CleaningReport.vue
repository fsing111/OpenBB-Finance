<template>
  <div>
    <!-- 摘要 -->
    <el-card shadow="never" style="margin-bottom: 16px;">
      <template #header><span style="font-weight: 600;">清洗报告</span></template>

      <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px;">
        <div style="background: var(--el-fill-color); border-radius: 4px; padding: 12px; text-align: center;">
          <div style="font-size: 20px; font-weight: 700; color: var(--el-text-color-primary);">{{ report?.original_shape?.[0] ?? '-' }}</div>
          <div style="font-size: 10px; color: var(--el-text-color-secondary);">原始行数</div>
        </div>
        <div style="background: var(--el-fill-color); border-radius: 4px; padding: 12px; text-align: center;">
          <div style="font-size: 20px; font-weight: 700; color: var(--el-text-color-primary);">{{ report?.final_shape?.[0] ?? '-' }}</div>
          <div style="font-size: 10px; color: var(--el-text-color-secondary);">清洗后行数</div>
        </div>
        <div style="background: var(--el-fill-color); border-radius: 4px; padding: 12px; text-align: center;">
          <div style="font-size: 20px; font-weight: 700; color: var(--el-text-color-primary);">{{ report?.duration_seconds?.toFixed(1) ?? '-' }}s</div>
          <div style="font-size: 10px; color: var(--el-text-color-secondary);">耗时</div>
        </div>
      </div>

      <div style="display: flex; gap: 8px; flex-wrap: wrap;">
        <el-tag size="small" type="warning">移除 {{ report?.duplicates_removed ?? 0 }} 重复行</el-tag>
        <el-tag size="small" type="success">{{ typeChangeCount }} 列类型转换</el-tag>
        <el-tag v-if="report?.masking?.total_masked" size="small" type="primary">{{ report.masking.total_masked }} 列已脱敏</el-tag>
      </div>
    </el-card>

    <!-- 质量评分 -->
    <QualityRadar :qualityScore="report?.quality_score ?? null" />

    <!-- 详情面板 -->
    <el-card v-if="hasDetailData" shadow="never" style="margin-bottom: 16px;">
      <el-collapse v-model="activePanels">
        <el-collapse-item v-for="section in sections" :key="section.key" :name="section.key" v-show="section.hasData">
          <template #title>
            <span style="font-size: 13px;">{{ section.title }} ({{ section.count }})</span>
          </template>
          <el-table :data="section.rows" size="small" stripe style="width: 100%;">
            <el-table-column v-for="h in section.headers" :key="h" :prop="h" :label="h" min-width="120" />
          </el-table>
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <!-- 数据对比 -->
    <DataComparison :report="report" />

    <!-- 下载 -->
    <div style="text-align: center; margin-top: 16px;">
      <el-button type="primary" @click="downloadCsv">
        <el-icon><Download /></el-icon>
        下载清洗后数据 (CSV)
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { Download } from '@element-plus/icons-vue'
import QualityRadar from './QualityRadar.vue'
import DataComparison from './DataComparison.vue'
import { cleaningApi } from '@/api/cleaning'
import type { CleaningReport } from '@/types/cleaning'
import type { MaskedColumn } from '@/types/cleaning'

const props = defineProps<{ report: CleaningReport | null }>()
const activePanels = ref<string[]>([])

const typeChangeCount = computed(() => {
  if (!props.report?.type_conversions) return 0
  return Object.values(props.report.type_conversions).filter((v: any) => v.converted_to && !v.converted_to.includes('object (text')).length
})

const hasDetailData = computed(() => {
  return sections.value.some(s => s.hasData)
})

const sections = computed(() => {
  const r = props.report
  if (!r) return []

  const renames = Object.entries(r.column_renames ?? {}).filter(([o, n]) => o !== n)
  const convEntries = Object.entries(r.type_conversions ?? {})
  const missingEntries = Object.entries(r.missing_values ?? {})

  return [
    {
      key: 'renames',
      title: '列名变更',
      hasData: renames.length > 0,
      count: renames.length,
      headers: ['原始列名', '新列名'],
      rows: renames.map(([o, n]) => ({ '原始列名': o, '新列名': n as string })),
    },
    {
      key: 'conversions',
      title: '类型转换',
      hasData: convEntries.length > 0,
      count: typeChangeCount.value,
      headers: ['列名', '原始类型', '转换后', '备注'],
      rows: convEntries.map(([col, info]: [string, any]) => ({ '列名': col, '原始类型': info.original ?? '-', '转换后': info.converted_to ?? '-', '备注': info.note ?? '' })),
    },
    {
      key: 'missing',
      title: '缺失值处理',
      hasData: missingEntries.length > 0,
      count: missingEntries.length,
      headers: ['列名', '缺失比例', '处理方式'],
      rows: missingEntries.map(([col, info]: [string, any]) => ({ '列名': col, '缺失比例': info.missing_pct != null ? `${info.missing_pct}%` : '-', '处理方式': info.action ?? '-' })),
    },
    {
      key: 'outliers',
      title: '异常值处理',
      hasData: Object.keys(r.outliers ?? {}).length > 0,
      count: Object.values(r.outliers ?? {}).reduce((s: number, v: any) => s + (v.n_outliers ?? 0), 0),
      headers: ['列名', '异常数量', '正常范围', '处理方式'],
      rows: Object.entries(r.outliers ?? {}).map(([col, info]: [string, any]) => ({ '列名': col, '异常数量': info.n_outliers ?? 0, '正常范围': info.bounds ? `[${info.bounds[0]}, ${info.bounds[1]}]` : '-', '处理方式': info.action ?? '-' })),
    },
    {
      key: 'masking',
      title: '数据脱敏',
      hasData: (r.masking?.total_masked ?? 0) > 0,
      count: r.masking?.total_masked ?? 0,
      headers: ['列名', '敏感类型', '脱敏方法'],
      rows: (r.masking?.masked_columns ?? []).map((mc: MaskedColumn) => ({ '列名': mc.column, '敏感类型': mc.category, '脱敏方法': mc.method })),
    },
  ]
})

function downloadCsv() {
  if (!props.report?.task_id) return
  window.open(cleaningApi.getDownloadUrl(props.report.task_id), '_blank')
}
</script>
