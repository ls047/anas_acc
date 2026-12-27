<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useInfinitePage } from '@/composables/useInfinitePage'
import { del, get, patch, post } from '@/lib/api'

type Permission = { code: string; label: string; group: string }
type Role = { id: number; name: string; description: string; is_system: boolean; permissions: string[] }

const rows = ref<Role[]>([])
const permissions = ref<Permission[]>([])
const open = ref(false)
const editing = ref<Role | null>(null)
const error = ref('')
const loading = ref(true)
const form = reactive({ name: '', description: '', permissions: [] as string[] })
const groups = computed(() => {
  const map = new Map<string, Permission[]>()
  for (const item of permissions.value) {
    const list = map.get(item.group) ?? []
    list.push(item)
    map.set(item.group, list)
  }
  return [...map.entries()]
})

async function load() {
  loading.value = true
  try {
    rows.value = await get<Role[]>('/api/roles')
    permissions.value = await get<Permission[]>('/api/permissions')
  } finally {
    loading.value = false
  }
}

const { items, hasMore, busy, pageSize, loadMore } = useInfinitePage(() => rows.value)

function start(row?: Role) {
  editing.value = row ?? null
  form.name = row?.name ?? ''
  form.description = row?.description ?? ''
  form.permissions = [...(row?.permissions ?? [])]
  error.value = ''
  open.value = true
}

function toggle(code: string, checked: boolean) {
  if (checked) form.permissions = [...form.permissions, code]
  else form.permissions = form.permissions.filter((item) => item !== code)
}

async function save() {
  try {
    if (editing.value) await patch(`/api/roles/${editing.value.id}`, form)
    else await post('/api/roles', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

async function remove(row: Role) {
  if (row.is_system) return
  if (!confirm(`حذف دور ${row.name}؟`)) return
  try {
    await del(`/api/roles/${row.id}`)
    await load()
  } catch (exc) {
    alert(exc instanceof Error ? exc.message : 'تعذر الحذف')
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="الأدوار والصلاحيات" lede="أنشئ أدوارًا وحدد صلاحيات كل دور، ثم اربط المستخدمين بها." />
  <button class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="start()">دور جديد</button>
  <TableSkeleton v-if="loading" :columns="4" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>الدور</th>
        <th>الوصف</th>
        <th>عدد الصلاحيات</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in items" :key="row.id">
        <td class="font-semibold">{{ row.name }}</td>
        <td>{{ row.description || '—' }}</td>
        <td class="num">{{ row.permissions.length }}</td>
        <td>
          <button class="ml-3 text-forest" type="button" @click="start(row)">تعديل</button>
          <button v-if="!row.is_system" class="text-bad" type="button" @click="remove(row)">حذف</button>
        </td>
      </tr>
    </tbody>
  </table>
  <InfiniteLoader
    v-if="!loading"
    :has-more="hasMore"
    :busy="busy"
    :shown="items.length"
    :total="rows.length"
    @more="loadMore"
  />
  <Modal v-if="open" :title="editing ? 'تعديل دور' : 'دور جديد'" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <label>الاسم<input v-model="form.name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" :disabled="Boolean(editing?.is_system)" /></label>
    <label class="mt-3 block">الوصف<input v-model="form.description" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
    <p v-if="editing?.is_system" class="mt-3 text-muted">دور النظام يحتفظ بكل الصلاحيات.</p>
    <fieldset v-else class="mt-4 space-y-3">
      <div v-for="[group, items] in groups" :key="group">
        <h3 class="font-semibold">{{ group }}</h3>
        <label v-for="item in items" :key="item.code" class="mt-1 flex items-center gap-2">
          <input
            type="checkbox"
            :checked="form.permissions.includes(item.code)"
            @change="toggle(item.code, ($event.target as HTMLInputElement).checked)"
          />
          {{ item.label }}
        </label>
      </div>
    </fieldset>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
