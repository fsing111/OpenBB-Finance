/**
 * Vue Router 配置
 *
 * 路由结构：
 * - /              → 重定向到 /cleaning
 * - /cleaning      → 数据清洗工作台
 * - /analysis      → 金融分析看板
 * - /dashboard     → 风控仪表盘
 * - /copilot       → AI Copilot 对话面板
 * - /login         → 登录页
 */

import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录' },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/Register.vue'),
    meta: { title: '注册' },
  },
  {
    path: '/',
    redirect: '/cleaning',
  },
  {
    path: '/cleaning',
    name: 'Cleaning',
    component: () => import('@/views/Cleaning.vue'),
    meta: { title: '数据清洗工作台' },
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('@/views/Analysis.vue'),
    meta: { title: '金融分析看板' },
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
    meta: { title: '风控仪表盘' },
  },
  {
    path: '/copilot',
    name: 'Copilot',
    component: () => import('@/views/Copilot.vue'),
    meta: { title: 'AI Copilot' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 路由标题更新
router.afterEach((to) => {
  document.title = `${to.meta.title || ''} | 金融数据智能清洗与分析平台`
})

export default router
