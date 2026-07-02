<template>
  <div class="flex items-center justify-center" style="min-height: calc(100vh - 56px);">
    <el-card style="width: 400px; padding: 8px;">
      <!-- Logo + Brand -->
      <div style="text-align: center; margin-bottom: 32px;">
        <div class="logo-icon" style="margin: 0 auto 12px;">O</div>
        <h1 style="font-size: 16px; font-weight: 600; color: var(--el-text-color-primary); margin-bottom: 4px;">OpenBB Finance</h1>
        <p style="font-size: 11px; color: var(--el-text-color-secondary);">AI-Driven Financial Intelligence Platform</p>
      </div>

      <el-form @submit.prevent="handleLogin" label-position="top">
        <el-form-item label="Username">
          <el-input
            v-model="form.username"
            placeholder="Enter your username"
            :prefix-icon="User"
            clearable
          />
        </el-form-item>

        <el-form-item label="Password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="Enter your password"
            :prefix-icon="Lock"
            show-password
            clearable
          />
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            native-type="submit"
            :loading="loading"
            :disabled="!form.username || !form.password"
            style="width: 100%;"
          >
            {{ loading ? 'Signing in...' : 'Sign In' }}
          </el-button>
        </el-form-item>

        <div style="text-align: center; font-size: 12px; color: var(--el-text-color-secondary);">
          Don't have an account?
          <router-link to="/register" style="color: var(--el-color-primary); font-weight: 500;">Create one</router-link>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/store/auth'
import { User, Lock } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(false)

const form = reactive({ username: '', password: '' })

async function handleLogin() {
  if (!form.username || !form.password) {
    ElMessage.warning('Please enter username and password')
    return
  }
  loading.value = true
  try {
    await authStore.login(form.username, form.password)
    ElMessage.success('Signed in successfully')
    router.push('/cleaning')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || 'Login failed')
  } finally {
    loading.value = false
  }
}
</script>
