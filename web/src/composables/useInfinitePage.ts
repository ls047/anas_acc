import { computed, ref, watch, type ComputedRef, type Ref } from 'vue'

function sizeOf(value: unknown): number {
  const amount = Number(value)
  return Number.isFinite(amount) && amount > 0 ? amount : 10
}

export function useInfinitePage<T>(
  source: () => T[],
  initialSize = 10,
): {
  items: ComputedRef<T[]>
  hasMore: ComputedRef<boolean>
  busy: Ref<boolean>
  shown: Ref<number>
  pageSize: Ref<number>
  loadMore: () => Promise<void>
} {
  const pageSize = ref(sizeOf(initialSize))
  const shown = ref(sizeOf(initialSize))
  const busy = ref(false)
  const all = computed(source)

  watch([all, pageSize], () => {
    shown.value = sizeOf(pageSize.value)
  })

  const items = computed(() => all.value.slice(0, shown.value))
  const hasMore = computed(() => shown.value < all.value.length)

  async function loadMore() {
    if (!hasMore.value || busy.value) return
    busy.value = true
    await new Promise((resolve) => window.setTimeout(resolve, 280))
    shown.value += sizeOf(pageSize.value)
    busy.value = false
  }

  return { items, hasMore, busy, shown, pageSize, loadMore }
}
