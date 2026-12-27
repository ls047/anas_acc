<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

const props = defineProps<{
  page: number
  pageCount: number
  total: number
  shown: number
}>()
const pageSize = defineModel<number>('pageSize', { default: 10 })
const emit = defineEmits<{ go: [page: number] }>()
const jump = ref(String(props.page))
const root = ref<HTMLElement | null>(null)

watch(
  () => props.page,
  (value) => {
    jump.value = String(value)
  },
)

function scrollToTable() {
  const host = root.value
  if (!host) return
  const table = host.parentElement?.querySelector('table') ?? host.closest('section')
  table?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function go(next: number) {
  emit('go', next)
  void nextTick(scrollToTable)
}

const skipSizeWatch = ref(true)
watch(pageSize, () => {
  if (skipSizeWatch.value) {
    skipSizeWatch.value = false
    return
  }
  void nextTick(scrollToTable)
})

const buttons = computed(() => {
  const count = props.pageCount
  const current = props.page
  if (count <= 7) return Array.from({ length: count }, (_, index) => index + 1)
  const marks = new Set([1, 2, count - 1, count, current - 1, current, current + 1])
  const list: (number | 'gap')[] = []
  let last = 0
  for (let number = 1; number <= count; number += 1) {
    if (!marks.has(number) || number < 1 || number > count) continue
    if (last && number - last > 1) list.push('gap')
    list.push(number)
    last = number
  }
  return list
})

function setPageSize(raw: string) {
  pageSize.value = Number(raw) || 10
  go(1)
}

function teleport() {
  go(Number(jump.value))
}
</script>

<template>
  <div ref="root" class="mt-4 flex flex-wrap items-center justify-between gap-3">
    <p class="text-sm text-muted">عرض {{ shown }} من {{ total }} · صفحة {{ page }} من {{ pageCount }}</p>
    <div class="flex flex-wrap items-center gap-2">
      <label class="flex items-center gap-2 text-sm text-muted">
        حجم الصفحة
        <select
          class="rounded-lg border border-line px-2 py-1 text-ink"
          :value="String(pageSize || 10)"
          @change="setPageSize(($event.target as HTMLSelectElement).value)"
        >
          <option value="10">10</option>
          <option value="25">25</option>
          <option value="50">50</option>
          <option value="100">100</option>
        </select>
      </label>
      <button
        class="rounded-full border border-line px-3 py-1 text-sm disabled:opacity-40"
        type="button"
        :disabled="page <= 1"
        @click="go(page - 1)"
      >
        السابق
      </button>
      <button
        v-for="(item, index) in buttons"
        :key="`${item}-${index}`"
        class="min-w-8 rounded-full px-2 py-1 text-sm"
        :class="item === page ? 'bg-forest text-[#f6f1e7]' : 'border border-line'"
        type="button"
        :disabled="item === 'gap'"
        @click="item !== 'gap' && go(item)"
      >
        {{ item === 'gap' ? '…' : item }}
      </button>
      <button
        class="rounded-full border border-line px-3 py-1 text-sm disabled:opacity-40"
        type="button"
        :disabled="page >= pageCount"
        @click="go(page + 1)"
      >
        التالي
      </button>
      <form class="flex items-center gap-1" @submit.prevent="teleport">
        <input
          v-model="jump"
          class="w-16 rounded-lg border border-line px-2 py-1 text-center text-sm"
          type="number"
          min="1"
          :max="pageCount"
          aria-label="انتقل إلى صفحة"
        />
        <button class="rounded-full bg-forest px-3 py-1 text-sm text-[#f6f1e7]" type="submit">انتقل</button>
      </form>
    </div>
  </div>
</template>
