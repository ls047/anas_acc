<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import ScanBox from '@/components/ScanBox.vue'
import { get, post } from '@/lib/api'
import { arabicDate, money, productLabel, qty, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Sale = {
  id: number
  reference: string
  sold_at: string
  customer_name: string
  store_name?: string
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
const rows = ref<Sale[]>([])
const products = ref<{ id: number; name: string; selling_price: string; color?: string; size?: string }[]>([])
const open = ref(false)
const detail = ref<Detail | null>(null)
const error = ref('')
const form = reactive({
  store_id: 0,
  customer_name: 'زبون عابر',
  sold_at: today(),
  notes: '',
  lines: [{ product_id: 0, quantity: '1', unit_price: '0' }],
})

async function load() {
  rows.value = await get<Sale[]>('/api/sales')
  products.value = await get<{ id: number; name: string; selling_price: string; color?: string; size?: string }[]>(
    '/api/products?active_only=true',
  )
  form.store_id = session.currentStore?.id ?? 0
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

onMounted(load)
</script>

<template>
  <PageHeader title="المبيعات" lede="كل فاتورة تحفظ الإيراد والتكلفة التي خرجت من الرف، فيبقى هامشها مع السند." />
  <button v-if="session.can('sales.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    تسجيل بيع
  </button>
  <table class="ledger">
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
      <tr v-for="row in rows" :key="row.id" class="cursor-pointer" @dblclick="show(row.id)">
        <td class="font-semibold">{{ row.reference }}</td>
        <td>{{ arabicDate(row.sold_at) }}</td>
        <td>{{ row.store_name || '—' }}</td>
        <td>{{ row.customer_name }}</td>
        <td class="num">{{ money(row.total_revenue) }}</td>
        <td class="num">{{ money(row.total_cogs) }}</td>
        <td class="num">{{ money(row.gross_profit) }}</td>
      </tr>
    </tbody>
  </table>
  <Modal v-if="detail" :title="detail.reference" @close="detail = null">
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
          <td>{{ line.name }}</td>
          <td>{{ line.sku }}</td>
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
    <div v-for="(line, index) in form.lines" :key="index" class="mt-3 grid gap-2 md:grid-cols-3">
      <select v-model.number="line.product_id" class="rounded-lg border border-line px-3 py-2">
        <option :value="0" disabled>صنف</option>
        <option v-for="item in products" :key="item.id" :value="item.id">{{ productLabel(item) }}</option>
      </select>
      <input v-model="line.quantity" class="rounded-lg border border-line px-3 py-2" placeholder="الكمية" />
      <input v-model="line.unit_price" class="rounded-lg border border-line px-3 py-2" placeholder="سعر البيع" />
    </div>
    <button class="mt-3 text-forest" type="button" @click="form.lines.push({ product_id: 0, quantity: '1', unit_price: '0' })">سطر إضافي</button>
    <button class="mt-4 block rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
