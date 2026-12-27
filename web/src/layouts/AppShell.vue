<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { useSession } from '@/stores/session'

const session = useSession()
const router = useRouter()

const links = computed(() =>
  [
    { to: '/', label: 'نظرة عامة', perm: 'overview.read' },
    { to: '/products', label: 'الأصناف', perm: 'products.read' },
    { to: '/suppliers', label: 'الموردون', perm: 'suppliers.read' },
    { to: '/prices', label: 'قائمة الأسعار', perm: 'prices.read' },
    { to: '/purchases', label: 'المشتريات', perm: 'purchases.read' },
    { to: '/sales', label: 'المبيعات', perm: 'sales.read' },
    { to: '/stock', label: 'المخزون', perm: 'stock.read' },
    { to: '/transfers', label: 'التحويلات', perm: 'stock.read' },
    { to: '/stores', label: 'الفروع', perm: 'stores.manage' },
    { to: '/expenses', label: 'المصروفات', perm: 'expenses.read' },
    { to: '/reports', label: 'التقارير', perm: 'reports.read' },
    { to: '/users', label: 'المستخدمون', perm: 'users.manage' },
    { to: '/roles', label: 'الأدوار', perm: 'roles.manage' },
  ].filter((link) => session.can(link.perm)),
)

const actions = computed(() =>
  [
    { to: '/sales', label: 'بيع', perm: 'sales.write' },
    { to: '/purchases', label: 'شراء', perm: 'purchases.write' },
    { to: '/transfers', label: 'تحويل', perm: 'stock.transfer' },
  ].filter((item) => session.can(item.perm)),
)

const roleName = computed(() => session.user?.roles.map((role) => role.name).join('، ') || '')

function leave() {
  session.logout()
  router.push('/login')
}
</script>

<template>
  <div class="flex min-h-screen bg-paper">
    <aside class="flex w-56 shrink-0 flex-col bg-forest p-4 text-[#efe8dc]">
      <h1 class="text-xl font-bold text-[#f6f1e7]">حسابات أنس</h1>
      <p class="mb-4 text-sm text-[#d9d0c2]">نظام متكامل للفروع والمخزون والمبيعات</p>
      <nav class="flex flex-1 flex-col gap-1">
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          class="rounded-lg px-3 py-2 text-right hover:bg-[#24382f]"
          active-class="bg-[#294237] text-white border-l-4 border-[#d7b56d]"
        >
          {{ link.label }}
        </RouterLink>
      </nav>
    </aside>
    <div class="flex min-w-0 flex-1 flex-col">
      <header class="flex flex-wrap items-center gap-3 border-b border-line bg-card px-6 py-3">
        <nav class="flex flex-wrap items-center gap-2">
          <RouterLink
            v-for="item in actions"
            :key="item.to"
            :to="item.to"
            class="rounded-full bg-forest px-4 py-1.5 text-sm text-[#f6f1e7]"
          >
            {{ item.label }}
          </RouterLink>
        </nav>
        <div class="ms-auto flex flex-wrap items-center gap-3">
          <label class="flex items-center gap-2 text-sm text-muted">
            الفرع
            <select
              class="rounded-lg border border-line bg-white px-2 py-1 text-ink"
              :value="session.currentStore?.id ?? 0"
              @change="session.setStore(Number(($event.target as HTMLSelectElement).value))"
            >
              <option v-for="store in session.stores" :key="store.id" :value="store.id">{{ store.name }}</option>
            </select>
          </label>
          <div class="rounded-xl border border-line bg-paper px-3 py-1.5 text-right">
            <p class="text-[11px] text-muted">الحساب</p>
            <p class="text-sm font-semibold text-ink">{{ session.user?.display_name }}</p>
            <p class="text-xs text-muted">{{ session.user?.username }} · الدور: {{ roleName }}</p>
          </div>
          <button
            class="rounded-full border border-forest px-3 py-1.5 text-sm text-forest"
            type="button"
            @click="leave"
          >
            خروج
          </button>
        </div>
      </header>
      <main class="min-w-0 flex-1 p-6">
        <RouterView />
      </main>
    </div>
  </div>
</template>
