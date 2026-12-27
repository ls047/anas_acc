<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import ScanBox from '@/components/ScanBox.vue'
import { get, post } from '@/lib/api'
import { arabicDate, productLabel, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Transfer = {
  id: number
  reference: string
  transferred_at: string
  from_name: string
  to_name: string
  line_count: number
}

const session = useSession()
const rows = ref<Transfer[]>([])
const products = ref<{ id: number; name: string; color?: string; size?: string }[]>([])
const open = ref(false)
const error = ref('')
const form = reactive({
  from_store_id: 0,
  to_store_id: 0,
  transferred_at: today(),
  notes: '',
  lines: [{ product_id: 0, quantity: '1' }],
})

async function load() {
  rows.value = await get<Transfer[]>('/api/transfers')
  products.value = await get<{ id: number; name: string; color?: string; size?: string }[]>(
    '/api/products?active_only=true',
  )
  form.from_store_id = session.currentStore?.id ?? session.stores[0]?.id ?? 0
  form.to_store_id = session.stores.find((item) => item.id !== form.from_store_id)?.id ?? 0
}

async function applyScan(code: string) {
  try {
    const item = await get<{ id: number }>(`/api/scan?code=${encodeURIComponent(code)}`)
    const existing = form.lines.find((line) => line.product_id === item.id)
    if (existing) existing.quantity = String(Number(existing.quantity || 0) + 1)
    else {
      const blank = form.lines.find((line) => line.product_id === 0)
      const next = { product_id: item.id, quantity: '1' }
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
    await post('/api/transfers', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="التحويلات" lede="ينتقل المخزون بين المستودع والفروع بتكلفة متوسط المصدر. الربح لا يُحتسب عند التحويل." />
  <button
    v-if="session.can('stock.transfer')"
    class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]"
    type="button"
    @click="open = true"
  >
    تحويل
  </button>
  <table class="ledger">
    <thead>
      <tr>
        <th>المرجع</th>
        <th>التاريخ</th>
        <th>من</th>
        <th>إلى</th>
        <th>عدد الأسطر</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in rows" :key="row.id">
        <td class="font-semibold">{{ row.reference }}</td>
        <td>{{ arabicDate(row.transferred_at) }}</td>
        <td>{{ row.from_name }}</td>
        <td>{{ row.to_name }}</td>
        <td class="num">{{ row.line_count }}</td>
      </tr>
    </tbody>
  </table>
  <Modal v-if="open" title="تحويل مخزون" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <label>من
      <select v-model.number="form.from_store_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
        <option v-for="store in session.stores" :key="store.id" :value="store.id">{{ store.name }}</option>
      </select>
    </label>
    <label class="mt-3 block">إلى
      <select v-model.number="form.to_store_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
        <option v-for="store in session.stores" :key="store.id" :value="store.id">{{ store.name }}</option>
      </select>
    </label>
    <label class="mt-3 block">التاريخ<input v-model="form.transferred_at" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    <ScanBox class="mt-3" @code="applyScan" />
    <div v-for="(line, index) in form.lines" :key="index" class="mt-3 grid gap-2 md:grid-cols-2">
      <select v-model.number="line.product_id" class="rounded-lg border border-line px-3 py-2">
        <option :value="0" disabled>صنف</option>
        <option v-for="item in products" :key="item.id" :value="item.id">{{ productLabel(item) }}</option>
      </select>
      <input v-model="line.quantity" class="rounded-lg border border-line px-3 py-2" placeholder="الكمية" />
    </div>
    <button class="mt-3 text-forest" type="button" @click="form.lines.push({ product_id: 0, quantity: '1' })">سطر إضافي</button>
    <button class="mt-4 block rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
