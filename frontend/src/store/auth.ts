/**
 * Pinia 状态管理 — 用户认证 Store
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000/api/v1'

export interface UserInfo {
  id: string
  username: string
  email: string
  full_name: string | null
  is_active: boolean
  created_at: string
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem('access_token'))
  const refreshToken = ref<string | null>(localStorage.getItem('refresh_token'))
  const user = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => !!token.value)

  function setTokens(access: string, refresh: string) {
    token.value = access
    refreshToken.value = refresh
    localStorage.setItem('access_token', access)
    localStorage.setItem('refresh_token', refresh)
  }

  function clearAuth() {
    token.value = null
    refreshToken.value = null
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  async function login(username: string, password: string) {
    const response = await axios.post(`${API_BASE}/auth/login`, {
      username,
      password,
    })
    const { access_token, refresh_token } = response.data
    setTokens(access_token, refresh_token)
    await fetchUser()
  }

  async function register(
    username: string,
    email: string,
    password: string,
    fullName?: string
  ) {
    const response = await axios.post(`${API_BASE}/auth/register`, {
      username,
      email,
      password,
      full_name: fullName,
    })
    const { access_token, refresh_token } = response.data
    setTokens(access_token, refresh_token)
    await fetchUser()
  }

  async function fetchUser() {
    if (!token.value) return
    try {
      const response = await axios.get(`${API_BASE}/auth/me`, {
        headers: { Authorization: `Bearer ${token.value}` },
      })
      user.value = response.data
    } catch {
      clearAuth()
    }
  }

  function logout() {
    clearAuth()
  }

  return {
    token,
    refreshToken,
    user,
    isLoggedIn,
    login,
    register,
    logout,
    fetchUser,
  }
})
