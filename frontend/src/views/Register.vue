<template>
  <div class="flex items-center justify-center" style="min-height: calc(100vh - 56px);">
    <el-card style="width: 400px; padding: 8px;">
      <!-- Logo + Brand -->
      <div style="text-align: center; margin-bottom: 32px;">
        <div class="logo-icon" style="margin: 0 auto 12px;">O</div>
        <h1 style="font-size: 16px; font-weight: 600; color: var(--el-text-color-primary); margin-bottom: 4px;">Create Account</h1>
        <p style="font-size: 11px; color: var(--el-text-color-secondary);">Join the OpenBB Finance Platform</p>
      </div>

      <el-form @submit.prevent="handleRegister" label-position="top">
        <el-form-item label="Username">
          <el-input
            v-model="form.username"
            placeholder="Choose a username"
            :prefix-icon="User"
            clearable
          />
        </el-form-item>

        <el-form-item label="Email">
          <el-input
            v-model="form.email"
            placeholder="Your email address"
            :prefix-icon="Message"
            clearable
          />
        </el-form-item>

        <el-form-item label="Full Name (optional)">
          <el-input
            v-model="form.fullName"
            placeholder="Your full name"
            :prefix-icon="UserFilled"
            clearable
          />
        </el-form-item>

        <el-form-item label="Password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="Create a password (min. 6 characters)"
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
            :disabled="!form.username || !form.email || !form.password"
            style="width: 100%;"
          >
            {{ loading ? 'Creating Account...' : 'Create Account' }}
          </el-button>
        </el-form-item>

        <div style="text-align: center; font-size: 12px; color: var(--el-text-color-secondary);">
          Already have an account?
          <router-link to="/login" style="color: var(--el-color-primary); font-weight: 500;">Sign in</router-link>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/store/auth'
import { User, Lock, Message, UserFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(false)

const form = reactive({
  username: '',
  email: '',
  password: '',
  fullName: '',
})

async function handleRegister() {
  if (!form.username || !form.email || !form.password) {
    ElMessage.warning('Please fill in all required fields')
    return
  }
  if (form.password.length < 6) {
    ElMessage.warning('Password must be at least 6 characters')
    return
  }
  loading.value = true
  try {
    await authStore.register(
      form.username,
      form.email,
      form.password,
      form.fullName || undefined,
    )
    ElMessage.success('Account created successfully!')
    router.push('/cleaning')
  } catch (error: any) {
    const detail = error.response?.data?.detail
    if (detail) {
      ElMessage.error(detail)
    } else {
      ElMessage.error('Registration failed. Please try again.')
    }
  } finally {
    loading.value = false
  }
}
</script>
