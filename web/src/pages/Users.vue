<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import Modal from '@/components/Modal.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import InfiniteLoader from '@/components/InfiniteLoader.vue'
import { useRemoteList } from '@/composables/useRemoteList'
import { get, getItems, patch, post, query, type Page } from '@/lib/api'
import type { Role, Store, User } from '@/stores/session'

const roles = ref<Role[]>([])
const stores = ref<Store[]>([])
const open = ref(false)
const editing = ref<User | null>(null)
const error = ref('')
const form = reactive({
  username: '',
  display_name: '',
  password: '',
  role_ids: [] as number[],
  store_ids: [] as number[],
  active: true,
})

const { items, hasMore, busy, loading, pageSize, total, reload, loadMore } = useRemoteList((page, pageSize) =>
  get<Page<User>>(`/api/users${query({ page, page_size: pageSize })}`),
)

async function load() {
  await reload()
  roles.value = await get<Role[]>('/api/roles')
  stores.value = await getItems<Store>(`/api/stores`)
}

function isSuper(row: User): boolean {
  return row.all_stores || row.roles.some((role) => role.is_system)
}

function start(row?: User) {
  if (row && isSuper(row)) return
  editing.value = row ?? null
  form.username = row?.username ?? ''
  form.display_name = row?.display_name ?? ''
  form.password = ''
  form.role_ids = row?.roles.map((role) => role.id) ?? []
  form.store_ids = row?.stores.map((store) => store.id) ?? []
  form.active = row?.active ?? true
  error.value = ''
  open.value = true
}

function toggleRole(id: number, checked: boolean) {
  if (checked) form.role_ids = [...form.role_ids, id]
  else form.role_ids = form.role_ids.filter((item) => item !== id)
}

function toggleStore(id: number, checked: boolean) {
  if (checked) form.store_ids = [...form.store_ids, id]
  else form.store_ids = form.store_ids.filter((item) => item !== id)
}

function isUnrestricted(): boolean {
  return roles.value.some((role) => role.is_system && form.role_ids.includes(role.id))
}

function storeLabel(row: User): string {
  if (row.all_stores) return 'كل الفروع'
  if (!row.stores.length) return '—'
  return row.stores.map((store) => store.name).join('، ')
}

async function save() {
  try {
    const password = form.password.trim()
    if (editing.value) {
      await patch(`/api/users/${editing.value.id}`, {
        username: form.username.trim(),
        display_name: form.display_name.trim(),
        role_ids: form.role_ids,
        store_ids: form.store_ids,
        active: form.active,
        password: password || null,
      })
    } else {
      await post('/api/users', {
        username: form.username.trim(),
        display_name: form.display_name.trim(),
        password,
        role_ids: form.role_ids,
        store_ids: form.store_ids,
        active: true,
      })
    }
    open.value = false
    await load()
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر الحفظ'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="المستخدمون" lede="حدد الدور والفروع التي يعمل عليها. الكاشير يرى ويبيع في فروعه فقط." />
  <button class="mb-3 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="start()">مستخدم جديد</button>
  <TableSkeleton v-if="loading" :columns="6" />
  <table v-else class="ledger">
    <thead>
      <tr>
        <th>الاسم</th>
        <th>اسم الدخول</th>
        <th>الأدوار</th>
        <th>الفروع</th>
        <th>الحالة</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in items" :key="row.id">
        <td class="clip font-semibold" :title="row.display_name">{{ row.display_name }}</td>
        <td class="clip">{{ row.username }}</td>
        <td class="clip" :title="row.roles.map((role) => role.name).join('، ')">{{ row.roles.map((role) => role.name).join('، ') }}</td>
        <td class="clip" :title="storeLabel(row)">{{ storeLabel(row) }}</td>
        <td>
          <span class="mark" :class="row.active ? 'mark-ok' : 'mark-inactive'">{{ row.active ? 'نشط' : 'متوقف' }}</span>
        </td>
        <td>
          <button v-if="!isSuper(row)" class="text-forest" type="button" @click="start(row)">تعديل</button>
          <span v-else class="text-muted">حساب المدير</span>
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
  <Modal v-if="open" :title="editing ? 'تعديل مستخدم' : 'مستخدم جديد'" @close="open = false">
    <p v-if="error" class="mb-3 text-bad">{{ error }}</p>
    <div class="grid gap-3">
      <label>اسم الدخول
        <input
          v-model="form.username"
          class="mt-1 w-full rounded-lg border border-line px-3 py-2"
          autocomplete="off"
          placeholder="لاتيني فقط، مثل cashier1"
        />
      </label>
      <p class="text-sm text-muted">بهذا الاسم يسجّل الدخول، وليس بالاسم الظاهر.</p>
      <label>الاسم الظاهر<input v-model="form.display_name" class="mt-1 w-full rounded-lg border border-line px-3 py-2" /></label>
      <label>{{ editing ? 'كلمة مرور جديدة (اختياري)' : 'كلمة المرور' }}
        <input
          v-model="form.password"
          type="password"
          class="mt-1 w-full rounded-lg border border-line px-3 py-2"
          autocomplete="new-password"
          :placeholder="editing ? 'اتركه فارغًا لإبقاء الحالية' : 'ستة أحرف على الأقل'"
        />
      </label>
      <fieldset>
        <legend class="mb-2">الأدوار</legend>
        <label v-for="role in roles" :key="role.id" class="ml-4 inline-flex items-center gap-2">
          <input
            type="checkbox"
            :checked="form.role_ids.includes(role.id)"
            @change="toggleRole(role.id, ($event.target as HTMLInputElement).checked)"
          />
          {{ role.name }}
        </label>
      </fieldset>
      <fieldset>
        <legend class="mb-2">الفروع</legend>
        <p v-if="isUnrestricted()" class="mb-2 text-sm text-muted">دور المدير يشمل كل الفروع تلقائيًا.</p>
        <label v-for="store in stores" :key="store.id" class="ml-4 inline-flex items-center gap-2">
          <input
            type="checkbox"
            :disabled="isUnrestricted()"
            :checked="isUnrestricted() || form.store_ids.includes(store.id)"
            @change="toggleStore(store.id, ($event.target as HTMLInputElement).checked)"
          />
          {{ store.name }}
        </label>
      </fieldset>
      <label v-if="editing" class="flex items-center gap-2"><input v-model="form.active" type="checkbox" /> نشط</label>
    </div>
    <button class="mt-4 rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="save">حفظ</button>
  </Modal>
</template>
