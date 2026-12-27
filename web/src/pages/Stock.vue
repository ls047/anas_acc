<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import RecordModal from '@/components/RecordModal.vue'
import ScanBox from '@/components/ScanBox.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import ReportFold from '@/components/ReportFold.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { get, getItems, post, query, type Page } from '@/lib/api'
import { arabicDate, money, productLabel, qty, STATUS, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Product = {
  sku: string
  name: string
  brand?: string
  size?: string
  color?: string
  store_id?: number
  store_name?: string
  on_hand: string
  unit: string
  reorder_level: string
  avg_cost: string
  stock_value: string
  low?: boolean
  status?: string
}
type Adjustment = {
  adjusted_at: string
  name: string
  reason: string
  notes: string
  quantity_change: string
  unit: string
  value_change: string
}

const session = useSession()
const reasons = ref<string[]>([])
const open = ref(false)
const error = ref('')
const boot = ref(true)
const viewed = ref<Product | null>(null)
const catalog = ref<{ id: number; name: string; color?: string; size?: string }[]>([])
const form = reactive({
  product_id: 0,
  store_id: 0,
  quantity_change: '',
  adjusted_at: today(),
  reason: '',
  notes: '',
  unit_cost: '',
})

const {
  items: stockItems,
  hasMore: stockHasMore,
  busy: stockBusy,
  loading: stockLoading,
  pageSize: stockPageSize,
  total: stockTotal,
  reload: reloadStock,
  loadMore: loadMoreStock,
  error: stockError,
} = useRemoteList((page, pageSize) => get<Page<Product>>(`/api/stock${query({ page, page_size: pageSize })}`))
const historyItems = ref<Adjustment[]>([])
const historyLoading = ref(false)
const historyOpen = ref(false)

async function reloadHistory() {
  historyLoading.value = true
  try {
    const result = await get<Page<Adjustment>>(`/api/stock${query({ part: 'history', page: 1, page_size: 5 })}`)
    historyItems.value = (result.items ?? []).slice(0, 5)
  } catch {
    historyItems.value = []
  } finally {
    historyLoading.value = false
  }
}

function toggleHistory() {
  historyOpen.value = !historyOpen.value
}

const loading = computed(() => boot.value || stockLoading.value)

async function load() {
  boot.value = true
  try {
    await Promise.all([reloadStock(), reloadHistory()])
    catalog.value = await getItems<{ id: number; name: string; color?: string; size?: string }>(
      `/api/products${query({ active_only: true, lookup: true })}`,
    )
    const meta = await get<{ adjustment_reasons: string[] }>('/api/meta')
    reasons.value = meta.adjustment_reasons
    form.store_id = session.currentStore?.id ?? 0
  } finally {
    boot.value = false
  }
}

async function applyScan(code: string) {
  try {
    const item = await get<{ id: number }>(`/api/scan?code=${encodeURIComponent(code)}`)
    form.product_id = item.id
    error.value = ''
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر قراءة الرمز'
  }
}

async function save() {
  try {
    await post('/api/stock/adjustments', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

onMounted(load)

const viewedFields = computed(() => {
  const row = viewed.value
  if (!row) return []
  return [
    { label: 'الفرع', value: row.store_name || '—' },
    { label: 'الاسم', value: row.name },
    { label: 'اللون', value: row.color || '—' },
    { label: 'المقاس', value: row.size || '—' },
    { label: 'الرمز', value: row.sku },
    { label: 'الكمية', value: `${qty(row.on_hand)} ${row.unit}` },
    { label: 'حد الطلب', value: qty(row.reorder_level) },
    { label: 'متوسط التكلفة', value: money(row.avg_cost) },
    { label: 'قيمة المخزون', value: money(row.stock_value) },
    { label: 'الحالة', value: row.low ? 'منخفض' : STATUS[row.status || 'ok'] },
  ]
})
</script>

<template>
  <PageHeader title="المخزون" lede="استخدم التسوية للتالف أو الجرد أو المرتجع أو الرصيد الافتتاحي. الكمية الموجبة تضيف، والسالبة تنقص." />
  <button v-if="session.can('stock.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    تسوية
  </button>
  <ReportFold
    class="mb-6"
    title="آخر التسويات"
    :count="historyItems.length"
    :open="historyOpen"
    :loading="historyLoading"
    @toggle="toggleHistory"
  >
    <template #loading>
      <TableSkeleton :columns="6" :rows="5" />
    </template>
    <table class="ledger">
      <thead>
        <tr>
          <th>التاريخ</th>
          <th>الصنف</th>
          <th>السبب</th>
          <th>الكمية</th>
          <th>الوحدة</th>
          <th>تغير القيمة</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="!historyItems.length">
          <td colspan="6" class="py-6 text-center text-muted">لا توجد تسويات</td>
        </tr>
        <tr v-for="row in historyItems" :key="`${row.adjusted_at}-${row.name}-${row.quantity_change}`">
          <td>{{ arabicDate(row.adjusted_at) }}</td>
          <td>{{ row.name }}</td>
          <td>{{ row.reason }}{{ row.notes ? ` — ${row.notes}` : '' }}</td>
          <td class="num">{{ qty(row.quantity_change) }}</td>
          <td>{{ row.unit }}</td>
          <td class="num">{{ money(row.value_change) }}</td>
        </tr>
      </tbody>
    </table>
  </ReportFold>
  <p v-if="stockError" class="mb-3 text-bad">{{ stockError }}</p>
  <TableSkeleton v-if="loading" :columns="9" />
  <div v-else class="list-pane" data-infinite-root>
    <table class="ledger">
      <thead>
        <tr>
          <th>الفرع</th>
          <th>الاسم</th>
          <th>الرمز</th>
          <th>الكمية</th>
          <th>الوحدة</th>
          <th>حد الطلب</th>
          <th>متوسط التكلفة</th>
          <th>قيمة المخزون</th>
          <th>الحالة</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in stockItems" :key="`${row.store_id}-${row.sku}`" class="cursor-pointer" @click="viewed = row">
          <td class="clip">{{ row.store_name || '—' }}</td>
          <td class="clip font-semibold" :title="productLabel(row)">{{ productLabel(row) }}</td>
          <td class="clip" :title="row.sku">{{ row.sku }}</td>
          <td class="num">{{ qty(row.on_hand) }}</td>
          <td>{{ row.unit }}</td>
          <td class="num">{{ qty(row.reorder_level) }}</td>
          <td class="num">{{ money(row.avg_cost) }}</td>
          <td class="num">{{ money(row.stock_value) }}</td>
          <td>
            <span class="mark" :class="row.low ? 'mark-low' : `mark-${row.status || 'ok'}`">
              {{ row.low ? 'منخفض' : STATUS[row.status || 'ok'] }}
            </span>
          </td>
        </tr>
      </tbody>
    </table>
    <InfiniteLoader
      :has-more="stockHasMore"
      :busy="stockBusy"
      :shown="stockItems.length"
      :total="stockTotal"
      @more="loadMoreStock"
    />
  </div>
  <RecordModal v-if="viewed" :title="viewed.name" :fields="viewedFields" @close="viewed = null" />
  <Modal v-if="open" title="تسوية مخزون" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <ScanBox class="mb-3" @code="applyScan" />
    <div class="grid gap-3">
      <label>الفرع
        <select v-model.number="form.store_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option v-for="store in session.stores" :key="store.id" :value="store.id">{{ store.name }}</option>
        </select>
      </label>
      <label>الصنف
        <select v-model.number="form.product_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option :value="0" disabled>اختر</option>
          <option v-for="item in catalog" :key="item.id" :value="item.id">{{ productLabel(item) }}</option>
        </select>
      </label>
      <label>تغير الكمية<input v-model="form.quantity_change" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>السبب
        <select v-model="form.reason" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option value="" disabled>اختر</option>
          <option v-for="reason in reasons" :key="reason" :value="reason">{{ reason }}</option>
        </select>
      </label>
      <label>التاريخ<input v-model="form.adjusted_at" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>تكلفة الوحدة عند الإضافة<input v-model="form.unit_cost" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>ملاحظات<input v-model="form.notes" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
