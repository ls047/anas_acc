import { computed, onMounted, ref, watch, type ComputedRef, type Ref } from 'vue'
import { asPage, type Page } from '@/lib/api'

const CHUNK = 10

function sizeOf(value: unknown): number {
  const amount = Number(value)
  return Number.isFinite(amount) && amount > 0 ? amount : CHUNK
}

export function useRemoteList<T>(loader: (page: number, pageSize: number) => Promise<Page<T> | T[]>): {
  items: Ref<T[]>
  hasMore: ComputedRef<boolean>
  busy: Ref<boolean>
  loading: Ref<boolean>
  shown: ComputedRef<number>
  pageSize: Ref<number>
  total: Ref<number>
  facets: Ref<Record<string, string[]>>
  error: Ref<string>
  reload: () => Promise<void>
  loadMore: () => Promise<void>
} {
  const items = ref<T[]>([]) as Ref<T[]>
  const page = ref(1)
  const pageSize = ref(CHUNK)
  const total = ref(0)
  const busy = ref(false)
  const loading = ref(true)
  const error = ref('')
  const facets = ref<Record<string, string[]>>({})
  let pending = false
  const hasMore = computed(() => items.value.length < total.value)
  const shown = computed(() => items.value.length)
  let seq = 0
  let fetchMore = 0

  function apply(result: Page<T>, append: boolean) {
    const next = result.items ?? []
    items.value = append ? [...items.value, ...next] : next
    const amount = Number(result.total)
    total.value = Number.isFinite(amount) && amount >= 0 ? amount : items.value.length
    if (result.facets) facets.value = result.facets
  }

  async function reload() {
    const mine = ++seq
    fetchMore += 1
    pending = true
    busy.value = false
    loading.value = true
    page.value = 1
    error.value = ''
    try {
      const result = asPage<T>(await loader(1, sizeOf(pageSize.value)))
      if (mine !== seq) return
      apply(result, false)
    } catch (exc) {
      if (mine !== seq) return
      items.value = []
      total.value = 0
      error.value = exc instanceof Error ? exc.message : 'تعذر التحميل'
    } finally {
      if (mine === seq) {
        pending = false
        loading.value = false
      }
    }
  }

  async function loadMore() {
    if (!hasMore.value || pending || busy.value || loading.value || error.value) return
    const mine = seq
    const token = ++fetchMore
    pending = true
    busy.value = true
    try {
      const size = sizeOf(pageSize.value)
      const next = page.value + 1
      const result = asPage<T>(await loader(next, size))
      if (mine !== seq || token !== fetchMore) return
      const batch = result.items ?? []
      if (!batch.length) {
        total.value = items.value.length
        return
      }
      apply(result, true)
      page.value = next
      if (batch.length < size) total.value = items.value.length
    } catch (exc) {
      if (mine !== seq || token !== fetchMore) return
      error.value = exc instanceof Error ? exc.message : 'تعذر التحميل'
      total.value = items.value.length
    } finally {
      if (token === fetchMore) {
        pending = false
        busy.value = false
      }
    }
  }

  onMounted(() => {
    void reload()
  })

  return { items, hasMore, busy, loading, shown, pageSize, total, facets, error, reload, loadMore }
}

export function useRemotePage<T>(loader: (page: number, pageSize: number) => Promise<Page<T> | T[]>): {
  items: Ref<T[]>
  page: Ref<number>
  pageSize: Ref<number>
  pageCount: ComputedRef<number>
  total: Ref<number>
  loading: Ref<boolean>
  error: Ref<string>
  goTo: (next: number) => Promise<void>
  reload: () => Promise<void>
} {
  const items = ref<T[]>([]) as Ref<T[]>
  const page = ref(1)
  const pageSize = ref(CHUNK)
  const total = ref(0)
  const loading = ref(false)
  const error = ref('')
  const pageCount = computed(() => Math.max(1, Math.ceil(total.value / sizeOf(pageSize.value)) || 1))

  async function fetchPage(next: number) {
    loading.value = true
    error.value = ''
    try {
      const size = sizeOf(pageSize.value)
      const known = Number(total.value)
      const last =
        Number.isFinite(known) && known > 0
          ? Math.max(1, Math.ceil(known / size) || 1)
          : Math.max(1, Math.trunc(next) || 1)
      const clamped = Math.min(Math.max(1, Math.trunc(next) || 1), last)
      const result = asPage<T>(await loader(clamped, size))
      items.value = result.items ?? []
      const amount = Number(result.total)
      total.value = Number.isFinite(amount) ? amount : items.value.length
      page.value = result.page || clamped
    } catch (exc) {
      items.value = []
      error.value = exc instanceof Error ? exc.message : 'تعذر التحميل'
    } finally {
      loading.value = false
    }
  }

  async function reload() {
    page.value = 1
    await fetchPage(1)
  }

  async function goTo(next: number) {
    await fetchPage(next)
  }

  const skipSize = ref(true)
  watch(pageSize, (next, prev) => {
    if (skipSize.value) {
      skipSize.value = false
      return
    }
    if (sizeOf(next) === sizeOf(prev)) return
    void reload()
  })

  return { items, page, pageSize, pageCount, total, loading, error, goTo, reload }
}
