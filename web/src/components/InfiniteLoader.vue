<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  hasMore: boolean
  busy: boolean
  shown: number
  total: number
}>()
const emit = defineEmits<{ more: [] }>()
const sentinel = ref<HTMLElement | null>(null)
let observer: IntersectionObserver | null = null

function scrollRoot(): HTMLElement | null {
  const el = sentinel.value
  if (!el) return null
  const pane = el.closest('[data-infinite-root]')
  if (pane instanceof HTMLElement) return pane
  const main = el.closest('main')
  return main instanceof HTMLElement ? main : null
}

function visible(): boolean {
  const el = sentinel.value
  if (!el) return false
  const root = scrollRoot()
  const box = el.getBoundingClientRect()
  const frame = root ? root.getBoundingClientRect() : { top: 0, bottom: window.innerHeight }
  return box.top < frame.bottom + 48 && box.bottom > frame.top - 48
}

function pull() {
  if (props.busy || !props.hasMore) return
  if (visible()) emit('more')
}

function bind() {
  observer?.disconnect()
  observer = null
  const el = sentinel.value
  if (!el || !props.hasMore) return
  const root = scrollRoot()
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) pull()
    },
    { root, rootMargin: '48px' },
  )
  observer.observe(el)
}

onMounted(bind)
watch([sentinel, () => props.hasMore], bind)
watch(
  () => props.busy,
  (busy, wasBusy) => {
    if (wasBusy && !busy) void nextTick(pull)
  },
)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <p class="mt-4 text-sm text-muted">عرض {{ shown }} من {{ total }}</p>
  <div v-if="hasMore" ref="sentinel" class="mt-4 flex flex-col items-center gap-2 py-4">
    <div class="loader-ring" :class="busy ? 'opacity-100' : 'opacity-50'" />
    <p class="text-sm text-muted">{{ busy ? 'جاري تحميل المزيد…' : 'مرّر للأسفل لتحميل المزيد' }}</p>
  </div>
  <p v-else-if="total" class="mt-3 text-center text-sm text-muted">نهاية القائمة</p>
</template>
