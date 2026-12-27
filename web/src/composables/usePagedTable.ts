import { computed, ref, watch, type ComputedRef, type Ref } from 'vue'

function sizeOf(value: unknown): number {
  const amount = Number(value)
  return Number.isFinite(amount) && amount > 0 ? amount : 10
}

export function usePagedTable<T>(
  source: () => T[],
  initialSize = 10,
): {
  items: ComputedRef<T[]>
  page: Ref<number>
  pageSize: Ref<number>
  pageCount: ComputedRef<number>
  total: ComputedRef<number>
  goTo: (next: number) => void
} {
  const page = ref(1)
  const pageSize = ref(initialSize)
  const all = computed(source)
  const total = computed(() => all.value.length)
  const pageCount = computed(() => Math.max(1, Math.ceil(total.value / sizeOf(pageSize.value)) || 1))

  watch(pageSize, () => {
    page.value = 1
  })

  watch(pageCount, (count) => {
    if (page.value > count) page.value = count
  })

  const items = computed(() => {
    const size = sizeOf(pageSize.value)
    const start = (page.value - 1) * size
    return all.value.slice(start, start + size)
  })

  function goTo(next: number) {
    const clamped = Math.min(pageCount.value, Math.max(1, Math.trunc(next) || 1))
    page.value = clamped
  }

  return { items, page, pageSize, pageCount, total, goTo }
}
