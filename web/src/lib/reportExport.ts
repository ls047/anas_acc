import ExcelJS from 'exceljs'
import { toCanvas } from 'html-to-image'
import { jsPDF } from 'jspdf'
import { money, pct } from './format'

export type ReportExport = {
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
  inventory: {
    name: string
    store_name?: string
    size?: string
    color?: string
    on_hand: string
    unit: string
    avg_cost: string
    stock_value: string
  }[]
  equation: { balanced: boolean; difference: string }
  average_sale: string | null
  sell_through: string | null
}

export type ChartShot = { title: string; imgURI: string }

export type ExportControl = {
  signal?: AbortSignal
  onProgress?: (percent: number, label: string) => void
}

export class ExportCancelled extends Error {
  constructor() {
    super('cancelled')
    this.name = 'ExportCancelled'
  }
}

function throwIfAborted(control?: ExportControl): void {
  if (control?.signal?.aborted) throw new ExportCancelled()
}

async function note(control: ExportControl | undefined, percent: number, label: string): Promise<void> {
  throwIfAborted(control)
  control?.onProgress?.(Math.max(0, Math.min(100, percent)), label)
  await new Promise((resolve) => window.setTimeout(resolve, 0))
}

function download(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

function n(value: string | number | null | undefined): number {
  const amount = Number(value)
  return Number.isFinite(amount) ? amount : 0
}

function dataUrlToBuffer(dataUrl: string): Uint8Array {
  const base64 = dataUrl.split(',')[1] ?? ''
  const binary = atob(base64)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i)
  return bytes
}

function styleHeaderCell(cell: ExcelJS.Cell): void {
  cell.font = { bold: true, color: { argb: 'FFF6F1E7' } }
  cell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF24362D' } }
  cell.alignment = { horizontal: 'right', vertical: 'middle', wrapText: true }
}

function writeTable(
  sheet: ExcelJS.Worksheet,
  startRow: number,
  startCol: number,
  headers: string[],
  rows: (string | number)[][],
): number {
  const header = sheet.getRow(startRow)
  header.height = 22
  headers.forEach((title, index) => {
    const cell = header.getCell(startCol + index)
    cell.value = title
    styleHeaderCell(cell)
  })
  rows.forEach((values, rowIndex) => {
    const row = sheet.getRow(startRow + 1 + rowIndex)
    values.forEach((value, colIndex) => {
      const cell = row.getCell(startCol + colIndex)
      cell.value = value
      cell.alignment = { horizontal: 'right', vertical: 'middle' }
    })
  })
  return startRow + 1 + rows.length
}

function addChart(
  book: ExcelJS.Workbook,
  sheet: ExcelJS.Worksheet,
  shot: ChartShot | undefined,
  col: number,
  row: number,
): void {
  if (!shot) return
  const title = sheet.getRow(row).getCell(col + 1)
  title.value = shot.title
  title.font = { bold: true, size: 12, color: { argb: 'FF1B2C24' } }
  const imageId = book.addImage({
    buffer: dataUrlToBuffer(shot.imgURI) as unknown as ExcelJS.Buffer,
    extension: 'png',
  })
  sheet.addImage(imageId, {
    tl: { col, row: row },
    ext: { width: 440, height: 230 },
  })
}

async function snap(
  element: HTMLElement,
  control?: ExportControl,
  background = '#f3efe6',
): Promise<HTMLCanvasElement> {
  throwIfAborted(control)
  const overflow = element.style.overflow
  const maxHeight = element.style.maxHeight
  element.style.overflow = 'visible'
  element.style.maxHeight = 'none'
  try {
    return await toCanvas(element, {
      pixelRatio: 2,
      backgroundColor: background,
      cacheBust: false,
      skipAutoScale: true,
      style: {
        opacity: '1',
        transform: 'none',
      },
    })
  } finally {
    element.style.overflow = overflow
    element.style.maxHeight = maxHeight
  }
}

function fitSize(canvas: HTMLCanvasElement, maxW: number, maxH: number): { width: number; height: number } {
  let width = maxW
  let height = (canvas.height * width) / canvas.width
  if (height > maxH) {
    height = maxH
    width = (canvas.width * height) / canvas.height
  }
  return { width, height }
}

async function canvasesForBlock(
  block: HTMLElement,
  maxW: number,
  maxH: number,
  control?: ExportControl,
  range?: { from: number; to: number },
): Promise<{ canvas: HTMLCanvasElement; width: number; height: number }[]> {
  const table = block.querySelector('table')
  const first = await snap(block, control)
  const fitted = fitSize(first, maxW, maxH)
  const fullHeight = (first.height * maxW) / first.width
  if (!table || fullHeight <= maxH + 0.8) {
    if (range) await note(control, range.to, 'لقطة القسم')
    return [{ canvas: first, ...fitted }]
  }

  const host = document.createElement('div')
  host.style.cssText = `position:fixed;left:0;top:0;width:${block.offsetWidth}px;background:#f3efe6;z-index:-1;transform:translateX(-200vw);pointer-events:none`
  const clone = block.cloneNode(true) as HTMLElement
  host.append(clone)
  document.body.append(host)
  const body = clone.querySelector('tbody')
  const sourceRows = body ? [...body.querySelectorAll('tr')] : []
  const pieces: { canvas: HTMLCanvasElement; width: number; height: number }[] = []

  if (!body || sourceRows.length === 0) {
    host.remove()
    return [{ canvas: first, ...fitted }]
  }

  let start = 0
  try {
    while (start < sourceRows.length) {
      throwIfAborted(control)
      if (range) {
        const span = range.to - range.from
        await note(control, range.from + (start / sourceRows.length) * span, 'تقسيم الجداول')
      }
      let low = start + 1
      let high = sourceRows.length
      let best = start + 1
      while (low <= high) {
        const mid = Math.floor((low + high) / 2)
        body.replaceChildren(...sourceRows.slice(start, mid).map((row) => row.cloneNode(true)))
        const trial = await snap(clone, control)
        const trialH = (trial.height * maxW) / trial.width
        if (trialH <= maxH) {
          best = mid
          low = mid + 1
        } else {
          high = mid - 1
        }
      }
      body.replaceChildren(...sourceRows.slice(start, best).map((row) => row.cloneNode(true)))
      const canvas = await snap(clone, control)
      pieces.push({ canvas, ...fitSize(canvas, maxW, maxH) })
      start = best
    }
  } finally {
    host.remove()
  }
  return pieces
}

function pdfDate(iso: string): string {
  const [year, month, day] = iso.split('-')
  if (!year || !month || !day) return iso
  return `${day}/${month}/${year}`
}

function pdfPeriod(start: string, end: string): string {
  return `من ${pdfDate(start)} إلى ${pdfDate(end)}`
}

function offscreenHost(widthPx: number): HTMLDivElement {
  const host = document.createElement('div')
  host.style.cssText = `position:fixed;left:0;top:0;width:${widthPx}px;z-index:-1;transform:translateX(-200vw);pointer-events:none;direction:rtl;font-family:Tahoma,Segoe UI,sans-serif`
  return host
}

async function captureCover(
  start: string,
  end: string,
  widthPx: number,
  heightPx: number,
  control?: ExportControl,
): Promise<HTMLCanvasElement> {
  const host = offscreenHost(widthPx)
  host.innerHTML = `
    <div dir="rtl" style="direction:rtl;width:${widthPx}px;height:${heightPx}px;background:#1b2c24;color:#f6f1e7;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;box-sizing:border-box;padding:48px;font-family:Tahoma,Segoe UI,sans-serif">
      <p style="margin:0;font-size:20px;color:#d9d0c2">نظام محاسبي متكامل</p>
      <h1 style="margin:18px 0 0;font-size:64px;font-weight:700">حسابات أنس</h1>
      <div style="width:120px;height:3px;background:#a67c3d;margin:28px 0"></div>
      <h2 style="margin:0;font-size:32px;font-weight:600">تقرير الفترة</h2>
      <p style="margin:16px 0 0;font-size:20px;color:#efe8dc;white-space:nowrap">${pdfPeriod(start, end)}</p>
    </div>`
  document.body.append(host)
  const canvas = await snap(host.firstElementChild as HTMLElement, control, '#1b2c24')
  host.remove()
  return canvas
}

async function capturePdfHeader(
  start: string,
  end: string,
  widthPx: number,
  control?: ExportControl,
): Promise<HTMLCanvasElement> {
  const host = offscreenHost(widthPx)
  host.innerHTML = `
    <header style="background:#1b2c24;color:#f6f1e7;padding:12px 22px;border-radius:10px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;white-space:nowrap">
        <strong style="font-size:18px">حسابات أنس</strong>
        <span style="font-size:16px">تقرير الفترة</span>
        <span style="font-size:13px;color:#efe8dc;flex:0 0 auto">${pdfPeriod(start, end)}</span>
      </div>
    </header>`
  document.body.append(host)
  const canvas = await snap(host.firstElementChild as HTMLElement, control, '#1b2c24')
  host.remove()
  return canvas
}

async function captureStatusPage(
  balanced: boolean,
  difference: string,
  control?: ExportControl,
): Promise<HTMLCanvasElement> {
  const host = offscreenHost(1400)
  const ok = balanced
  const message = ok ? 'الدفاتر متوازنة.' : `الدفاتر غير متوازنة بفارق ${money(difference)}.`
  const color = ok ? '#1d6b43' : '#8e3030'
  const bg = ok ? '#e7f3ea' : '#f8e8e6'
  host.innerHTML = `
    <div style="width:1400px;height:780px;background:#f3efe6;display:flex;align-items:center;justify-content:center;box-sizing:border-box;padding:48px">
      <div style="width:920px;background:${bg};border:3px solid ${color};border-radius:24px;padding:56px 48px;text-align:center">
        <p style="margin:0;font-size:18px;color:#6f685f">حالة الدفاتر في نهاية التقرير</p>
        <p style="margin:22px 0 0;font-size:42px;font-weight:700;color:${color};line-height:1.4">${message}</p>
      </div>
    </div>`
  document.body.append(host)
  const canvas = await snap(host.firstElementChild as HTMLElement, control)
  host.remove()
  return canvas
}

export async function exportReportPdf(
  root: HTMLElement,
  filename: string,
  start: string,
  end: string,
  equation: { balanced: boolean; difference: string },
  control?: ExportControl,
): Promise<void> {
  const blocks = [...root.querySelectorAll<HTMLElement>('[data-pdf-block]')]
  const pdf = new jsPDF({ orientation: 'landscape', unit: 'mm', format: 'a4' })
  const pageW = pdf.internal.pageSize.getWidth()
  const pageH = pdf.internal.pageSize.getHeight()
  const margin = 8
  const maxW = pageW - margin * 2
  const footerH = 10
  const gap = 3
  const widthPx = Math.round(root.offsetWidth || 1100)

  await note(control, 4, 'غلاف التقرير')
  const coverCanvas = await captureCover(start, end, 1400, 990, control)
  await note(control, 10, 'ترويسة الصفحات')
  const headerCanvas = await capturePdfHeader(start, end, widthPx, control)
  await note(control, 16, 'صفحة الحالة')
  const statusCanvas = await captureStatusPage(equation.balanced, equation.difference, control)
  const headerImg = headerCanvas.toDataURL('image/png')
  const headerH = Math.min(16, (headerCanvas.height * maxW) / headerCanvas.width)

  const contentTop = margin + headerH + gap
  const contentBottom = pageH - margin - footerH
  const maxContentH = contentBottom - contentTop

  const stampFooter = (page: number, total: number) => {
    pdf.setPage(page)
    pdf.setFontSize(9)
    pdf.setTextColor(111, 104, 95)
    pdf.text(`${page} / ${total}`, pageW / 2, pageH - 5, { align: 'center' })
  }

  const startContentPage = () => {
    pdf.addPage()
    pdf.addImage(headerImg, 'PNG', margin, margin, maxW, headerH)
    return contentTop
  }

  pdf.setFillColor(27, 44, 36)
  pdf.rect(0, 0, pageW, pageH, 'F')
  pdf.addImage(coverCanvas.toDataURL('image/png'), 'PNG', 0, 0, pageW, pageH)

  let y = startContentPage()
  for (const [index, block] of blocks.entries()) {
    const from = 16 + (index / Math.max(blocks.length, 1)) * 74
    const to = 16 + ((index + 1) / Math.max(blocks.length, 1)) * 74
    await note(control, from, `القسم ${index + 1} من ${blocks.length}`)
    const pieces = await canvasesForBlock(block, maxW, maxContentH, control, { from, to })
    for (const piece of pieces) {
      const { width, height } = piece
      if (y + height > contentBottom - 0.5) {
        y = startContentPage()
      }
      const x = margin + (maxW - width)
      pdf.addImage(piece.canvas.toDataURL('image/png'), 'PNG', x, y, width, Math.min(height, contentBottom - y))
      y += height + gap
    }
  }

  pdf.addPage()
  pdf.addImage(headerImg, 'PNG', margin, margin, maxW, headerH)
  const statusFit = fitSize(statusCanvas, maxW, maxContentH)
  pdf.addImage(
    statusCanvas.toDataURL('image/png'),
    'PNG',
    margin + (maxW - statusFit.width) / 2,
    contentTop,
    statusFit.width,
    statusFit.height,
  )

  await note(control, 94, 'تجميع الصفحات')
  const total = pdf.getNumberOfPages()
  for (let page = 1; page <= total; page += 1) stampFooter(page, total)
  throwIfAborted(control)
  download(pdf.output('blob'), filename)
  await note(control, 100, 'اكتمل التصدير')
}

export async function exportReportExcel(input: {
  start: string
  end: string
  report: ReportExport
  charts: ChartShot[]
  filename: string
  control?: ExportControl
}): Promise<void> {
  const { report, control } = input
  await note(control, 20, 'إنشاء ورقة العمل')
  const book = new ExcelJS.Workbook()
  book.creator = 'حسابات أنس'
  book.created = new Date()

  const sheet = book.addWorksheet('التقرير', { views: [{ rightToLeft: true }] })
  for (let col = 1; col <= 18; col += 1) sheet.getColumn(col).width = 14
  sheet.getColumn(1).width = 26
  sheet.getColumn(10).width = 26

  const title = sheet.getRow(1).getCell(1)
  title.value = `حسابات أنس — تقرير ${input.start} إلى ${input.end}`
  title.font = { bold: true, size: 16, color: { argb: 'FF1B2C24' } }
  sheet.mergeCells(1, 1, 1, 16)

  const byTitle = new Map(input.charts.map((shot) => [shot.title, shot]))
  const pnlChart = byTitle.get('الأرباح والخسائر')
  const expenseChart = byTitle.get('توزيع المصروفات')
  const productChart = byTitle.get('أداء الأصناف')
  const inventoryChart = byTitle.get('قيمة المخزون حسب الفرع')
  const supplierChart = byTitle.get('المشتريات حسب المورد')

  const chartRows = 14
  let cursor = 3

  await note(control, 40, 'إدراج الرسوم والجداول')
  addChart(book, sheet, pnlChart, 0, cursor - 1)
  addChart(book, sheet, expenseChart, 9, cursor - 1)
  cursor += chartRows
  const pnlRows: (string | number)[][] = [
    ['المبيعات', n(report.pnl.revenue), ''],
    ['تكلفة البضاعة المباعة', n(report.pnl.cogs), ''],
    ['مجمل الربح', n(report.pnl.gross_profit), pct(report.pnl.gross_margin)],
    ['تالف المخزون', n(report.pnl.write_offs), ''],
    ...report.pnl.expenses.map((row) => [row.category, n(row.amount)] as (string | number)[]),
    ['المصروفات التشغيلية', n(report.pnl.expense_total), ''],
    ['صافي الربح', n(report.pnl.net_profit), pct(report.pnl.net_margin)],
    ['مشتريات الفترة', n(report.pnl.purchases), ''],
    ['عدد الفواتير', report.pnl.sale_count, ''],
    ['الوحدات المباعة', n(report.pnl.units_sold), ''],
    ['متوسط الفاتورة', n(report.average_sale), ''],
    ['دوران المخزون', report.sell_through ?? '—', ''],
    ['توازن الدفاتر', report.equation.balanced ? 'متوازنة' : 'غير متوازنة', money(report.equation.difference)],
  ]
  const expenseRows = [
    ...report.pnl.expenses.map((row) => [row.category, n(row.amount)] as (string | number)[]),
    ...(n(report.pnl.write_offs) ? [['تالف المخزون', n(report.pnl.write_offs)] as (string | number)[]] : []),
  ]
  const pnlEnd = writeTable(sheet, cursor, 1, ['البند', 'المبلغ', 'النسبة'], pnlRows)
  const expenseEnd = expenseRows.length
    ? writeTable(sheet, cursor, 10, ['المصروف', 'المبلغ'], expenseRows)
    : cursor
  cursor = Math.max(pnlEnd, expenseEnd) + 3

  await note(control, 65, 'جداول الأصناف والمخزون')
  addChart(book, sheet, productChart, 0, cursor - 1)
  addChart(book, sheet, inventoryChart, 9, cursor - 1)
  cursor += chartRows
  const productRows = report.products.map((row) => [
    row.name,
    n(row.quantity),
    row.unit,
    n(row.revenue),
    n(row.cogs),
    n(row.gross_profit),
    pct(row.margin),
    pct(row.share),
  ])
  const inventoryRows = report.inventory.map((row) => [
    row.store_name || '—',
    row.name,
    n(row.on_hand),
    row.unit,
    n(row.avg_cost),
    n(row.stock_value),
  ])
  const productEnd = writeTable(
    sheet,
    cursor,
    1,
    ['الاسم', 'الكمية', 'الوحدة', 'الإيراد', 'التكلفة', 'الربح', 'الهامش', 'الحصة'],
    productRows,
  )
  const inventoryEnd = writeTable(
    sheet,
    cursor,
    10,
    ['الفرع', 'الصنف', 'الكمية', 'الوحدة', 'التكلفة', 'القيمة'],
    inventoryRows,
  )
  cursor = Math.max(productEnd, inventoryEnd) + 3

  addChart(book, sheet, supplierChart, 0, cursor - 1)
  cursor += chartRows
  const supplierRows = report.suppliers.map((row) => [row.name, row.orders, n(row.total)])
  writeTable(sheet, cursor, 1, ['المورد', 'الطلبات', 'الإجمالي'], supplierRows)

  await note(control, 88, 'حفظ الملف')
  throwIfAborted(control)
  const buffer = await book.xlsx.writeBuffer()
  throwIfAborted(control)
  download(
    new Blob([new Uint8Array(buffer as ArrayBuffer)], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    }),
    input.filename,
  )
  await note(control, 100, 'اكتمل التصدير')
}
