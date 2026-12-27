<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useInfinitePage } from '@/composables/useInfinitePage'
import { get, patch, post } from '@/lib/api'
import { useSession } from '@/stores/session'

type Store = {
  id: number
  code: string
  name: string
  address: string
  kind: string
  active: boolean
}

const session = useSession()
const rows = ref<Store[]>([])
const open = ref(false)
const editing = ref<Store | null>(null)
const error = ref('')
const loading = ref(true)
const form = reactive({
  name: '',
  code: '',
  address: '',
  kind: 'shop',
  active: true,
})

async function load() {
  loading.value = true
  try {
    rows.value = await get<Store[]>('/api/stores')
    await session.loadStores()
  } finally {
    loading.value = false
  }
}

const { items, hasMore, busy, pageSize, loadMore } = useInfinitePage(() => rows.value)

function start(row?: Store) {
  editing.value = row ?? null
  form.name = row?.name ?? ''
  form.code = row?.code ?? ''
  form.address = row?.address ?? ''
  form.kind = row?.kind ?? 'shop'
  form.active = row?.active ?? true
  error.value = ''
  open.value = true
}

async function save() {
  try {
    if (editing.value) await patch(`/api/stores/${editing.value.id}`, form)
    else await post('/api/stores', form)
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="الفروع" lede="مستودع الشركة وفروع البيع. المخزون يُحسب لكل موقع على حدة." />
  <button class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="start()">فرع جديد</button>
  <TableSkeleton v-if="loading" :columns="5" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>الاسم</th>
        <th>الرمز</th>
        <th>النوع</th>
        <th>العنوان</th>
        <th>الحالة</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in items" :key="row.id" class="cursor-pointer" @dblclick="start(row)">
        <td class="font-semibold">{{ row.name }}</td>
        <td>{{ row.code }}</td>
        <td>{{ row.kind === 'warehouse' ? 'مستودع' : 'فرع' }}</td>
        <td class="clip" :title="row.address">{{ row.address || '—' }}</td>
        <td>{{ row.active ? 'نشط' : 'متوقف' }}</td>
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
  <Modal v-if="open" :title="editing ? 'تعديل فرع' : 'فرع جديد'" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <div class="grid gap-3">
      <label>الاسم<input v-model="form.name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>الرمز<input v-model="form.code" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>النوع
        <select v-model="form.kind" class="mt-1 w-full rounded-lg border border-line px-3 py-2">
          <option value="warehouse">مستودع</option>
          <option value="shop">فرع</option>
        </select>
      </label>
      <label>العنوان<input v-model="form.address" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label v-if="editing" class="flex items-center gap-2"><input v-model="form.active" type="checkbox" /> نشط</label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
