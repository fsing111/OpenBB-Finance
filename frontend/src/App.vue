<template>
  <div id="app">
    <el-container class="layout-container">
      <!-- 侧边导航 -->
      <el-aside width="220px" class="layout-aside">
        <div class="logo">
          <h2>📊 金融智能平台</h2>
        </div>
        <el-menu
          :default-active="activeMenu"
          router
          background-color="#304156"
          text-color="#bfcbd9"
          active-text-color="#409EFF"
        >
          <el-menu-item index="/cleaning">
            <el-icon><DataAnalysis /></el-icon>
            <span>数据清洗工作台</span>
          </el-menu-item>
          <el-menu-item index="/analysis">
            <el-icon><TrendCharts /></el-icon>
            <span>金融分析看板</span>
          </el-menu-item>
          <el-menu-item index="/dashboard">
            <el-icon><Odometer /></el-icon>
            <span>风控仪表盘</span>
          </el-menu-item>
          <el-menu-item index="/copilot">
            <el-icon><ChatDotRound /></el-icon>
            <span>AI Copilot</span>
          </el-menu-item>
        </el-menu>
      </el-aside>

      <!-- 主内容区 -->
      <el-container>
        <el-header class="layout-header">
          <div class="header-left">
            <span class="page-title">{{ $route.meta.title }}</span>
          </div>
          <div class="header-right">
            <template v-if="authStore.isLoggedIn && authStore.user">
              <span class="user-info">{{ authStore.user.username }}</span>
              <el-button type="danger" text @click="handleLogout">退出</el-button>
            </template>
            <template v-else>
              <el-button type="primary" @click="$router.push('/login')">登录</el-button>
            </template>
          </div>
        </el-header>
        <el-main class="layout-main">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/store/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const activeMenu = computed(() => route.path)

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout-container {
  height: 100vh;
}

.layout-aside {
  background-color: #304156;
  overflow-y: auto;
}

.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.logo h2 {
  color: #fff;
  font-size: 16px;
  margin: 0;
  white-space: nowrap;
}

.layout-header {
  background: #fff;
  border-bottom: 1px solid #e6e6e6;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-info {
  color: #606266;
}

.layout-main {
  background-color: #f0f2f5;
  padding: 24px;
  overflow-y: auto;
}
</style>
