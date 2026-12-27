<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { useSession } from '@/stores/session'

const session = useSession()
const router = useRouter()
const profileOpen = ref(false)
const profilePinned = ref(false)
const profileRoot = ref<HTMLElement | null>(null)
let hideTimer = 0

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

const roleName = computed(() => session.user?.roles.map((role) => role.name).join('، ') || '—')
const storeAccess = computed(() => {
  if (session.user?.all_stores) return 'كل الفروع'
  const names = session.user?.stores.map((store) => store.name) ?? []
  return names.length ? names.join('، ') : '—'
})

function showProfile() {
  window.clearTimeout(hideTimer)
  profileOpen.value = true
}

function hideProfile() {
  if (profilePinned.value) return
  hideTimer = window.setTimeout(() => {
    profileOpen.value = false
  }, 80)
}

function toggleProfile() {
  if (profileOpen.value && profilePinned.value) {
    profilePinned.value = false
    profileOpen.value = false
    return
  }
  profilePinned.value = true
  profileOpen.value = true
}

function closeProfile() {
  profilePinned.value = false
  profileOpen.value = false
}

function onDocumentPointer(event: MouseEvent) {
  if (!profileOpen.value || !profileRoot.value) return
  if (!profileRoot.value.contains(event.target as Node)) closeProfile()
}

function onEscape(event: KeyboardEvent) {
  if (event.key === 'Escape') closeProfile()
}

function leave() {
  session.logout()
  router.push('/login')
}

onMounted(() => {
  document.addEventListener('mousedown', onDocumentPointer)
  document.addEventListener('keydown', onEscape)
})

onUnmounted(() => {
  window.clearTimeout(hideTimer)
  document.removeEventListener('mousedown', onDocumentPointer)
  document.removeEventListener('keydown', onEscape)
})
</script>

<template>
  <div class="flex h-dvh overflow-hidden bg-paper">
    <aside class="flex h-full w-56 shrink-0 flex-col overflow-y-auto bg-forest p-4 text-[#efe8dc]">
      <h1 class="text-xl font-bold text-[#f6f1e7]">حسابات أنس</h1>
      <p class="mb-4 text-sm text-[#d9d0c2]">نظام متكامل للفروع والمخزون والمبيعات</p>
      <nav class="flex flex-1 flex-col gap-1">
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          class="rounded-lg px-3 py-2 text-right text-[#d9d0c2] transition duration-200 hover:bg-[#324d40] hover:text-white hover:shadow-md"
          active-class="bg-[#294237] text-white border-l-4 border-[#d7b56d]"
        >
          {{ link.label }}
        </RouterLink>
      </nav>
    </aside>
    <div class="flex min-h-0 min-w-0 flex-1 flex-col">
      <header class="flex shrink-0 flex-wrap items-center gap-3 border-b border-line bg-card px-6 py-3">
        <nav class="flex flex-wrap items-center gap-2">
          <RouterLink
            v-for="item in actions"
            :key="item.to"
            :to="item.to"
            class="rounded-full bg-forest px-4 py-1.5 text-sm text-[#f6f1e7] hover:bg-[#324d40]"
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
          <div
            ref="profileRoot"
            class="relative"
            @mouseenter="showProfile"
            @mouseleave="hideProfile"
          >
            <button
              class="flex h-10 w-10 items-center justify-center rounded-full border border-line bg-paper text-forest transition duration-200 hover:border-gold hover:bg-white"
              type="button"
              :aria-expanded="profileOpen"
              aria-haspopup="dialog"
              aria-label="الحساب"
              @click="toggleProfile"
            >
              <svg viewBox="0 0 24 24" class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <circle cx="12" cy="8" r="3.2" />
                <path d="M5.5 19.2c.8-3.2 3.4-5.2 6.5-5.2s5.7 2 6.5 5.2" stroke-linecap="round" />
              </svg>
            </button>
            <Transition name="profile-pop">
              <div
                v-if="profileOpen"
                class="profile-pop absolute end-0 top-full z-50 mt-2 w-72 origin-top-end rounded-2xl border border-line bg-card p-4 text-right shadow-xl"
                role="dialog"
                aria-label="بيانات الحساب"
              >
                <p class="text-[11px] text-muted">الحساب</p>
                <p class="mt-1 text-base font-semibold text-ink">{{ session.user?.display_name }}</p>
                <dl class="mt-3 space-y-2 text-sm">
                  <div>
                    <dt class="text-muted">اسم الدخول</dt>
                    <dd class="font-medium text-ink">{{ session.user?.username }}</dd>
                  </div>
                  <div>
                    <dt class="text-muted">الدور</dt>
                    <dd class="font-medium text-ink">{{ roleName }}</dd>
                  </div>
                  <div>
                    <dt class="text-muted">الفروع</dt>
                    <dd class="font-medium text-ink">{{ storeAccess }}</dd>
                  </div>
                </dl>
              </div>
            </Transition>
          </div>
          <button
            class="rounded-full border border-forest px-3 py-1.5 text-sm text-forest hover:bg-forest hover:text-[#f6f1e7]"
            type="button"
            @click="leave"
          >
            خروج
          </button>
        </div>
      </header>
      <main class="min-h-0 min-w-0 flex-1 overflow-y-auto overflow-x-hidden p-4 md:p-6">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.profile-pop-enter-active,
.profile-pop-leave-active {
  transition:
    opacity 0.22s ease,
    transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.profile-pop-enter-from,
.profile-pop-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.96);
}
</style>
