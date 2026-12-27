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

type Purchase = { id: number; reference: string; purchased_at: string; supplier_name: string; store_name?: string; line_count: number; total_cost: string }
type Detail = Purchase & { lines: { name: string; sku: string; quantity: string; unit: string; unit_cost: string; line_total: string }[] }

const session = useSession()
const suppliers = ref<{ id: number; name: string }[]>([])
const products = ref<{ id: number; name: string; sku: string; color?: string; size?: string }[]>([])
const open = ref(false)
const detail = ref<Detail | null>(null)
const error = ref('')
const itemQuery = ref('')
const filters = ref({
  q: '',
  store: '',
  supplier: '',
  from: '',
  to: '',
  minAmount: '',
  maxAmount: '',
  minLines: '',
})
const form = reactive({
  supplier_id: 0,
  store_id: 0,
  purchased_at: today(),
  notes: '',
  lines: [{ product_id: 0, quantity: '1', unit_cost: '0' }],
})

const { items, hasMore, busy, loading, pageSize, total, facets, reload, loadMore } = useRemoteList((page, pageSize) =>
  get<Page<Purchase>>(
    `/api/purchases${query({
      q: filters.value.q,
      store: filters.value.store,
      supplier: filters.value.supplier,
      start: filters.value.from,
      end: filters.value.to,
      min_amount: filters.value.minAmount,
      max_amount: filters.value.maxAmount,
      min_lines: filters.value.minLines,
      page,
      page_size: pageSize,
    })}`,
  ),
)

async function loadForm() {
  suppliers.value = await getItems<{ id: number; name: string }>(
    `/api/suppliers${query({ active_only: true, lookup: true })}`,
  )
  products.value = await getItems<{ id: number; name: string; sku: string; color?: string; size?: string }>(
    `/api/products${query({ active_only: true, lookup: true })}`,
  )
  form.store_id = session.currentStore?.id ?? 0
}

async function load() {
  await Promise.all([reload(), loadForm()])
}

async function show(id: number) {
  detail.value = await get<Detail>(`/api/purchases/${id}`)
}

type Scanned = { id: number; avg_cost: string }

async function applyScan(code: string) {
  try {
    const item = await get<Scanned>(`/api/scan?code=${encodeURIComponent(code)}`)
    const existing = form.lines.find((line) => line.product_id === item.id)
    if (existing) {
      existing.quantity = String(Number(existing.quantity || 0) + 1)
    } else {
      const blank = form.lines.find((line) => line.product_id === 0)
      const next = { product_id: item.id, quantity: '1', unit_cost: item.avg_cost || '0' }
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
    await post('/api/purchases', form)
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
  { key: 'q', label: 'بحث', type: 'text', placeholder: 'مرجع، مورد، فرع' },
  {
    key: 'store',
    label: 'الفرع',
    type: 'select',
    options: (facets.value.stores ?? []).map((value) => ({ value, label: value })),
  },
  {
    key: 'supplier',
    label: 'المورد',
    type: 'select',
    options: (facets.value.suppliers ?? []).map((value) => ({ value, label: value })),
  },
  { key: 'from', label: 'من تاريخ', type: 'date' },
  { key: 'to', label: 'إلى تاريخ', type: 'date' },
  { key: 'minAmount', label: 'أدنى تكلفة', type: 'number', placeholder: '0' },
  { key: 'maxAmount', label: 'أعلى تكلفة', type: 'number' },
  { key: 'minLines', label: 'أدنى عدد أسطر', type: 'number' },
])
</script>

<template>
  <PageHeader title="المشتريات" lede="الشراء يضيف الكمية والتكلفة إلى المخزون. لا يُعد مصروفًا إلا عندما تُباع البضاعة." />
  <button v-if="session.can('purchases.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    استلام بضاعة
  </button>
  <TableFilterBar v-model="filters" :fields="filterFields" :shown="items.length" :total="total" />
  <TableSkeleton v-if="loading" :columns="6" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>المرجع</th>
        <th>التاريخ</th>
        <th>الفرع</th>
        <th>المورد</th>
        <th>عدد الأسطر</th>
        <th>إجمالي التكلفة</th>
      </tr>
    </thead>
    <tbody>
      <tr v-if="!items.length">
        <td colspan="6" class="py-8 text-center text-muted">لا توجد فواتير تطابق التصفية.</td>
      </tr>
      <tr v-for="row in items" :key="row.id" class="cursor-pointer" @click="show(row.id)">
        <td class="clip font-semibold" :title="row.reference">{{ row.reference }}</td>
        <td>{{ arabicDate(row.purchased_at) }}</td>
        <td class="clip">{{ row.store_name || '—' }}</td>
        <td class="clip" :title="row.supplier_name">{{ row.supplier_name }}</td>
        <td class="num">{{ row.line_count }}</td>
        <td class="num">{{ money(row.total_cost) }}</td>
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
    <p class="mb-3 text-muted">{{ detail.supplier_name }} · {{ arabicDate(detail.purchased_at) }}</p>
    <table class="ledger">
      <thead>
        <tr>
          <th>الاسم</th>
          <th>الرمز</th>
          <th>الكمية</th>
          <th>الوحدة</th>
          <th>تكلفة الوحدة</th>
          <th>الإجمالي</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(line, index) in detail.lines" :key="index">
          <td class="clip" :title="line.name">{{ line.name }}</td>
          <td class="clip">{{ line.sku }}</td>
          <td class="num">{{ qty(line.quantity) }}</td>
          <td>{{ line.unit }}</td>
          <td class="num">{{ money(line.unit_cost) }}</td>
          <td class="num">{{ money(line.line_total) }}</td>
        </tr>
      </tbody>
    </table>
  </Modal>
  <Modal v-if="open" title="استلام بضاعة" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <label>الفرع
      <select v-model.number="form.store_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
        <option v-for="store in session.stores" :key="store.id" :value="store.id">{{ store.name }}</option>
      </select>
    </label>
    <label class="mt-3 block">المورد
      <select v-model.number="form.supplier_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
        <option :value="0" disabled>اختر</option>
        <option v-for="item in suppliers" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
    </label>
    <label class="mt-3 block">التاريخ<input v-model="form.purchased_at" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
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
      <input v-model="line.unit_cost" class="rounded-lg border border-line px-3 py-2" placeholder="تكلفة الوحدة" />
    </div>
    <button class="mt-3 text-forest" type="button" @click="form.lines.push({ product_id: 0, quantity: '1', unit_cost: '0' })">سطر إضافي</button>
    <button class="mt-4 block rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
