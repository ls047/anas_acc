<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import ScanBox from '@/components/ScanBox.vue'
import { get, post } from '@/lib/api'
import { arabicDate, money, productLabel, qty, STATUS, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Product = {
  sku: string
  name: string
  brand?: string
  size?: string
  color?: string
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
const products = ref<Product[]>([])
const history = ref<Adjustment[]>([])
const reasons = ref<string[]>([])
const open = ref(false)
const error = ref('')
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

async function load() {
  const stock = await get<{ products: Product[]; adjustments: Adjustment[] }>('/api/stock')
  products.value = stock.products
  history.value = stock.adjustments
  catalog.value = await get<{ id: number; name: string; color?: string; size?: string }[]>('/api/products?active_only=true')
  const meta = await get<{ adjustment_reasons: string[] }>('/api/meta')
  reasons.value = meta.adjustment_reasons
  form.store_id = session.currentStore?.id ?? 0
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
</script>

<template>
  <PageHeader title="المخزون" lede="استخدم التسوية للتالف أو الجرد أو المرتجع أو الرصيد الافتتاحي. الكمية الموجبة تضيف، والسالبة تنقص." />
  <button v-if="session.can('stock.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    تسوية
  </button>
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
      <tr v-for="(row, index) in products" :key="index">
        <td>{{ row.store_name || '—' }}</td>
        <td class="font-semibold">{{ productLabel(row) }}</td>
        <td>{{ row.sku }}</td>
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
  <section class="mt-6 rounded-xl border border-line bg-card p-4">
    <h2 class="mb-3 font-semibold">آخر التسويات</h2>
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
        <tr v-for="(row, index) in history" :key="index">
          <td>{{ arabicDate(row.adjusted_at) }}</td>
          <td>{{ row.name }}</td>
          <td>{{ row.reason }}{{ row.notes ? ` — ${row.notes}` : '' }}</td>
          <td class="num">{{ qty(row.quantity_change) }}</td>
          <td>{{ row.unit }}</td>
          <td class="num">{{ money(row.value_change) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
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
