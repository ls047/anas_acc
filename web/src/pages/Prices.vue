<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import RecordModal from '@/components/RecordModal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { get, getItems, post, query, type Page } from '@/lib/api'
import { arabicDate, money, productLabel, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Cell = { cost: string | null; cheapest: boolean }
type MatrixRow = { id: number; name: string; sku?: string; color?: string; size?: string; label?: string; cells: Cell[] }
type Recent = { effective_from: string; supplier_name: string; product_name: string; unit_cost: string }

const session = useSession()
const matrixSuppliers = ref<{ id: number; name: string }[]>([])
const products = ref<{ id: number; name: string; color?: string; size?: string }[]>([])
const suppliers = ref<{ id: number; name: string }[]>([])
const open = ref(false)
const error = ref('')
const viewed = ref<MatrixRow | null>(null)
const form = reactive({ supplier_id: 0, product_id: 0, unit_cost: '', effective_from: today() })

const { items, hasMore, busy, loading, pageSize, total, reload, loadMore } = useRemoteList(async (page, pageSize) => {
  const result = await get<Page<MatrixRow> & { suppliers: { id: number; name: string }[] }>(
    `/api/prices${query({ page, page_size: pageSize })}`,
  )
    matrixSuppliers.value = result.suppliers ?? []
  return result
})
const {
  items: recentItems,
  hasMore: recentHasMore,
  busy: recentBusy,
  pageSize: recentPageSize,
  total: recentTotal,
  reload: reloadRecent,
  loadMore: loadMoreRecent,
} = useRemoteList((page, pageSize) =>
  get<Page<Recent>>(`/api/prices${query({ part: 'recent', page, page_size: pageSize })}`),
)

async function load() {
  await Promise.all([reload(), reloadRecent()])
  products.value = await getItems<{ id: number; name: string }>(`/api/products${query({ active_only: true, lookup: true })}`)
  suppliers.value = await getItems<{ id: number; name: string }>(
    `/api/suppliers${query({ active_only: true, lookup: true })}`,
  )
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

const viewedFields = computed(() => {
  const row = viewed.value
  const suppliersList = matrixSuppliers.value
  if (!row) return []
  return [
    { label: 'الصنف', value: productLabel(row) },
    ...row.cells.map((cell, index) => ({
      label: suppliersList[index]?.name || `مورد ${index + 1}`,
      value: cell.cost ? money(cell.cost) + (cell.cheapest ? ' · الأقل' : '') : '—',
    })),
  ]
})
</script>

<template>
  <PageHeader
    title="قائمة الأسعار"
    lede="هذه عروض الموردين. الخانة المميزة هي الأقل عندما يسعّر أكثر من مورد الصنف نفسه."
  />
  <button v-if="session.can('prices.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    تسجيل سعر
  </button>
  <TableSkeleton v-if="loading" :columns="6" />
  <div v-else class="ledger-scroll">
    <table class="ledger ledger-matrix">
      <thead>
        <tr>
          <th class="clip">الصنف</th>
          <th v-for="supplier in matrixSuppliers" :key="supplier.id" class="clip" :title="supplier.name">{{ supplier.name }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in items" :key="row.id" class="cursor-pointer" @click="viewed = row">
          <td class="clip font-semibold" :title="productLabel(row)">{{ productLabel(row) }}</td>
          <td v-for="(cell, index) in row.cells" :key="index" class="num" :class="cell.cheapest ? 'bg-[#e7f4ec] text-ok' : ''">
            {{ cell.cost ? money(cell.cost) + (cell.cheapest ? '  الأقل' : '') : '—' }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <InfiniteLoader
    v-if="!loading"
    :has-more="hasMore"
    :busy="busy"
    :shown="items.length"
    :total="total"
    @more="loadMore"
  />
  <section class="mt-6 rounded-xl border border-line bg-card p-4">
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
        <tr v-for="(row, index) in recentItems" :key="index">
          <td>{{ arabicDate(row.effective_from) }}</td>
          <td class="clip" :title="row.supplier_name">{{ row.supplier_name }}</td>
          <td class="clip" :title="row.product_name">{{ row.product_name }}</td>
          <td class="num">{{ money(row.unit_cost) }}</td>
        </tr>
      </tbody>
    </table>
    <InfiniteLoader
      :has-more="recentHasMore"
      :busy="recentBusy"
      :shown="recentItems.length"
      :total="recentTotal"
      @more="loadMoreRecent"
    />
  </section>
  <RecordModal v-if="viewed" :title="productLabel(viewed)" :fields="viewedFields" @close="viewed = null" />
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
          <option v-for="item in products" :key="item.id" :value="item.id">{{ productLabel(item) }}</option>
        </select>
      </label>
      <label>التكلفة<input v-model="form.unit_cost" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>تاريخ السريان<input v-model="form.effective_from" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
