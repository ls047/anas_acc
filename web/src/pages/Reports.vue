<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import type { ApexOptions } from 'apexcharts'
import VueApexCharts from 'vue3-apexcharts'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import UiSkeleton from '@/components/UiSkeleton.vue'
import RecordModal, { type RecordField } from '@/components/RecordModal.vue'
import ReportFold from '@/components/ReportFold.vue'
import TableSkeleton from '@/components/TableSkeleton.vue'
import TablePager from '@/components/TablePager.vue'
import { usePagedTable } from '@/composables/usePagedTable'
import { useRemotePage } from '@/composables/useRemoteList'
import { allPages, get, query, type Page } from '@/lib/api'
import { money, monthStart, pct, productLabel, qty, today } from '@/lib/format'
import ExportProgress from '@/components/ExportProgress.vue'
import { ExportCancelled, exportReportExcel, exportReportPdf, type ChartShot } from '@/lib/reportExport'

const COLORS = ['#1b2c24', '#a67c3d', '#1d6b43', '#8a5810', '#8e3030', '#24362d', '#6f685f']

function num(value: string | number | null | undefined): number {
  const amount = Number(value)
  return Number.isFinite(amount) ? amount : 0
}

function chartBase(overrides: ApexOptions = {}): ApexOptions {
  return {
    chart: {
      fontFamily: 'Segoe UI, Tahoma, sans-serif',
      foreColor: '#6f685f',
      toolbar: { show: false },
      animations: { enabled: true, speed: 650 },
    },
    dataLabels: { enabled: false },
    grid: { borderColor: '#e3dacb', strokeDashArray: 4 },
    stroke: { curve: 'smooth' },
    tooltip: { theme: 'light', y: { formatter: (value: number) => money(value) } },
    legend: { fontFamily: 'Segoe UI, Tahoma, sans-serif', position: 'bottom' },
    ...overrides,
  }
}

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
  inventory_by_store: { name: string; stock_value: string }[]
  equation: { balanced: boolean; difference: string }
  average_sale: string | null
  sell_through: string | null
  counts: { products: number; inventory: number; suppliers: number }
}

type ProductRow = Report['products'][number] & { label?: string; sku?: string; color?: string; size?: string; brand?: string }
type SupplierRow = Report['suppliers'][number]
type InventoryRow = {
  name: string
  store_name?: string
  size?: string
  color?: string
  on_hand: string
  unit: string
  avg_cost: string
  stock_value: string
}

const start = ref(monthStart())
const end = ref(today())
const report = ref<Report | null>(null)
const error = ref('')
const loading = ref(true)
const peekTitle = ref('')
const peekFields = ref<RecordField[]>([])
const exporting = ref<'pdf' | 'xlsx' | ''>('')
const exportPercent = ref(0)
const exportLabel = ref('')
let exportAbort: AbortController | null = null
const printRoot = ref<HTMLElement | null>(null)
const pnlChart = ref<{ dataURI: () => Promise<{ imgURI: string }> } | null>(null)
const expenseChart = ref<{ dataURI: () => Promise<{ imgURI: string }> } | null>(null)
const productChart = ref<{ dataURI: () => Promise<{ imgURI: string }> } | null>(null)
const inventoryChart = ref<{ dataURI: () => Promise<{ imgURI: string }> } | null>(null)
const supplierChart = ref<{ dataURI: () => Promise<{ imgURI: string }> } | null>(null)

async function load() {
  loading.value = true
  folds.pnl = false
  folds.products = false
  folds.suppliers = false
  folds.inventory = false
  foldReady.pnl = false
  foldReady.products = false
  foldReady.suppliers = false
  foldReady.inventory = false
  try {
    report.value = await get<Report>(`/api/reports?start=${start.value}&end=${end.value}`)
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : 'تعذر التحميل'
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function chartShot(
  chart: { dataURI: () => Promise<{ imgURI: string }> } | null,
  title: string,
): Promise<ChartShot | null> {
  if (!chart) return null
  try {
    const result = await chart.dataURI()
    return result?.imgURI ? { title, imgURI: result.imgURI } : null
  } catch {
    return null
  }
}

async function collectCharts(): Promise<ChartShot[]> {
  const shots = await Promise.all([
    chartShot(pnlChart.value, 'الأرباح والخسائر'),
    chartShot(expenseChart.value, 'توزيع المصروفات'),
    chartShot(productChart.value, 'أداء الأصناف'),
    chartShot(inventoryChart.value, 'قيمة المخزون حسب الفرع'),
    chartShot(supplierChart.value, 'المشتريات حسب المورد'),
  ])
  return shots.filter((shot): shot is ChartShot => shot !== null)
}

type FoldKey = 'pnl' | 'products' | 'suppliers' | 'inventory'

const folds = reactive<Record<FoldKey, boolean>>({
  pnl: false,
  products: false,
  suppliers: false,
  inventory: false,
})
const foldReady = reactive<Record<FoldKey, boolean>>({
  pnl: false,
  products: false,
  suppliers: false,
  inventory: false,
})
const foldLoading = reactive<Record<FoldKey, boolean>>({
  pnl: false,
  products: false,
  suppliers: false,
  inventory: false,
})
const captureAll = ref(false)

async function loadFold(key: FoldKey) {
  if (key === 'pnl') return
  foldLoading[key] = true
  try {
    if (key === 'products') await reloadProducts()
    if (key === 'suppliers') await reloadSuppliers()
    if (key === 'inventory') await reloadInventory()
    foldReady[key] = true
  } finally {
    foldLoading[key] = false
  }
}

async function toggleFold(key: FoldKey) {
  folds[key] = !folds[key]
  if (!folds[key] || foldReady[key]) return
  if (key === 'pnl') {
    foldReady[key] = true
    return
  }
  await loadFold(key)
}

async function loadExportTables() {
  const [products, inventory, suppliers] = await Promise.all([
    allPages<ProductRow>((page, pageSize) =>
      `/api/reports${query({ start: start.value, end: end.value, table: 'products', page, page_size: pageSize })}`,
    ),
    allPages<InventoryRow>(
      (page, pageSize) => `/api/reports${query({ table: 'inventory', page, page_size: pageSize })}`,
    ),
    allPages<SupplierRow>((page, pageSize) =>
      `/api/reports${query({ start: start.value, end: end.value, table: 'suppliers', page, page_size: pageSize })}`,
    ),
  ])
  exportProducts.value = products
  exportInventory.value = inventory
  exportSuppliers.value = suppliers
}

async function openFoldsForExport() {
  await loadExportTables()
  captureAll.value = true
  const keys: FoldKey[] = ['pnl', 'products', 'suppliers', 'inventory']
  for (const key of keys) {
    folds[key] = true
    foldReady[key] = true
    foldLoading[key] = false
  }
  await nextTick()
  await new Promise((resolve) => window.setTimeout(resolve, 40))
}

const pnlRows = computed(() => {
  const current = report.value
  if (!current) return []
  return [
    { name: 'المبيعات', amount: money(current.pnl.revenue), ratio: '—', strong: false },
    { name: 'تكلفة البضاعة المباعة', amount: money(current.pnl.cogs), ratio: '—', strong: false },
    { name: 'مجمل الربح', amount: money(current.pnl.gross_profit), ratio: pct(current.pnl.gross_margin), strong: true },
    { name: 'تالف المخزون', amount: money(current.pnl.write_offs), ratio: '—', strong: false },
    ...current.pnl.expenses.map((row) => ({
      name: row.category,
      amount: money(row.amount),
      ratio: '—',
      strong: false,
    })),
    { name: 'المصروفات التشغيلية', amount: money(current.pnl.expense_total), ratio: '—', strong: false },
    { name: 'صافي الربح', amount: money(current.pnl.net_profit), ratio: pct(current.pnl.net_margin), strong: true },
  ]
})

const {
  items: pnlItems,
  page: pnlCur,
  pageSize: pnlPageSize,
  pageCount: pnlCount,
  total: pnlTotal,
  goTo: goPnl,
} = usePagedTable(() => pnlRows.value, 10)
const {
  items: productItems,
  page: productCur,
  pageSize: productPageSize,
  pageCount: productCount,
  total: productTotal,
  loading: productLoading,
  goTo: goProducts,
  reload: reloadProducts,
} = useRemotePage((page, pageSize) =>
  get<Page<ProductRow>>(
    `/api/reports${query({ start: start.value, end: end.value, table: 'products', page, page_size: pageSize })}`,
  ),
)
const {
  items: supplierItems,
  page: supplierCur,
  pageSize: supplierPageSize,
  pageCount: supplierCount,
  total: supplierTotal,
  loading: supplierLoading,
  goTo: goSuppliers,
  reload: reloadSuppliers,
} = useRemotePage((page, pageSize) =>
  get<Page<SupplierRow>>(
    `/api/reports${query({ start: start.value, end: end.value, table: 'suppliers', page, page_size: pageSize })}`,
  ),
)
const {
  items: inventoryItems,
  page: inventoryCur,
  pageSize: inventoryPageSize,
  pageCount: inventoryCount,
  total: inventoryTotal,
  loading: inventoryLoading,
  goTo: goInventory,
  reload: reloadInventory,
} = useRemotePage((page, pageSize) =>
  get<Page<InventoryRow>>(`/api/reports${query({ table: 'inventory', page, page_size: pageSize })}`),
)

const exportProducts = ref<ProductRow[]>([])
const exportSuppliers = ref<SupplierRow[]>([])
const exportInventory = ref<InventoryRow[]>([])

const pnlView = computed(() => (captureAll.value ? pnlRows.value : pnlItems.value))
const productView = computed(() => (captureAll.value ? exportProducts.value : productItems.value))
const supplierView = computed(() => (captureAll.value ? exportSuppliers.value : supplierItems.value))
const inventoryView = computed(() => (captureAll.value ? exportInventory.value : inventoryItems.value))

function fileBase(): string {
  return `تقرير-حسابات-أنس-${start.value}-${end.value}`
}

function exportControl(): { signal: AbortSignal; onProgress: (percent: number, label: string) => void } {
  exportAbort?.abort()
  exportAbort = new AbortController()
  exportPercent.value = 0
  exportLabel.value = 'بدء التصدير'
  return {
    signal: exportAbort.signal,
    onProgress(percent, label) {
      exportPercent.value = percent
      exportLabel.value = label
    },
  }
}

function cancelExport() {
  exportAbort?.abort()
  exportLabel.value = 'جاري الإلغاء…'
}

function failedExport(exc: unknown, fallback: string): void {
  if (exc instanceof ExportCancelled) return
  error.value = exc instanceof Error ? exc.message : fallback
}

async function savePdf() {
  if (!printRoot.value || !report.value) return
  exporting.value = 'pdf'
  error.value = ''
  const control = exportControl()
  try {
    await openFoldsForExport()
    await exportReportPdf(
      printRoot.value,
      `${fileBase()}.pdf`,
      start.value,
      end.value,
      {
        balanced: report.value.equation.balanced,
        difference: report.value.equation.difference,
      },
      control,
    )
  } catch (exc) {
    failedExport(exc, 'تعذر تصدير PDF')
  } finally {
    exporting.value = ''
    exportAbort = null
    captureAll.value = false
  }
}

async function saveExcel() {
  if (!report.value) return
  exporting.value = 'xlsx'
  error.value = ''
  const control = exportControl()
  try {
    control.onProgress(8, 'التقاط الرسوم')
    const charts = await collectCharts()
    if (control.signal.aborted) throw new ExportCancelled()
    control.onProgress(18, 'تحميل الجداول')
    await loadExportTables()
    control.onProgress(28, 'كتابة Excel')
    await exportReportExcel({
      start: start.value,
      end: end.value,
      report: {
        ...report.value,
        products: exportProducts.value,
        inventory: exportInventory.value,
        suppliers: exportSuppliers.value,
      },
      charts,
      filename: `${fileBase()}.xlsx`,
      control,
    })
  } catch (exc) {
    failedExport(exc, 'تعذر تصدير Excel')
  } finally {
    exporting.value = ''
    exportAbort = null
  }
}

const topProducts = computed(() => report.value?.products ?? [])

const pnlSeries = computed(() => [
  {
    name: 'المبلغ',
    data: report.value
      ? [
          num(report.value.pnl.revenue),
          num(report.value.pnl.cogs),
          num(report.value.pnl.gross_profit),
          num(report.value.pnl.expense_total) + num(report.value.pnl.write_offs),
          num(report.value.pnl.net_profit),
        ]
      : [],
  },
])

const pnlOptions = computed<ApexOptions>(() =>
  chartBase({
    chart: { type: 'bar', fontFamily: 'Segoe UI, Tahoma, sans-serif', toolbar: { show: false } },
    colors: ['#1b2c24', '#8e3030', '#a67c3d', '#8a5810', '#1d6b43'],
    plotOptions: { bar: { distributed: true, borderRadius: 8, columnWidth: '52%' } },
    legend: { show: false },
    xaxis: { categories: ['المبيعات', 'التكلفة', 'مجمل الربح', 'المصروفات', 'صافي الربح'] },
    yaxis: { labels: { formatter: (value: number) => money(value) } },
  }),
)

const expenseRows = computed(() => {
  const rows = [...(report.value?.pnl.expenses ?? [])]
  const writeOffs = num(report.value?.pnl.write_offs)
  if (writeOffs) rows.push({ category: 'تالف المخزون', amount: String(writeOffs) })
  return rows.filter((row) => num(row.amount) > 0)
})

const expenseSeries = computed(() => expenseRows.value.map((row) => num(row.amount)))
const expenseOptions = computed<ApexOptions>(() =>
  chartBase({
    chart: { type: 'donut', fontFamily: 'Segoe UI, Tahoma, sans-serif', toolbar: { show: false } },
    labels: expenseRows.value.map((row) => row.category),
    colors: COLORS,
    plotOptions: { pie: { donut: { size: '62%' } } },
    tooltip: { y: { formatter: (value: number) => money(value) } },
    legend: { position: 'bottom' },
  }),
)

const productSeries = computed(() => [
  { name: 'الإيراد', data: topProducts.value.map((row) => num(row.revenue)) },
  { name: 'الربح', data: topProducts.value.map((row) => num(row.gross_profit)) },
])

const productOptions = computed<ApexOptions>(() =>
  chartBase({
    chart: { type: 'bar', fontFamily: 'Segoe UI, Tahoma, sans-serif', toolbar: { show: false } },
    colors: ['#1b2c24', '#a67c3d'],
    plotOptions: { bar: { horizontal: true, borderRadius: 6, barHeight: '68%' } },
    xaxis: { categories: topProducts.value.map((row) => productLabel(row)) },
    yaxis: { labels: { maxWidth: 140 } },
    tooltip: { y: { formatter: (value: number) => money(value) } },
  }),
)

const inventoryByStore = computed(() =>
  (report.value?.inventory_by_store ?? [])
    .map((row) => [row.name, num(row.stock_value)] as [string, number])
    .filter(([, value]) => value > 0),
)

const inventorySeries = computed(() => inventoryByStore.value.map(([, value]) => value))
const inventoryOptions = computed<ApexOptions>(() =>
  chartBase({
    chart: { type: 'donut', fontFamily: 'Segoe UI, Tahoma, sans-serif', toolbar: { show: false } },
    labels: inventoryByStore.value.map(([name]) => name),
    colors: COLORS,
    plotOptions: { pie: { donut: { size: '62%' } } },
    tooltip: { y: { formatter: (value: number) => money(value) } },
  }),
)

const supplierSeries = computed(() => [
  { name: 'المشتريات', data: (report.value?.suppliers ?? []).map((row) => num(row.total)) },
])
const supplierOptions = computed<ApexOptions>(() =>
  chartBase({
    chart: { type: 'bar', fontFamily: 'Segoe UI, Tahoma, sans-serif', toolbar: { show: false } },
    colors: ['#24362d'],
    plotOptions: { bar: { borderRadius: 8, columnWidth: '48%' } },
    xaxis: { categories: (report.value?.suppliers ?? []).map((row) => row.name) },
    yaxis: { labels: { formatter: (value: number) => money(value) } },
  }),
)
</script>

<template>
  <PageHeader title="التقارير" lede="نتيجة الفترة، ثم أداء كل صنف ومورد. قيمة المخزون هي وضع الرف الآن." />
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <label>من <input v-model="start" type="date" class="rounded-lg border border-line px-3 py-2" /></label>
    <label>إلى <input v-model="end" type="date" class="rounded-lg border border-line px-3 py-2" /></label>
    <button class="rounded-full bg-forest px-4 py-2 text-[#f6f1e7]" type="button" @click="load">تحديث</button>
    <button
      class="rounded-full border border-forest px-4 py-2 text-forest"
      type="button"
      :disabled="!report || Boolean(exporting)"
      @click="saveExcel"
    >
      تصدير Excel
    </button>
    <button
      class="rounded-full border border-forest px-4 py-2 text-forest"
      type="button"
      :disabled="!report || Boolean(exporting)"
      @click="savePdf"
    >
      تصدير PDF
    </button>
  </div>
  <p v-if="error" class="text-bad">{{ error }}</p>
  <UiSkeleton v-if="loading" :charts="true" />
  <ExportProgress
    v-if="exporting"
    :title="exporting === 'pdf' ? 'تصدير PDF' : 'تصدير Excel'"
    :label="exportLabel"
    :percent="exportPercent"
    @cancel="cancelExport"
  />
  <div v-if="report && !loading" ref="printRoot" class="space-y-6">
  <div data-pdf-skip class="grid gap-4 md:grid-cols-4">
    <StatCard title="الفواتير" :value="String(report.pnl.sale_count)" :note="`متوسط ${money(report.average_sale)}`" />
    <StatCard title="الوحدات المباعة" :value="qty(report.pnl.units_sold)" />
    <StatCard title="هامش مجمل" :value="pct(report.pnl.gross_margin)" />
    <StatCard title="دوران المخزون" :value="report.sell_through ? `${report.sell_through}×` : '—'" />
  </div>
  <div data-pdf-block class="grid gap-4 lg:grid-cols-2">
    <section class="rounded-xl border border-line bg-card p-4">
      <h2 class="mb-3 font-semibold">الأرباح والخسائر</h2>
      <VueApexCharts ref="pnlChart" type="bar" height="280" :options="pnlOptions" :series="pnlSeries" />
    </section>
    <section class="rounded-xl border border-line bg-card p-4">
      <h2 class="mb-3 font-semibold">توزيع المصروفات</h2>
      <VueApexCharts v-if="expenseSeries.length" ref="expenseChart" type="donut" height="280" :options="expenseOptions" :series="expenseSeries" />
      <p v-else class="py-16 text-center text-muted">لا توجد مصروفات في هذه الفترة.</p>
    </section>
  </div>
  <div data-pdf-block class="grid gap-4 lg:grid-cols-2">
    <section class="rounded-xl border border-line bg-card p-4">
      <h2 class="mb-3 font-semibold">أداء الأصناف</h2>
      <VueApexCharts v-if="topProducts.length" ref="productChart" type="bar" height="280" :options="productOptions" :series="productSeries" />
      <p v-else class="py-16 text-center text-muted">لا توجد مبيعات أصناف في هذه الفترة.</p>
    </section>
    <section class="rounded-xl border border-line bg-card p-4">
      <h2 class="mb-3 font-semibold">قيمة المخزون حسب الفرع</h2>
      <VueApexCharts v-if="inventorySeries.length" ref="inventoryChart" type="donut" height="280" :options="inventoryOptions" :series="inventorySeries" />
      <p v-else class="py-16 text-center text-muted">لا توجد قيمة مخزون للعرض.</p>
    </section>
  </div>
  <section v-if="report.suppliers.length" data-pdf-block class="rounded-xl border border-line bg-card p-4">
    <h2 class="mb-3 font-semibold">المشتريات حسب المورد</h2>
    <VueApexCharts ref="supplierChart" type="bar" height="260" :options="supplierOptions" :series="supplierSeries" />
  </section>
  <ReportFold
    data-pdf-block
    title="الأرباح والخسائر"
    :count="pnlRows.length"
    :open="folds.pnl"
    :loading="foldLoading.pnl"
    @toggle="toggleFold('pnl')"
  >
    <template #loading>
      <TableSkeleton :columns="3" :rows="6" />
    </template>
    <table class="ledger">
      <thead>
        <tr>
          <th>البند</th>
          <th>المبلغ</th>
          <th>النسبة</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in pnlView" :key="row.name" :class="row.strong ? 'bg-[#f4ead4] font-bold' : ''">
          <td class="clip" :title="row.name">{{ row.name }}</td>
          <td class="num">{{ row.amount }}</td>
          <td>{{ row.ratio }}</td>
        </tr>
      </tbody>
    </table>
    <p class="mt-3 text-muted">مشتريات هذه الفترة {{ money(report.pnl.purchases) }}. هذا المبلغ مخزون إلى أن تُباع البضاعة.</p>
    <TablePager
      v-if="!captureAll"
      :page="pnlCur"
      :page-count="pnlCount"
      :shown="pnlView.length"
      :total="pnlTotal"
      v-model:page-size="pnlPageSize"
      @go="goPnl"
    />
  </ReportFold>
  <ReportFold
    data-pdf-block
    title="أداء الأصناف"
    :count="report.counts?.products ?? 0"
    :open="folds.products"
    :loading="foldLoading.products || productLoading"
    @toggle="toggleFold('products')"
  >
    <template #loading>
      <TableSkeleton :columns="8" />
    </template>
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
        <tr
          v-for="row in productView"
          :key="row.sku || row.name"
          class="cursor-pointer"
          @click="peekTitle = productLabel(row); peekFields = [
            { label: 'الاسم', value: productLabel(row) },
            { label: 'الكمية', value: `${qty(row.quantity)} ${row.unit}` },
            { label: 'الإيراد', value: money(row.revenue) },
            { label: 'التكلفة', value: money(row.cogs) },
            { label: 'الربح', value: money(row.gross_profit) },
            { label: 'الهامش', value: pct(row.margin) },
            { label: 'نسبة المبيعات', value: pct(row.share) },
          ]"
        >
          <td class="clip" :title="productLabel(row)">{{ productLabel(row) }}</td>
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
    <TablePager
      v-if="!captureAll"
      :page="productCur"
      :page-count="productCount"
      :shown="productView.length"
      :total="productTotal"
      v-model:page-size="productPageSize"
      @go="goProducts"
    />
  </ReportFold>
  <ReportFold
    v-if="report.counts?.suppliers"
    data-pdf-block
    title="الموردون"
    :count="report.counts?.suppliers ?? 0"
    :open="folds.suppliers"
    :loading="foldLoading.suppliers || supplierLoading"
    @toggle="toggleFold('suppliers')"
  >
    <template #loading>
      <TableSkeleton :columns="3" :rows="6" />
    </template>
    <table class="ledger">
      <thead>
        <tr>
          <th>المورد</th>
          <th>الطلبات</th>
          <th>الإجمالي</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in supplierView"
          :key="row.name"
          class="cursor-pointer"
          @click="peekTitle = row.name; peekFields = [
            { label: 'المورد', value: row.name },
            { label: 'الطلبات', value: String(row.orders) },
            { label: 'الإجمالي', value: money(row.total) },
          ]"
        >
          <td class="clip" :title="row.name">{{ row.name }}</td>
          <td class="num">{{ row.orders }}</td>
          <td class="num">{{ money(row.total) }}</td>
        </tr>
      </tbody>
    </table>
    <TablePager
      v-if="!captureAll"
      :page="supplierCur"
      :page-count="supplierCount"
      :shown="supplierView.length"
      :total="supplierTotal"
      v-model:page-size="supplierPageSize"
      @go="goSuppliers"
    />
  </ReportFold>
  <ReportFold
    data-pdf-block
    title="المخزون الحالي"
    :count="report.counts?.inventory ?? 0"
    :open="folds.inventory"
    :loading="foldLoading.inventory || inventoryLoading"
    @toggle="toggleFold('inventory')"
  >
    <template #loading>
      <TableSkeleton :columns="6" />
    </template>
    <table class="ledger">
      <thead>
        <tr>
          <th>الفرع</th>
          <th>الصنف</th>
          <th>الكمية</th>
          <th>الوحدة</th>
          <th>متوسط التكلفة</th>
          <th>قيمة المخزون</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="!inventoryView.length">
          <td colspan="6" class="text-center text-muted">لا توجد سجلات</td>
        </tr>
        <tr
          v-for="(row, index) in inventoryView"
          :key="index"
          class="cursor-pointer"
          @click="peekTitle = productLabel(row); peekFields = [
            { label: 'الفرع', value: row.store_name || '—' },
            { label: 'الصنف', value: productLabel(row) },
            { label: 'الكمية', value: `${qty(row.on_hand)} ${row.unit}` },
            { label: 'متوسط التكلفة', value: money(row.avg_cost) },
            { label: 'قيمة المخزون', value: money(row.stock_value) },
          ]"
        >
          <td class="clip">{{ row.store_name || '—' }}</td>
          <td class="clip" :title="productLabel(row)">{{ productLabel(row) }}</td>
          <td class="num">{{ qty(row.on_hand) }}</td>
          <td>{{ row.unit }}</td>
          <td class="num">{{ money(row.avg_cost) }}</td>
          <td class="num">{{ money(row.stock_value) }}</td>
        </tr>
      </tbody>
    </table>
    <TablePager
      v-if="!captureAll"
      :page="inventoryCur"
      :page-count="inventoryCount"
      :shown="inventoryView.length"
      :total="inventoryTotal"
      v-model:page-size="inventoryPageSize"
      @go="goInventory"
    />
  </ReportFold>
  <p :class="report.equation.balanced ? 'text-ok' : 'text-bad'">
    {{ report.equation.balanced ? 'الدفاتر متوازنة.' : `الدفاتر غير متوازنة بفارق ${money(report.equation.difference)}.` }}
  </p>
  </div>
  <RecordModal v-if="peekFields.length" :title="peekTitle" :fields="peekFields" @close="peekFields = []" />
</template>
