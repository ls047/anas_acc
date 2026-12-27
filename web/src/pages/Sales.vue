<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import ScanBox from '@/components/ScanBox.vue'
import TableFilterBar, { type FilterField } from '@/components/TableFilterBar.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { get, getItems, post, query, type Page } from '@/lib/api'
import { arabicDate, money, productLabel, qty, today } from '@/lib/format'
import { matchesQuery } from '@/lib/tableFilter'
import { useSession } from '@/stores/session'

type Sale = {
  id: number
  reference: string
  sold_at: string
  customer_name: string
  store_name?: string
  line_count?: number
  total_revenue: string
  total_cogs: string
  gross_profit: string
}
type Detail = Sale & {
  lines: {
    name: string
    sku: string
    quantity: string
    unit: string
    unit_price: string
    unit_cost: string
    line_revenue: string
    gross_profit: string
  }[]
}

const session = useSession()
const products = ref<{ id: number; name: string; sku?: string; selling_price: string; color?: string; size?: string }[]>([])
const open = ref(false)
const detail = ref<Detail | null>(null)
const error = ref('')
const itemQuery = ref('')
const filters = ref({
  q: '',
  store: '',
  customer: '',
  from: '',
  to: '',
  minAmount: '',
  maxAmount: '',
  profit: '',
})
const form = reactive({
  store_id: 0,
  customer_name: 'زبون عابر',
  sold_at: today(),
  notes: '',
  lines: [{ product_id: 0, quantity: '1', unit_price: '0' }],
})

const { items, hasMore, busy, loading, pageSize, total, facets, error: listError, reload, loadMore } = useRemoteList((page, pageSize) =>
  get<Page<Sale>>(
    `/api/sales${query({
      q: filters.value.q,
      store: filters.value.store,
      customer: filters.value.customer,
      start: filters.value.from,
      end: filters.value.to,
      min_amount: filters.value.minAmount,
      max_amount: filters.value.maxAmount,
      profit: filters.value.profit,
      page,
      page_size: pageSize,
    })}`,
  ),
)

async function loadForm() {
  products.value = await getItems<{ id: number; name: string; sku?: string; selling_price: string; color?: string; size?: string }>(
    `/api/products${query({ active_only: true, lookup: true })}`,
  )
  form.store_id = session.currentStore?.id ?? 0
}

async function load() {
  await Promise.all([reload(), loadForm()])
}

async function show(id: number) {
  detail.value = await get<Detail>(`/api/sales/${id}`)
}

type Scanned = { id: number; selling_price: string; name: string }

async function applyScan(code: string) {
  try {
    const item = await get<Scanned>(
      `/api/scan?code=${encodeURIComponent(code)}&store_id=${form.store_id || ''}`,
    )
    const existing = form.lines.find((line) => line.product_id === item.id)
    if (existing) {
      existing.quantity = String(Number(existing.quantity || 0) + 1)
    } else {
      const blank = form.lines.find((line) => line.product_id === 0)
      const next = { product_id: item.id, quantity: '1', unit_price: item.selling_price }
      if (blank) Object.assign(blank, next)
      else form.lines.push(next)
    }
    error.value = ''
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر قراءة الرمز'
  }
}

async function save() {
  try {
    await post('/api/sales', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

let filterTimer = 0
watch(
  () => JSON.stringify(filters.value),
  () => {
    window.clearTimeout(filterTimer)
    filterTimer = window.setTimeout(() => {
      void reload()
    }, 250)
  },
)
onMounted(load)

const productChoices = computed(() => {
  const chosen = new Set(form.lines.map((line) => line.product_id))
  return products.value.filter(
    (item) =>
      chosen.has(item.id) || matchesQuery(itemQuery.value, item.name, item.sku, item.color, item.size),
  )
})

const filterFields = computed<FilterField[]>(() => [
  { key: 'q', label: 'بحث', type: 'text', placeholder: 'مرجع، زبون، فرع' },
  {
    key: 'store',
    label: 'الفرع',
    type: 'select',
    options: (facets.value.stores ?? []).map((value) => ({ value, label: value })),
  },
  {
    key: 'customer',
    label: 'الزبون',
    type: 'select',
    options: (facets.value.customers ?? []).map((value) => ({ value, label: value })),
  },
  { key: 'from', label: 'من تاريخ', type: 'date' },
  { key: 'to', label: 'إلى تاريخ', type: 'date' },
  { key: 'minAmount', label: 'أدنى إيراد', type: 'number', placeholder: '0' },
  { key: 'maxAmount', label: 'أعلى إيراد', type: 'number' },
  {
    key: 'profit',
    label: 'الربح',
    type: 'select',
    options: [
      { value: 'gain', label: 'ربح' },
      { value: 'loss', label: 'خسارة' },
      { value: 'zero', label: 'صفر' },
    ],
  },
])
</script>

<template>
  <PageHeader title="المبيعات" lede="كل فاتورة تحفظ الإيراد والتكلفة التي خرجت من الرف، فيبقى هامشها مع السند." />
  <button v-if="session.can('sales.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    تسجيل بيع
  </button>
  <TableFilterBar v-model="filters" :fields="filterFields" :shown="items.length" :total="total" />
  <p v-if="listError" class="mb-3 text-bad">{{ listError }}</p>
  <TableSkeleton v-if="loading" :columns="7" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>المرجع</th>
        <th>التاريخ</th>
        <th>الفرع</th>
        <th>الزبون</th>
        <th>الإيراد</th>
        <th>التكلفة</th>
        <th>الربح</th>
      </tr>
    </thead>
    <tbody>
      <tr v-if="!items.length">
        <td colspan="7" class="py-8 text-center text-muted">لا توجد فواتير تطابق التصفية.</td>
      </tr>
      <tr v-for="row in items" :key="row.id" class="cursor-pointer" @click="show(row.id)">
        <td class="clip font-semibold" :title="row.reference">{{ row.reference }}</td>
        <td>{{ arabicDate(row.sold_at) }}</td>
        <td class="clip">{{ row.store_name || '—' }}</td>
        <td class="clip" :title="row.customer_name">{{ row.customer_name }}</td>
        <td class="num">{{ money(row.total_revenue) }}</td>
        <td class="num">{{ money(row.total_cogs) }}</td>
        <td class="num">{{ money(row.gross_profit) }}</td>
      </tr>
    </tbody>
  </table>
  <InfiniteLoader
    v-if="!loading"
    :has-more="hasMore"
    :busy="busy"
    :shown="items.length"
    :total="total"
    @more="loadMore"
  />
  <Modal v-if="detail" :title="detail.reference" @close="detail = null">
    <dl class="mb-4 grid gap-3 sm:grid-cols-2">
      <div class="rounded-xl bg-paper px-3 py-2">
        <dt class="text-sm text-muted">الزبون</dt>
        <dd class="mt-1 break-words font-medium">{{ detail.customer_name }}</dd>
      </div>
      <div class="rounded-xl bg-paper px-3 py-2">
        <dt class="text-sm text-muted">الفرع</dt>
        <dd class="mt-1 font-medium">{{ detail.store_name || '—' }}</dd>
      </div>
      <div class="rounded-xl bg-paper px-3 py-2">
        <dt class="text-sm text-muted">التاريخ</dt>
        <dd class="mt-1 font-medium">{{ arabicDate(detail.sold_at) }}</dd>
      </div>
      <div class="rounded-xl bg-paper px-3 py-2">
        <dt class="text-sm text-muted">الإيراد / التكلفة / الربح</dt>
        <dd class="mt-1 font-medium">{{ money(detail.total_revenue) }} · {{ money(detail.total_cogs) }} · {{ money(detail.gross_profit) }}</dd>
      </div>
    </dl>
    <table class="ledger">
      <thead>
        <tr>
          <th>الاسم</th>
          <th>الرمز</th>
          <th>الكمية</th>
          <th>سعر البيع</th>
          <th>التكلفة</th>
          <th>الربح</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(line, index) in detail.lines" :key="index">
          <td class="clip" :title="line.name">{{ line.name }}</td>
          <td class="clip">{{ line.sku }}</td>
          <td class="num">{{ qty(line.quantity) }} {{ line.unit }}</td>
          <td class="num">{{ money(line.unit_price) }}</td>
          <td class="num">{{ money(line.unit_cost) }}</td>
          <td class="num">{{ money(line.gross_profit) }}</td>
        </tr>
      </tbody>
    </table>
  </Modal>
  <Modal v-if="open" title="تسجيل بيع" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <label>الفرع
      <select v-model.number="form.store_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
        <option v-for="store in session.stores" :key="store.id" :value="store.id">{{ store.name }}</option>
      </select>
    </label>
    <label class="mt-3 block">الزبون<input v-model="form.customer_name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    <label class="mt-3 block">التاريخ<input v-model="form.sold_at" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    <ScanBox class="mt-3" @code="applyScan" />
    <label class="mt-3 block">بحث الصنف
      <input v-model="itemQuery" class="mt-1 w-full rounded-lg border border-line px-3 py-2" placeholder="اسم، رمز، لون، مقاس" />
    </label>
    <div v-for="(line, index) in form.lines" :key="index" class="mt-3 grid gap-2 md:grid-cols-3">
      <select v-model.number="line.product_id" class="rounded-lg border border-line px-3 py-2">
        <option :value="0" disabled>صنف</option>
        <option v-for="item in productChoices" :key="item.id" :value="item.id">{{ productLabel(item) }}</option>
      </select>
      <input v-model="line.quantity" class="rounded-lg border border-line px-3 py-2" placeholder="الكمية" />
      <input v-model="line.unit_price" class="rounded-lg border border-line px-3 py-2" placeholder="سعر البيع" />
    </div>
    <button class="mt-3 text-forest" type="button" @click="form.lines.push({ product_id: 0, quantity: '1', unit_price: '0' })">سطر إضافي</button>
    <button class="mt-4 block rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
