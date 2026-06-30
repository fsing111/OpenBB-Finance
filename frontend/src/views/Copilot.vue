<template>
  <div class="copilot-page">
    <el-card class="chat-card">
      <template #header>
        <div class="chat-header">
          <span>🤖 AI 金融分析 Copilot</span>
          <el-tag type="info" size="small">基于 DeepSeek 大模型</el-tag>
        </div>
      </template>

      <!-- 对话消息区 -->
      <div class="chat-messages" ref="messagesRef">
        <div v-if="messages.length === 0" class="chat-welcome">
          <el-icon :size="48" color="#409EFF"><ChatDotRound /></el-icon>
          <h3>金融智能助手</h3>
          <p>我可以帮你：</p>
          <div class="suggestion-chips">
            <el-tag
              v-for="q in suggestions"
              :key="q"
              class="suggestion-chip"
              @click="sendMessage(q)"
            >
              {{ q }}
            </el-tag>
          </div>
        </div>

        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          :class="['message', msg.role === 'user' ? 'message-user' : 'message-assistant']"
        >
          <div class="message-content" v-html="msg.content"></div>
        </div>
      </div>

      <!-- 输入框 -->
      <div class="chat-input">
        <el-input
          v-model="inputText"
          type="textarea"
          :rows="2"
          placeholder="输入你的问题，例如：分析苹果公司近5年的自由现金流趋势..."
          @keydown.enter.exact.prevent="sendMessage()"
        />
        <el-button
          type="primary"
          :disabled="!inputText.trim() || loading"
          :loading="loading"
          @click="sendMessage()"
          style="margin-top: 8px"
        >
          发送
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick } from 'vue'

interface Message {
  role: 'user' | 'assistant'
  content: string
}

const messages = ref<Message[]>([])
const inputText = ref('')
const loading = ref(false)
const messagesRef = ref<HTMLElement>()

const suggestions = [
  '这个数据集有什么质量问题？',
  '分析苹果公司近5年的营收趋势',
  '我的投资组合风险敞口有多大？',
  '帮我检测数据中的异常值',
]

function sendMessage(text?: string) {
  const msg = text || inputText.value.trim()
  if (!msg || loading.value) return

  messages.value.push({ role: 'user', content: msg })
  inputText.value = ''
  loading.value = true

  // TODO: 第4周接入 LLM Copilot API
  setTimeout(() => {
    messages.value.push({
      role: 'assistant',
      content:
        '👋 **LLM Copilot 模块将在第4周实现。**\n\n届时将支持：\n- 意图识别与路由（清洗/分析/风控）\n- OpenBB 工具调用获取实时金融数据\n- 流式对话输出\n- Markdown + 图表嵌入渲染\n\n敬请期待！',
    })
    loading.value = false
    nextTick(() => {
      if (messagesRef.value) {
        messagesRef.value.scrollTop = messagesRef.value.scrollHeight
      }
    })
  }, 1000)
}
</script>

<style scoped>
.copilot-page {
  max-width: 900px;
  margin: 0 auto;
}

.chat-card {
  height: calc(100vh - 140px);
  display: flex;
  flex-direction: column;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #fafafa;
  border-radius: 8px;
  margin-bottom: 16px;
}

.chat-welcome {
  text-align: center;
  padding: 40px 20px;
}

.chat-welcome h3 {
  margin: 12px 0 8px;
}

.chat-welcome p {
  color: #909399;
  margin-bottom: 12px;
}

.suggestion-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}

.suggestion-chip {
  cursor: pointer;
  transition: all 0.2s;
}

.suggestion-chip:hover {
  transform: translateY(-1px);
}

.message {
  margin-bottom: 16px;
}

.message-user {
  text-align: right;
}

.message-user .message-content {
  display: inline-block;
  background: #409eff;
  color: #fff;
  padding: 10px 16px;
  border-radius: 12px 12px 4px 12px;
  max-width: 80%;
}

.message-assistant .message-content {
  display: inline-block;
  background: #fff;
  border: 1px solid #e4e7ed;
  padding: 10px 16px;
  border-radius: 12px 12px 12px 4px;
  max-width: 80%;
}

.chat-input {
  border-top: 1px solid #ebeef5;
  padding-top: 12px;
}
</style>
