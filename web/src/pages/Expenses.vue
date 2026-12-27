<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { del, get, post, query, type Page } from '@/lib/api'
import { arabicDate, money, today } from '@/lib/format'
import { useSession } from '@/stores/session'

type Expense = { id: number; spent_at: string; category: string; notes: string; amount: string }

const session = useSession()
const categories = ref<string[]>([])
const open = ref(false)
const error = ref('')
const form = reactive({ spent_at: today(), category: '', amount: '', notes: '' })

const { items, hasMore, busy, loading, pageSize, total, reload, loadMore } = useRemoteList((page, pageSize) =>
  get<Page<Expense>>(`/api/expenses${query({ page, page_size: pageSize })}`),
)

async function load() {
  await reload()
  const meta = await get<{ expense_categories: string[] }>('/api/meta')
  categories.value = meta.expense_categories
}

async function save() {
  try {
    await post('/api/expenses', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

async function remove(id: number) {
  if (!confirm('حذف هذا المصروف؟')) return
  await del(`/api/expenses/${id}`)
  await load()
}

onMounted(load)
</script>

<template>
  <PageHeader title="المصروفات" lede="الإيجار والأجور والنقل وما شابه. تُنقص صافي الربح في تاريخها، وليست مخزونًا." />
  <button v-if="session.can('expenses.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="open = true">
    مصروف جديد
  </button>
  <TableSkeleton v-if="loading" :columns="5" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>التاريخ</th>
        <th>الفئة</th>
        <th>الملاحظات</th>
        <th>المبلغ</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in items" :key="row.id">
        <td>{{ arabicDate(row.spent_at) }}</td>
        <td>{{ row.category }}</td>
        <td class="clip" :title="row.notes">{{ row.notes || '—' }}</td>
        <td class="num">{{ money(row.amount) }}</td>
        <td>
          <button v-if="session.can('expenses.write')" class="text-bad" type="button" @click="remove(row.id)">حذف</button>
        </td>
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
  <Modal v-if="open" title="مصروف جديد" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <div class="grid gap-3">
      <label>التاريخ<input v-model="form.spent_at" type="date" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الفئة
        <select v-model="form.category" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option value="" disabled>اختر</option>
          <option v-for="item in categories" :key="item" :value="item">{{ item }}</option>
        </select>
      </label>
      <label>المبلغ<input v-model="form.amount" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>ملاحظات<input v-model="form.notes" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
