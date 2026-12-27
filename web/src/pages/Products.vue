<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import { get, patch, post } from '@/lib/api'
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
const rows = ref<Product[]>([])
const search = ref('')
const error = ref('')
const open = ref(false)
const editing = ref<Product | null>(null)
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

async function load() {
  rows.value = await get<Product[]>(`/api/products?search=${encodeURIComponent(search.value)}`)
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
  <table class="ledger">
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
      <tr v-for="row in rows" :key="row.id" class="cursor-pointer" @dblclick="session.can('products.write') && start(row)">
        <td class="font-semibold">{{ productLabel(row) }}</td>
        <td>{{ row.brand || '—' }}</td>
        <td>{{ row.color || '—' }}</td>
        <td>{{ row.size || '—' }}</td>
        <td>{{ row.sku }}</td>
        <td>{{ row.barcode }}</td>
        <td>{{ row.unit }}</td>
        <td>{{ row.category || '—' }}</td>
        <td class="num">{{ qty(row.on_hand) }}</td>
        <td class="num">{{ money(row.avg_cost) }}</td>
        <td class="num">{{ money(row.stock_value) }}</td>
        <td class="num">{{ money(row.selling_price) }}</td>
        <td><span class="mark" :class="`mark-${row.status}`">{{ STATUS[row.status] }}</span></td>
      </tr>
    </tbody>
  </table>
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
