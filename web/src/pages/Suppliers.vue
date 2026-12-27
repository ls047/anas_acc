<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import { get, patch, post } from '@/lib/api'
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
const rows = ref<Supplier[]>([])
const open = ref(false)
const editing = ref<Supplier | null>(null)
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

async function load() {
  rows.value = await get<Supplier[]>('/api/suppliers')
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
</script>

<template>
  <PageHeader title="الموردون" lede="أسعارهم في قائمة الأسعار، وتكلفة المخزون تُقفل عند استلام البضاعة." />
  <button v-if="session.can('suppliers.write')" class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="start()">
    مورد جديد
  </button>
  <table class="ledger">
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
      <tr v-for="row in rows" :key="row.id" class="cursor-pointer" @dblclick="session.can('suppliers.write') && start(row)">
        <td class="font-semibold">{{ row.name }}</td>
        <td>{{ row.contact_name || '—' }}</td>
        <td>{{ row.phone || '—' }}</td>
        <td>{{ row.email || '—' }}</td>
        <td>
          <span class="mark" :class="row.active ? 'mark-ok' : 'mark-inactive'">{{ row.active ? 'نشط' : 'متوقف' }}</span>
        </td>
      </tr>
    </tbody>
  </table>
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
