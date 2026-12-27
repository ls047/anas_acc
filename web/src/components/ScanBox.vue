<script setup lang="ts">
import { Html5Qrcode } from 'html5-qrcode'
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

const emit = defineEmits<{ code: [value: string] }>()
const typed = ref('')
const cameraOn = ref(false)
const hint = ref('امسح الباركود أو رمز QR، أو اكتب الرمز ثم Enter.')
const readerId = `scan-${Math.random().toString(36).slice(2)}`
const input = ref<HTMLInputElement | null>(null)
let scanner: Html5Qrcode | null = null

function focusCode() {
  input.value?.focus()
}

function submit() {
  const code = typed.value.trim()
  if (!code) return
  emit('code', code)
  typed.value = ''
  nextTick(focusCode)
}

onMounted(() => {
  nextTick(() => {
    focusCode()
    requestAnimationFrame(focusCode)
  })
})

async function startCamera() {
  hint.value = ''
  cameraOn.value = true
  await nextTick()
  scanner = new Html5Qrcode(readerId)
  try {
    await scanner.start(
      { facingMode: 'environment' },
      { fps: 10, qrbox: { width: 240, height: 240 } },
      (text) => {
        emit('code', text)
      },
      () => undefined,
    )
  } catch {
    cameraOn.value = false
    hint.value = 'تعذر فتح الكاميرا. استخدم قارئ الباركود أو أدخل الرمز يدويًا.'
  }
}

async function stopCamera() {
  if (scanner) {
    try {
      await scanner.stop()
      scanner.clear()
    } catch {
      /* already stopped */
    }
    scanner = null
  }
  cameraOn.value = false
}

onBeforeUnmount(() => {
  void stopCamera()
})
</script>

<template>
  <div class="rounded-xl border border-line bg-[#f6f2e9] p-3">
    <p class="mb-2 text-sm font-semibold">مسح باركود أو QR</p>
    <div class="flex flex-wrap gap-2">
      <input
        ref="input"
        v-model="typed"
        class="min-w-48 flex-1 rounded-lg border border-line bg-white px-3 py-2"
        placeholder="امسح هنا ثم Enter"
        @keydown.enter.prevent="submit"
      />
      <button class="rounded-full border border-forest px-4 py-2" type="button" @click="cameraOn ? stopCamera() : startCamera()">
        {{ cameraOn ? 'إيقاف الكاميرا' : 'كاميرا' }}
      </button>
    </div>
    <p v-if="hint" class="mt-2 text-sm text-muted">{{ hint }}</p>
    <div v-show="cameraOn" :id="readerId" class="mt-3 overflow-hidden rounded-lg"></div>
  </div>
</template>
