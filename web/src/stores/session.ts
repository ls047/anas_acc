import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, post, setToken } from '@/lib/api'

export type Role = { id: number; name: string; is_system: boolean }
export type User = {
  id: number
  username: string
  display_name: string
  active: boolean
  roles: Role[]
  permissions: string[]
  all_stores: boolean
  stores: { id: number; code: string; name: string }[]
}

export type Store = { id: number; code: string; name: string; kind: string; active: boolean }

export const useSession = defineStore('session', () => {
  const user = ref<User | null>(null)
  const stores = ref<Store[]>([])
  const storeId = ref<number | null>(Number(localStorage.getItem('anas_store')) || null)
  const ready = ref(false)
  const can = (code: string) => Boolean(user.value?.permissions.includes(code))
  const signedIn = computed(() => user.value !== null)
  const currentStore = computed(() => stores.value.find((item) => item.id === storeId.value) ?? stores.value[0] ?? null)

  async function restore() {
    if (!localStorage.getItem('anas_token')) {
      ready.value = true
      return
    }
    try {
      user.value = await api<User>('/api/auth/me')
      await loadStores()
    } catch {
      setToken(null)
      user.value = null
    } finally {
      ready.value = true
    }
  }

  async function loadStores() {
    stores.value = await api<Store[]>('/api/stores?active_only=true')
    if (!stores.value.some((item) => item.id === storeId.value)) {
      setStore(stores.value[0]?.id ?? null)
    }
  }

  function setStore(id: number | null) {
    storeId.value = id
    if (id) localStorage.setItem('anas_store', String(id))
    else localStorage.removeItem('anas_store')
  }

  async function login(username: string, password: string) {
    const result = await post<{ token: string; user: User }>('/api/auth/login', { username, password })
    setToken(result.token)
    user.value = result.user
    await loadStores()
  }

  function logout() {
    setToken(null)
    user.value = null
    stores.value = []
  }

  return { user, stores, storeId, currentStore, ready, signedIn, can, restore, login, logout, setStore, loadStores }
})
