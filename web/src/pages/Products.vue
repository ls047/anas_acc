<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import RecordModal from '@/components/RecordModal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { get, patch, post, query, type Page } from '@/lib/api'
import { money, productLabel, qty, STATUS } from '@/lib/format'
import { useSession } from '@/stores/session'

type Product = {
  id: number
  sku: string
  barcode: string
  name: string
  unit: string
  category: string
  reorder_level: string
  selling_price: string
  on_hand: string
  avg_cost: string
  stock_value: string
  status: string
  active: boolean
  brand: string
  gender: string
  season: string
  size: string
  color: string
}

const session = useSession()
const search = ref('')
const error = ref('')
const open = ref(false)
const editing = ref<Product | null>(null)
const viewed = ref<Product | null>(null)
const form = reactive({
  sku: '',
  barcode: '',
  name: '',
  unit: 'زوج',
  category: 'أحذية',
  brand: '',
  gender: '',
  season: '',
  size: '',
  color: '',
  reorder_level: '0',
  selling_price: '0',
  active: true,
})

const { items, hasMore, busy, loading, pageSize, total, error: listError, reload, loadMore } = useRemoteList((page, pageSize) =>
  get<Page<Product>>(`/api/products${query({ search: search.value, page, page_size: pageSize })}`),
)

async function load() {
  await reload()
}

function start(row?: Product) {
  editing.value = row ?? null
  form.sku = row?.sku ?? ''
  form.barcode = row?.barcode ?? row?.sku ?? ''
  form.name = row?.name ?? ''
  form.unit = row?.unit ?? 'زوج'
  form.category = row?.category ?? 'أحذية'
  form.brand = row?.brand ?? ''
  form.gender = row?.gender ?? ''
  form.season = row?.season ?? ''
  form.size = row?.size ?? ''
  form.color = row?.color ?? ''
  form.reorder_level = row?.reorder_level ?? '0'
  form.selling_price = row?.selling_price ?? '0'
  form.active = row?.active ?? true
  error.value = ''
  open.value = true
}

async function save() {
  try {
    if (editing.value) await patch(`/api/products/${editing.value.id}`, form)
    else await post('/api/products', form)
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
    { label: 'الاسم', value: row.name },
    { label: 'الماركة', value: row.brand || '—' },
    { label: 'اللون', value: row.color || '—' },
    { label: 'المقاس', value: row.size || '—' },
    { label: 'الرمز', value: row.sku },
    { label: 'الباركود', value: row.barcode },
    { label: 'الوحدة', value: row.unit },
    { label: 'الفئة', value: row.category || '—' },
    { label: 'الجنس', value: row.gender || '—' },
    { label: 'الموسم', value: row.season || '—' },
    { label: 'الكمية', value: qty(row.on_hand) },
    { label: 'حد الطلب', value: qty(row.reorder_level) },
    { label: 'متوسط التكلفة', value: money(row.avg_cost) },
    { label: 'قيمة المخزون', value: money(row.stock_value) },
    { label: 'سعر البيع', value: money(row.selling_price) },
    { label: 'الحالة', value: STATUS[row.status] || row.status },
  ]
})
</script>

<template>
  <PageHeader title="الأصناف" lede="سعر البيع هو الافتراضي في الفاتورة. تكلفة الرف تأتي من المشتريات." />
  <div class="mb-3 flex flex-wrap gap-2">
    <input v-model="search" class="min-w-64 flex-1 rounded-lg border border-line bg-white px-3 py-2" placeholder="ابحث بالاسم أو الرمز أو الفئة" @keyup.enter="load" />
    <button class="rounded-full border border-forest px-4 py-2" type="button" @click="load">بحث</button>
    <button v-if="session.can('products.write')" class="rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="start()">
      صنف جديد
    </button>
  </div>
  <p v-if="listError" class="mb-3 text-bad">{{ listError }}</p>
  <TableSkeleton v-if="loading" :columns="13" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>الاسم</th>
        <th>الماركة</th>
        <th>اللون</th>
        <th>المقاس</th>
        <th>الرمز</th>
        <th>الباركود</th>
        <th>الوحدة</th>
        <th>الفئة</th>
        <th>الكمية</th>
        <th>متوسط التكلفة</th>
        <th>قيمة المخزون</th>
        <th>سعر البيع</th>
        <th>الحالة</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in items" :key="row.id" class="cursor-pointer" @click="viewed = row">
        <td class="clip font-semibold" :title="productLabel(row)">{{ productLabel(row) }}</td>
        <td class="clip" :title="row.brand">{{ row.brand || '—' }}</td>
        <td>{{ row.color || '—' }}</td>
        <td>{{ row.size || '—' }}</td>
        <td class="clip" :title="row.sku">{{ row.sku }}</td>
        <td class="clip" :title="row.barcode">{{ row.barcode }}</td>
        <td>{{ row.unit }}</td>
        <td>{{ row.category || '—' }}</td>
        <td class="num">{{ qty(row.on_hand) }}</td>
        <td class="num">{{ money(row.avg_cost) }}</td>
        <td class="num">{{ money(row.stock_value) }}</td>
        <td class="num">{{ money(row.selling_price) }}</td>
        <td><span class="mark" :class="`mark-${row.status || 'ok'}`">{{ STATUS[row.status] || row.status || '—' }}</span></td>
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
  <RecordModal v-if="viewed" :title="viewed.name" :fields="viewedFields" @close="viewed = null">
    <button
      v-if="session.can('products.write')"
      class="rounded-full bg-forest px-4 py-2 text-[#f6f1e7]"
      type="button"
      @click="start(viewed); viewed = null"
    >
      تعديل
    </button>
  </RecordModal>
  <Modal v-if="open" :title="editing ? 'تعديل صنف' : 'صنف جديد'" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <div class="grid gap-3 md:grid-cols-2">
      <label>الاسم<input v-model="form.name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الرمز<input v-model="form.sku" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الباركود / QR<input v-model="form.barcode" class="mt-1 w-full rounded-lg border border-line px-3 py-2" placeholder="إن ترك فارغًا يُستخدم الرمز" /></label>
      <label>الوحدة<input v-model="form.unit" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الفئة<input v-model="form.category" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الماركة<input v-model="form.brand" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الجنس<input v-model="form.gender" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الموسم<input v-model="form.season" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>اللون<input v-model="form.color" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>المقاس<input v-model="form.size" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>حد الطلب<input v-model="form.reorder_level" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>سعر البيع<input v-model="form.selling_price" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label v-if="editing" class="flex items-center gap-2"><input v-model="form.active" type="checkbox" /> نشط</label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
