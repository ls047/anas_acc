<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import { get } from '@/lib/api'
import { money, monthStart, pct, qty, today } from '@/lib/format'

type Report = {
  pnl: {
    revenue: string
    cogs: string
    gross_profit: string
    gross_margin: string | null
    write_offs: string
    expenses: { category: string; amount: string }[]
    expense_total: string
    net_profit: string
    net_margin: string | null
    sale_count: number
    units_sold: string
    purchases: string
  }
  products: {
    name: string
    quantity: string
    unit: string
    revenue: string
    cogs: string
    gross_profit: string
    margin: string | null
    share: string | null
  }[]
  suppliers: { name: string; orders: number; total: string }[]
  inventory: { name: string; store_name?: string; size?: string; color?: string; on_hand: string; unit: string; avg_cost: string; stock_value: string }[]
  equation: { balanced: boolean; difference: string }
  average_sale: string | null
  sell_through: string | null
}

const start = ref(monthStart())
const end = ref(today())
const report = ref<Report | null>(null)
const error = ref('')

async function load() {
  try {
    report.value = await get<Report>(`/api/reports?start=${start.value}&end=${end.value}`)
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر التحميل'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="التقارير" lede="نتيجة الفترة، ثم أداء كل صنف ومورد. قيمة المخزون هي وضع الرف الآن." />
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <label>من <input v-model="start" type="date" class="rounded-lg border border-line px-3 py-2" /></label>
    <label>إلى <input v-model="end" type="date" class="rounded-lg border border-line px-3 py-2" /></label>
    <button class="rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="load">تحديث</button>
  </div>
  <p v-if="error" class="text-bad">{{ error }}</p>
  <div v-if="report" class="grid gap-4 md:grid-cols-4">
    <StatCard title="الفواتير" :value="String(report.pnl.sale_count)" :note="`متوسط ${money(report.average_sale)}`" />
    <StatCard title="الوحدات المباعة" :value="qty(report.pnl.units_sold)" />
    <StatCard title="هامش مجمل" :value="pct(report.pnl.gross_margin)" />
    <StatCard title="دوران المخزون" :value="report.sell_through ? `${report.sell_through}×` : '—'" />
  </div>
  <section v-if="report" class="mt-6 rounded-xl border border-line bg-card p-4">
    <h2 class="mb-3 font-semibold">الأرباح والخسائر</h2>
    <table class="ledger">
      <thead>
        <tr>
          <th>البند</th>
          <th>المبلغ</th>
          <th>النسبة</th>
        </tr>
      </thead>
      <tbody>
        <tr><td>المبيعات</td><td class="num">{{ money(report.pnl.revenue) }}</td><td>—</td></tr>
        <tr><td>تكلفة البضاعة المباعة</td><td class="num">{{ money(report.pnl.cogs) }}</td><td>—</td></tr>
        <tr class="bg-[#f4ead4] font-bold">
          <td>مجمل الربح</td>
          <td class="num">{{ money(report.pnl.gross_profit) }}</td>
          <td class="num">{{ pct(report.pnl.gross_margin) }}</td>
        </tr>
        <tr><td>تالف المخزون</td><td class="num">{{ money(report.pnl.write_offs) }}</td><td>—</td></tr>
        <tr v-for="row in report.pnl.expenses" :key="row.category">
          <td>{{ row.category }}</td>
          <td class="num">{{ money(row.amount) }}</td>
          <td>—</td>
        </tr>
        <tr><td>المصروفات التشغيلية</td><td class="num">{{ money(report.pnl.expense_total) }}</td><td>—</td></tr>
        <tr class="bg-[#f4ead4] font-bold">
          <td>صافي الربح</td>
          <td class="num">{{ money(report.pnl.net_profit) }}</td>
          <td class="num">{{ pct(report.pnl.net_margin) }}</td>
        </tr>
      </tbody>
    </table>
    <p class="mt-3 text-muted">مشتريات هذه الفترة {{ money(report.pnl.purchases) }}. هذا المبلغ مخزون إلى أن تُباع البضاعة.</p>
  </section>
  <section v-if="report" class="mt-6 rounded-xl border border-line bg-card p-4">
    <h2 class="mb-3 font-semibold">أداء الأصناف</h2>
    <table class="ledger">
      <thead>
        <tr>
          <th>الاسم</th>
          <th>الكمية</th>
          <th>الوحدة</th>
          <th>الإيراد</th>
          <th>التكلفة</th>
          <th>الربح</th>
          <th>الهامش</th>
          <th>نسبة المبيعات</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in report.products" :key="row.name">
          <td>{{ row.name }}</td>
          <td class="num">{{ qty(row.quantity) }}</td>
          <td>{{ row.unit }}</td>
          <td class="num">{{ money(row.revenue) }}</td>
          <td class="num">{{ money(row.cogs) }}</td>
          <td class="num">{{ money(row.gross_profit) }}</td>
          <td class="num">{{ pct(row.margin) }}</td>
          <td class="num">{{ pct(row.share) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
  <p v-if="report" class="mt-4" :class="report.equation.balanced ? 'text-ok' : 'text-bad'">
    {{ report.equation.balanced ? 'الدفاتر متوازنة.' : `الدفاتر غير متوازنة بفارق ${money(report.equation.difference)}.` }}
  </p>
</template>
