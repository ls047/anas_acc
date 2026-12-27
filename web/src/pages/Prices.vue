<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import { get, post } from '@/lib/api'
import { arabicDate, money, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Cell = { cost: string | null; cheapest: boolean }
type Data = {
  matrix: { suppliers: { id: number; name: string }[]; rows: { id: number; name: string; cells: Cell[] }[] }
  recent: { effective_from: string; supplier_name: string; product_name: string; unit_cost: string }[]
}

const session = useSession()
const data = ref<Data | null>(null)
const products = ref<{ id: number; name: string }[]>([])
const suppliers = ref<{ id: number; name: string }[]>([])
const open = ref(false)
const error = ref('')
const form = reactive({ supplier_id: 0, product_id: 0, unit_cost: '', effective_from: today() })

async function load() {
  data.value = await get<Data>('/api/prices')
  products.value = await get<{ id: number; name: string }[]>('/api/products?active_only=true')
  suppliers.value = await get<{ id: number; name: string }[]>('/api/suppliers?active_only=true')
}

async function save() {
  try {
    await post('/api/prices', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader
    title="قائمة الأسعار"
    lede="هذه عروض الموردين. الخانة المميزة هي الأقل عندما يسعّر أكثر من مورد الصنف نفسه."
  />
  <button v-if="session.can('prices.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    تسجيل سعر
  </button>
  <table v-if="data" class="ledger">
    <thead>
      <tr>
        <th>الصنف</th>
        <th v-for="supplier in data.matrix.suppliers" :key="supplier.id">{{ supplier.name }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in data.matrix.rows" :key="row.id">
        <td class="font-semibold">{{ row.name }}</td>
        <td v-for="(cell, index) in row.cells" :key="index" class="num" :class="cell.cheapest ? 'bg-[#e7f4ec] text-ok' : ''">
          {{ cell.cost ? money(cell.cost) + (cell.cheapest ? '  الأقل' : '') : '—' }}
        </td>
      </tr>
    </tbody>
  </table>
  <section v-if="data" class="mt-6 rounded-xl border border-line bg-card p-4">
    <h2 class="mb-3 font-semibold">آخر التغييرات</h2>
    <table class="ledger">
      <thead>
        <tr>
          <th>التاريخ</th>
          <th>المورد</th>
          <th>الصنف</th>
          <th>التكلفة</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, index) in data.recent" :key="index">
          <td>{{ arabicDate(row.effective_from) }}</td>
          <td>{{ row.supplier_name }}</td>
          <td>{{ row.product_name }}</td>
          <td class="num">{{ money(row.unit_cost) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
  <Modal v-if="open" title="تسجيل سعر" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <div class="grid gap-3">
      <label>المورد
        <select v-model.number="form.supplier_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option :value="0" disabled>اختر</option>
          <option v-for="item in suppliers" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select>
      </label>
      <label>الصنف
        <select v-model.number="form.product_id" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option :value="0" disabled>اختر</option>
          <option v-for="item in products" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select>
      </label>
      <label>التكلفة<input v-model="form.unit_cost" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>تاريخ السريان<input v-model="form.effective_from" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
