<template>
  <el-card shadow="never">
    <template #header>
      <div style="display: flex; align-items: center; gap: 8px;">
        <span style="font-weight: 600;">清洗前后数据对比</span>
        <div style="margin-left: auto; display: flex; gap: 8px;">
          <el-radio-group v-model="activeTab" size="small">
            <el-radio-button value="original">原始数据</el-radio-button>
            <el-radio-button value="cleaned">清洗后数据</el-radio-button>
          </el-radio-group>
        </div>
      </div>
    </template>

    <el-table :data="activeData" size="small" stripe max-height="420" style="width: 100%;">
      <el-table-column
        v-for="col in activeColumns"
        :key="col"
        :prop="col"
        :label="col"
        min-width="120"
      >
        <template #header>
          <span>{{ col }}</span>
          <el-tag
            v-if="activeTab === 'cleaned' && getColumnBadge(col)"
            :type="getColumnBadge(col) === 'converted' ? 'success' : 'warning'"
            size="small"
            style="margin-left: 4px;"
          >{{ getColumnBadge(col) }}</el-tag>
        </template>
        <template #default="{ row }">
          <span>{{ fmt(row[col]) }}</span>
        </template>
      </el-table-column>
    </el-table>
    <div style="text-align: right; margin-top: 8px; font-size: 11px; color: var(--el-text-color-placeholder);">
      显示前 {{ activeData.length }} 行
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import type { CleaningReport } from '@/types/cleaning'

const props = defineProps<{ report: CleaningReport | null }>()
const activeTab = ref<'original' | 'cleaned'>('original')

const previewOriginal = computed(() => props.report?.preview_original ?? [])
const previewCleaned = computed(() => props.report?.preview_cleaned ?? [])
const activeData = computed(() => activeTab.value === 'original' ? previewOriginal.value : previewCleaned.value)
const activeColumns = computed(() => activeData.value.length > 0 ? Object.keys(activeData.value[0]) : [])

const columnChanges = computed(() => {
  const m: Record<string, string> = {}
  if (!props.report) return m
  const conv = props.report.type_conversions ?? {}
  const renames = props.report.column_renames ?? {}
  for (const [col, info] of Object.entries(conv)) {
    const displayCol = (renames as any)[col] ?? col
    if ((info as any).converted_to && !(info as any).converted_to.includes('object (text')) m[displayCol] = 'converted'
  }
  for (const [col] of Object.entries(props.report.outliers ?? {})) {
    if ((props.report.outliers?.[col] as any)?.n_outliers > 0) m[col] = 'cleaned'
  }
  return m
})

function getColumnBadge(col: string) {
  const c = columnChanges.value[col]
  if (c === 'converted') return 'converted'
  if (c === 'cleaned') return 'cleaned'
  return null
}

function fmt(v: any) {
  if (v === null || v === undefined) return '-'
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  return String(v)
}
</script>
