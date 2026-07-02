<template>
  <div style="max-width: 800px; margin: 0 auto;">
    <!-- 上传区域 -->
    <el-card v-if="!taskId || taskStatus === 'failed'" shadow="never">
      <template #header>
        <div style="display: flex; align-items: center; gap: 8px;">
          <el-icon><Upload /></el-icon>
          <span style="font-size: 14px; font-weight: 600;">上传数据文件</span>
        </div>
      </template>

      <el-upload
        ref="uploadRef"
        drag
        accept=".csv,.xlsx,.xls"
        :auto-upload="false"
        :show-file-list="false"
        :on-change="handleFileChange"
        style="width: 100%;"
      >
        <el-icon class="el-icon--upload" :size="48">
          <UploadFilled />
        </el-icon>
        <div style="font-size: 14px; color: var(--el-text-color-regular);">
          <span>拖拽 CSV / Excel 文件到此处，或<em style="color: var(--el-color-primary); font-style: normal;"> 点击选择</em></span>
        </div>
        <template #tip>
          <div style="font-size: 12px; color: var(--el-text-color-placeholder);">支持 .csv .xlsx .xls，最大 500MB</div>
        </template>
      </el-upload>

      <!-- 配置选项 -->
      <div style="margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--el-border-color);">
        <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 12px;">
          <el-icon :size="14" style="color: var(--el-text-color-secondary);"><Setting /></el-icon>
          <span style="font-size: 12px; color: var(--el-text-color-secondary);">清洗配置</span>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px;">
          <div>
            <label style="font-size: 11px; color: var(--el-text-color-placeholder); display: block; margin-bottom: 4px;">异常值处理</label>
            <el-select v-model="config.outlier_method" style="width: 100%;">
              <el-option label="截断 (Cap)" value="cap" />
              <el-option label="移除 (Remove)" value="remove" />
              <el-option label="仅检测" value="none" />
            </el-select>
          </div>
          <div>
            <label style="font-size: 11px; color: var(--el-text-color-placeholder); display: block; margin-bottom: 4px;">缺失值策略</label>
            <el-select v-model="config.numeric_strategy" style="width: 100%;">
              <el-option label="中位数" value="median" />
              <el-option label="均值" value="mean" />
              <el-option label="填零" value="zero" />
            </el-select>
          </div>
          <div>
            <label style="font-size: 11px; color: var(--el-text-color-placeholder); display: block; margin-bottom: 4px;">数据脱敏</label>
            <div style="display: flex; align-items: center; gap: 8px; padding-top: 4px;">
              <el-switch v-model="config.enable_masking" />
              <span style="font-size: 12px; color: var(--el-text-color-secondary);">{{ config.enable_masking ? '开启' : '关闭' }}</span>
            </div>
          </div>
        </div>
      </div>
    </el-card>

    <!-- 上传中 -->
    <el-card v-if="uploading" shadow="never" style="text-align: center;">
      <el-progress :percentage="50" :stroke-width="6" indeterminate />
      <p style="margin-top: 12px; font-size: 13px; color: var(--el-text-color-secondary);">正在上传...</p>
    </el-card>

    <!-- 进度 -->
    <el-card v-if="taskId && (taskStatus === 'running' || taskStatus === 'pending')" shadow="never">
      <div style="margin-bottom: 16px;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
          <span style="font-size: 13px; color: var(--el-text-color-primary); font-weight: 500;">清洗进度</span>
          <span style="font-size: 12px; color: var(--el-text-color-secondary);">已耗时 {{ elapsedSeconds }}s</span>
        </div>
        <el-progress :percentage="percent" :stroke-width="8" :status="taskStatus === 'failed' ? 'exception' : undefined" />
      </div>
      <div style="display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--el-text-color-secondary);">
        <span v-if="currentStepName">当前: {{ currentStepName }}</span>
      </div>
    </el-card>

    <!-- 失败 -->
    <el-card v-if="taskStatus === 'failed'" shadow="never" style="text-align: center;">
      <el-icon :size="40" color="var(--el-color-danger)"><CircleCloseFilled /></el-icon>
      <p style="margin: 12px 0 4px; font-size: 14px; color: var(--el-text-color-primary);">清洗失败</p>
      <p style="font-size: 12px; color: var(--el-text-color-secondary); margin-bottom: 16px;">{{ errorMessage || '未知错误' }}</p>
      <el-button type="primary" size="small" @click="resetTask">重新上传</el-button>
    </el-card>

    <!-- 完成 -->
    <template v-if="taskStatus === 'completed' && report">
      <CleaningReport :report="report" />
      <div style="display: flex; justify-content: flex-end; margin-top: 16px;">
        <el-button @click="$router.push({ path: '/copilot', query: { cleaning_task_id: taskId } })">
          <el-icon><ChatDotSquare /></el-icon>
          问问 Copilot
        </el-button>
      </div>
    </template>

    <!-- 空状态 -->
    <div v-if="!taskId && !uploading" style="text-align: center; padding: 80px 0;">
      <el-icon :size="48" color="var(--el-border-color)"><Document /></el-icon>
      <p style="font-size: 13px; color: var(--el-text-color-secondary); margin-top: 12px;">上传 CSV / Excel 文件开始数据清洗</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { Upload, UploadFilled, Setting, CircleCloseFilled, ChatDotSquare, Document } from '@element-plus/icons-vue'
import { ElMessage, ElUpload } from 'element-plus'
import { cleaningApi } from '@/api/cleaning'

import CleaningReport from '@/components/CleaningReport.vue'
import type { CleaningProgress as ProgressType, CleaningReport as ReportType, CleaningConfig } from '@/types/cleaning'

const router = useRouter()
const uploadRef = ref<InstanceType<typeof ElUpload>>()

// ── State
const uploading = ref(false)
const taskId = ref<string | null>(null)
const taskStatus = ref<'pending' | 'running' | 'completed' | 'failed'>('pending')
const percent = ref(0)
const currentStep = ref(0)
const currentStepName = ref('')
const errorMessage = ref<string | null>(null)
const report = ref<ReportType | null>(null)

const config = reactive<CleaningConfig>({
  numeric_strategy: 'median', categorical_strategy: 'mode',
  outlier_method: 'cap', iqr_multiplier: 1.5,
  enable_masking: false, chunk_size: 100000,
})

// ── Timer
const elapsedSeconds = ref(0)
let elapsedTimer: ReturnType<typeof setInterval> | null = null

function startTimer() {
  elapsedSeconds.value = 0
  elapsedTimer = setInterval(() => { if (taskStatus.value === 'running') elapsedSeconds.value++ }, 1000)
}
function stopTimer() { if (elapsedTimer) { clearInterval(elapsedTimer); elapsedTimer = null } }

// ── WebSocket
let ws: WebSocket | null = null
let pollTimer: ReturnType<typeof setInterval> | null = null
let reconnectAttempts = 0

function connectWebSocket(tid: string) {
  ws = new WebSocket(cleaningApi.buildWsUrl(tid))
  ws.onopen = () => { reconnectAttempts = 0 }
  ws.onmessage = (event) => {
    try {
      const data: ProgressType = JSON.parse(event.data)
      currentStep.value = data.step
      currentStepName.value = data.step_name
      percent.value = data.percent
      if (data.status === 'completed') {
        taskStatus.value = 'completed'; stopTimer(); closeWebSocket(); fetchResult(tid)
      } else if (data.status === 'failed') {
        taskStatus.value = 'failed'; errorMessage.value = data.error || '清洗失败'; stopTimer(); closeWebSocket(); stopPolling()
      }
    } catch {}
  }
  ws.onclose = () => {
    ws = null
    if (taskStatus.value === 'running' && reconnectAttempts < 1) {
      reconnectAttempts++; setTimeout(() => connectWebSocket(tid), 1500)
    } else if (taskStatus.value === 'running') {
      startPolling(tid)
    }
  }
}

function closeWebSocket() { if (ws) { ws.close(); ws = null } }

function startPolling(tid: string) {
  stopPolling()
  pollTimer = setInterval(async () => {
    try {
      const resp = await cleaningApi.getStatus(tid)
      percent.value = resp.progress
      if (resp.status === 'completed') { taskStatus.value = 'completed'; stopTimer(); stopPolling(); fetchResult(tid) }
      else if (resp.status === 'failed') { taskStatus.value = 'failed'; errorMessage.value = resp.error || '清洗失败'; stopTimer(); stopPolling() }
    } catch {}
  }, 2000)
}
function stopPolling() { if (pollTimer) { clearInterval(pollTimer); pollTimer = null } }

async function fetchResult(tid: string) {
  try { report.value = await cleaningApi.getResult(tid) } catch {}
}

// ── Handle file selection from ElUpload
function handleFileChange(uploadFile: any) {
  const file = uploadFile.raw as File
  if (!file) return
  const ext = '.' + file.name.split('.').pop()?.toLowerCase()
  if (!['.csv', '.xlsx', '.xls'].includes(ext)) { ElMessage.error(`不支持的文件格式 "${ext}"`); return }
  if (file.size > 500 * 1024 * 1024) { ElMessage.error('文件超过 500MB'); return }
  doUpload(file)
}

async function doUpload(file: File) {
  uploading.value = true; resetState()
  try {
    const resp = await cleaningApi.upload(file, config)
    taskId.value = resp.task_id; taskStatus.value = resp.status as any; percent.value = resp.progress
    ElMessage.success('清洗任务已启动')
    startTimer(); connectWebSocket(resp.task_id)
  } catch (err: any) {
    ElMessage.error('上传失败: ' + (err.response?.data?.detail || err.message))
  } finally { uploading.value = false }
}

function resetState() {
  closeWebSocket(); stopPolling(); stopTimer(); reconnectAttempts = 0
  currentStep.value = 0; currentStepName.value = ''; percent.value = 0
  errorMessage.value = null; report.value = null
}
function resetTask() { taskId.value = null; taskStatus.value = 'pending'; resetState() }

onUnmounted(() => { closeWebSocket(); stopPolling(); stopTimer() })
</script>
