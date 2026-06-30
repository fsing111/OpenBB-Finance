<template>
  <div class="cleaning-page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>📤 上传数据文件</span>
        </div>
      </template>

      <el-upload
        class="upload-area"
        drag
        :action="uploadUrl"
        :headers="uploadHeaders"
        :on-success="onUploadSuccess"
        :on-error="onUploadError"
        accept=".csv,.xlsx,.xls"
        :limit="1"
      >
        <el-icon class="upload-icon"><UploadFilled /></el-icon>
        <div class="upload-text">将 CSV 或 Excel 文件拖到此处，或点击上传</div>
        <template #tip>
          <div class="upload-tip">支持 .csv / .xlsx / .xls 格式，最大 500MB</div>
        </template>
      </el-upload>
    </el-card>

    <!-- 清洗进度 -->
    <el-card v-if="taskId" class="progress-card">
      <template #header>
        <span>🔄 清洗进度</span>
      </template>
      <el-progress :percentage="progress" :status="progressStatus" />
      <p class="progress-text">{{ statusText }}</p>
    </el-card>

    <!-- 清洗报告（TODO: 第2周完善） -->
    <el-card v-if="report" class="report-card">
      <template #header>
        <span>📋 清洗报告</span>
      </template>
      <el-descriptions :column="3" border>
        <el-descriptions-item label="原始行数">{{ report.original_rows }}</el-descriptions-item>
        <el-descriptions-item label="清洗后行数">{{ report.cleaned_rows }}</el-descriptions-item>
        <el-descriptions-item label="移除重复">{{ report.duplicates_removed }}</el-descriptions-item>
        <el-descriptions-item label="质量评分">
          <el-tag :type="scoreType">{{ report.quality_score }} 分</el-tag>
        </el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-empty v-if="!taskId" description="上传文件开始数据清洗" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'

const taskId = ref<string | null>(null)
const progress = ref(0)
const progressStatus = ref<'success' | 'exception' | 'warning' | ''>('')
const statusText = ref('')
const report = ref<any>(null)

const uploadUrl = 'http://localhost:8000/api/v1/cleaning/upload'
const uploadHeaders = computed(() => ({
  Authorization: `Bearer ${localStorage.getItem('access_token') || ''}`,
}))

const scoreType = computed(() => {
  if (!report.value) return 'info'
  const score = report.value.quality_score
  if (score >= 90) return 'success'
  if (score >= 70) return 'warning'
  return 'danger'
})

function onUploadSuccess(response: any) {
  if (response.task_id) {
    taskId.value = response.task_id
    statusText.value = '任务已入队，等待处理...'
    ElMessage.success('文件上传成功，清洗任务已启动')
  }
}

function onUploadError(_error: any) {
  ElMessage.error('文件上传失败')
}
</script>

<style scoped>
.cleaning-page {
  max-width: 900px;
  margin: 0 auto;
}

.card-header {
  font-weight: 600;
}

.upload-area {
  width: 100%;
}

.upload-icon {
  font-size: 48px;
  color: #409eff;
}

.upload-text {
  font-size: 16px;
  color: #606266;
  margin-top: 8px;
}

.upload-tip {
  font-size: 12px;
  color: #999;
  margin-top: 8px;
}

.progress-card,
.report-card {
  margin-top: 20px;
}

.progress-text {
  text-align: center;
  color: #909399;
  margin-top: 8px;
}
</style>
