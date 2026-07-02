/**
 * main.ts — Vue 3 应用入口
 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import * as echarts from 'echarts'

// Element Plus
import 'element-plus/theme-chalk/index.css'

import App from './App.vue'
import router from './router'
import { theme as openbbTheme } from './chart-theme'
import './style.css'

// 注册 ECharts OpenBB 主题
echarts.registerTheme('openbb', openbbTheme)

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
