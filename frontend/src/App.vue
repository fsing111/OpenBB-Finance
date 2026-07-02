<template>
  <div class="app-layout">
    <!-- 侧边栏 -->
    <el-menu
      :default-active="route.path"
      class="app-sidebar"
      router
      :collapse="false"
      background-color="transparent"
    >
      <!-- Logo -->
      <div class="brand-header">
        <div class="logo-icon">O</div>
        <span>OpenBB Finance</span>
      </div>

      <el-menu-item index="/cleaning">
        <el-icon><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M3 3v18h18M7 16l4-8 4 4 4-6"/></svg></el-icon>
        <span>Data Cleaning</span>
      </el-menu-item>
      <el-menu-item index="/analysis">
        <el-icon><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M17 8l-5-5-5 5M12 3v12"/></svg></el-icon>
        <span>Market Analysis</span>
      </el-menu-item>
      <el-menu-item index="/dashboard">
        <el-icon><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg></el-icon>
        <span>Risk Dashboard</span>
      </el-menu-item>
      <el-menu-item index="/copilot">
        <el-icon><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01"/></svg></el-icon>
        <span>AI Copilot</span>
      </el-menu-item>

      <div style="margin-top: auto; padding: 12px 16px; font-size: 10px; color: var(--el-text-color-placeholder); border-top: 1px solid var(--el-border-color);">
        <span style="display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #22c861; margin-right: 6px;"></span>
        Platform v0.2.0
      </div>
    </el-menu>

    <!-- 主区域 -->
    <div class="app-main">
      <!-- 顶栏 -->
      <header class="app-header">
        <div class="flex items-center gap-3">
          <span style="font-size: 14px; font-weight: 600; color: var(--el-text-color-primary);">{{ route.meta.title }}</span>
          <el-divider direction="vertical" />
          <span style="font-size: 11px; color: var(--el-text-color-secondary);">AI-Driven Financial Intelligence</span>
        </div>
        <div class="flex items-center gap-3">
          <template v-if="authStore.isLoggedIn && authStore.user">
            <span style="font-size: 12px; color: var(--el-text-color-secondary);">{{ authStore.user.username }}</span>
            <el-button size="small" @click="handleLogout">退出</el-button>
          </template>
          <el-button v-else size="small" type="primary" @click="$router.push('/login')">登录</el-button>
        </div>
      </header>

      <!-- 内容区 -->
      <main class="app-content">
        <!-- 未登录引导条 -->
        <el-alert
          v-if="!authStore.isLoggedIn && showLoginBanner"
          title="Viewing demo data. Sign in for real-time financial data and full platform access."
          type="info"
          :closable="true"
          show-icon
          @close="showLoginBanner = false"
          style="margin-bottom: 16px;"
        />
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/store/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const showLoginBanner = ref(true)

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>
