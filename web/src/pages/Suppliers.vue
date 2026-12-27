<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import RecordModal from '@/components/RecordModal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { get, patch, post, query, type Page } from '@/lib/api'
import { useSession } from '@/stores/session'

type Supplier = {
  id: number
  name: string
  contact_name: string
  phone: string
  email: string
  address: string
  notes: string
  active: boolean
}

const session = useSession()
const open = ref(false)
const editing = ref<Supplier | null>(null)
const viewed = ref<Supplier | null>(null)
const error = ref('')
const form = reactive({
  name: '',
  contact_name: '',
  phone: '',
  email: '',
  address: '',
  notes: '',
  active: true,
})

const { items, hasMore, busy, loading, pageSize, total, reload, loadMore } = useRemoteList((page, pageSize) =>
  get<Page<Supplier>>(`/api/suppliers${query({ page, page_size: pageSize })}`),
)

async function load() {
  await reload()
}

function start(row?: Supplier) {
  editing.value = row ?? null
  Object.assign(form, {
    name: row?.name ?? '',
    contact_name: row?.contact_name ?? '',
    phone: row?.phone ?? '',
    email: row?.email ?? '',
    address: row?.address ?? '',
    notes: row?.notes ?? '',
    active: row?.active ?? true,
  })
  error.value = ''
  open.value = true
}

async function save() {
  try {
    if (editing.value) await patch(`/api/suppliers/${editing.value.id}`, form)
    else await post('/api/suppliers', form)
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
    { label: 'المورد', value: row.name },
    { label: 'جهة الاتصال', value: row.contact_name || '—' },
    { label: 'الهاتف', value: row.phone || '—' },
    { label: 'البريد', value: row.email || '—' },
    { label: 'العنوان', value: row.address || '—' },
    { label: 'ملاحظات', value: row.notes || '—' },
    { label: 'الحالة', value: row.active ? 'نشط' : 'متوقف' },
  ]
})
</script>

<template>
  <PageHeader title="الموردون" lede="أسعارهم في قائمة الأسعار، وتكلفة المخزون تُقفل عند استلام البضاعة." />
  <button v-if="session.can('suppliers.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="start()">
    مورد جديد
  </button>
  <TableSkeleton v-if="loading" :columns="5" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>المورد</th>
        <th>جهة الاتصال</th>
        <th>الهاتف</th>
        <th>البريد</th>
        <th>الحالة</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in items" :key="row.id" class="cursor-pointer" @click="viewed = row">
        <td class="clip font-semibold" :title="row.name">{{ row.name }}</td>
        <td class="clip">{{ row.contact_name || '—' }}</td>
        <td>{{ row.phone || '—' }}</td>
        <td class="clip">{{ row.email || '—' }}</td>
        <td>
          <span class="mark" :class="row.active ? 'mark-ok' : 'mark-inactive'">{{ row.active ? 'نشط' : 'متوقف' }}</span>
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
  <RecordModal v-if="viewed" :title="viewed.name" :fields="viewedFields" @close="viewed = null">
    <button
      v-if="session.can('suppliers.write')"
      class="rounded-full bg-forest px-4 py-2 text-[#f6f1e7]"
      type="button"
      @click="start(viewed); viewed = null"
    >
      تعديل
    </button>
  </RecordModal>
  <Modal v-if="open" :title="editing ? 'تعديل مورد' : 'مورد جديد'" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <div class="grid gap-3 md:grid-cols-2">
      <label>الاسم<input v-model="form.name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>جهة الاتصال<input v-model="form.contact_name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الهاتف<input v-model="form.phone" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>البريد<input v-model="form.email" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label class="md:col-span-2">العنوان<input v-model="form.address" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label v-if="editing" class="flex items-center gap-2"><input v-model="form.active" type="checkbox" /> نشط</label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
