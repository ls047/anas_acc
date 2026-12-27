<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import UiSkeleton from '@/components/UiSkeleton.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import { get } from '@/lib/api'
import { arabicDate, money, qty } from '@/lib/format'

type Overview = {
  demo: boolean
  inventory_value: string
  pnl: { revenue: string; gross_profit: string; net_profit: string; gross_margin: string | null; sale_count: number }
  low_stock: { name: string; sku: string; store_name?: string; size?: string; color?: string; on_hand: string; unit: string; reorder_level: string }[]
  sales: { reference: string; sold_at: string; customer_name: string; gross_profit: string }[]
  purchases: { reference: string; purchased_at: string; supplier_name: string; total_cost: string }[]
}

const data = ref<Overview | null>(null)
const error = ref('')
const loading = ref(true)

onMounted(async () => {
  loading.value = true
  try {
    data.value = await get<Overview>('/api/overview')
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر التحميل'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <PageHeader title="نظرة عامة" lede="يُحسب المخزون بمتوسط التكلفة. يُحتسب الربح عند البيع، لا عند الشراء." />
  <p v-if="error" class="text-bad">{{ error }}</p>
  <UiSkeleton v-if="loading" />
  <div v-if="loading" class="mt-6 grid gap-4 lg:grid-cols-2">
    <TableSkeleton :columns="6" :rows="5" />
    <TableSkeleton :columns="4" :rows="5" />
  </div>
  <p v-if="data?.demo" class="mb-4 rounded-xl bg-[#f8edd4] px-3 py-2 text-[#5c4312]">
    هذه بيانات تجريبية حتى تظهر التقارير. احذف ملف الدفاتر وأعد التشغيل قبل إدخال قيود حقيقية.
  </p>
  <div v-if="data && !loading" class="grid gap-4 md:grid-cols-4">
    <StatCard title="قيمة المخزون" :value="money(data.inventory_value)" note="على الرف الآن" />
    <StatCard title="المبيعات" :value="money(data.pnl.revenue)" :note="`${data.pnl.sale_count} فاتورة هذا الشهر`" />
    <StatCard title="مجمل الربح" :value="money(data.pnl.gross_profit)" />
    <StatCard
      title="صافي الربح"
      :value="money(data.pnl.net_profit)"
      :negative="Number(data.pnl.net_profit) < 0"
    />
  </div>
  <div v-if="data && !loading" class="mt-6 grid gap-4 lg:grid-cols-2">
    <section class="rounded-xl border border-line bg-card p-4">
      <h2 class="mb-3 font-semibold">مخزون منخفض</h2>
      <table class="ledger">
        <thead>
          <tr>
            <th>الفرع</th>
            <th>الاسم</th>
            <th>الرمز</th>
            <th>الكمية</th>
            <th>الوحدة</th>
            <th>حد الطلب</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!data.low_stock.length">
            <td colspan="6" class="text-center text-muted">لا توجد سجلات</td>
          </tr>
          <tr v-for="(row, index) in data.low_stock" :key="index">
            <td>{{ row.store_name || '—' }}</td>
            <td class="clip" :title="[row.name, row.color, row.size].filter(Boolean).join(' · ')">{{ [row.name, row.color, row.size].filter(Boolean).join(' · ') }}</td>
            <td>{{ row.sku }}</td>
            <td class="num">{{ qty(row.on_hand) }}</td>
            <td>{{ row.unit }}</td>
            <td class="num">{{ qty(row.reorder_level) }}</td>
          </tr>
        </tbody>
      </table>
    </section>
    <section class="rounded-xl border border-line bg-card p-4">
      <h2 class="mb-3 font-semibold">آخر المبيعات</h2>
      <table class="ledger">
        <thead>
          <tr>
            <th>المرجع</th>
            <th>التاريخ</th>
            <th>الزبون</th>
            <th>الربح</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in data.sales" :key="row.reference">
            <td>{{ row.reference }}</td>
            <td>{{ arabicDate(row.sold_at) }}</td>
            <td class="clip" :title="row.customer_name">{{ row.customer_name }}</td>
            <td class="num">{{ money(row.gross_profit) }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>
