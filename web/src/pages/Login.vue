<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { motion } from 'motion-v'
import { useSession } from '@/stores/session'
import { ApiError } from '@/lib/api'

const username = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
const session = useSession()
const router = useRouter()

async function submit() {
  error.value = ''
  busy.value = true
  try {
    await session.login(username.value.trim(), password.value)
    await router.push('/')
  } catch (exc) {
    error.value = exc instanceof ApiError ? exc.message : 'تعذر تسجيل الدخول.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <motion.div
    class="flex h-full items-center justify-center overflow-auto bg-forest p-6 text-[#f6f1e7]"
    :initial="{ opacity: 0, y: 24 }"
    :animate="{ opacity: 1, y: 0 }"
    :transition="{ duration: 0.5 }"
  >
    <form class="w-full max-w-md rounded-2xl bg-paper p-8 text-ink shadow-xl" @submit.prevent="submit">
      <h1 class="text-3xl font-bold text-forest">حسابات أنس</h1>
      <p class="mt-2 text-muted">نظام متكامل للفروع والمخزون والمبيعات</p>
      <label class="mt-6 block text-sm">اسم المستخدم</label>
      <input v-model="username" class="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2" autocomplete="username" />
      <label class="mt-4 block text-sm">كلمة المرور</label>
      <input
        v-model="password"
        class="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2"
        type="password"
        autocomplete="current-password"
      />
      <p v-if="error" class="mt-3 text-bad">{{ error }}</p>
      <button
        class="mt-6 w-full rounded-full bg-forest py-2 text-[#f6f1e7] disabled:opacity-60"
        :disabled="busy"
        type="submit"
      >
        دخول
      </button>
      <p class="mt-4 text-sm text-muted">يمكنك الدخول باسم الدخول أو الاسم الظاهر.</p>
    </form>
  </motion.div>
</template>
