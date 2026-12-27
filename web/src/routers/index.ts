import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { useSession } from '@/stores/session'

const routes: Array<RouteRecordRaw> = [
  {
    path: '/login',
    name: 'login',
    component: () => import('../pages/Login.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    component: () => import('../layouts/AppShell.vue'),
    children: [
      { path: '', name: 'overview', component: () => import('../pages/Overview.vue'), meta: { perm: 'overview.read' } },
      { path: 'products', name: 'products', component: () => import('../pages/Products.vue'), meta: { perm: 'products.read' } },
      { path: 'suppliers', name: 'suppliers', component: () => import('../pages/Suppliers.vue'), meta: { perm: 'suppliers.read' } },
      { path: 'prices', name: 'prices', component: () => import('../pages/Prices.vue'), meta: { perm: 'prices.read' } },
      { path: 'purchases', name: 'purchases', component: () => import('../pages/Purchases.vue'), meta: { perm: 'purchases.read' } },
      { path: 'sales', name: 'sales', component: () => import('../pages/Sales.vue'), meta: { perm: 'sales.read' } },
      { path: 'stock', name: 'stock', component: () => import('../pages/Stock.vue'), meta: { perm: 'stock.read' } },
      { path: 'transfers', name: 'transfers', component: () => import('../pages/Transfers.vue'), meta: { perm: 'stock.read' } },
      { path: 'stores', name: 'stores', component: () => import('../pages/Stores.vue'), meta: { perm: 'stores.manage' } },
      { path: 'expenses', name: 'expenses', component: () => import('../pages/Expenses.vue'), meta: { perm: 'expenses.read' } },
      { path: 'reports', name: 'reports', component: () => import('../pages/Reports.vue'), meta: { perm: 'reports.read' } },
      { path: 'users', name: 'users', component: () => import('../pages/Users.vue'), meta: { perm: 'users.manage' } },
      { path: 'roles', name: 'roles', component: () => import('../pages/Roles.vue'), meta: { perm: 'roles.manage' } },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const session = useSession()
  if (!session.ready) await session.restore()
  if (to.meta.public) {
    if (session.signedIn) return { name: 'overview' }
    return true
  }
  if (!session.signedIn) return { name: 'login' }
  const perm = to.meta.perm as string | undefined
  if (perm && !session.can(perm)) return { name: 'overview' }
  return true
})

export default router
