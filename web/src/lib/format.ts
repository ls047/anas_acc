const MONTHS = [
  'يناير',
  'فبراير',
  'مارس',
  'أبريل',
  'مايو',
  'يونيو',
  'يوليو',
  'أغسطس',
  'سبتمبر',
  'أكتوبر',
  'نوفمبر',
  'ديسمبر',
]

export const STATUS: Record<string, string> = {
  ok: 'متوفر',
  low: 'منخفض',
  out: 'نافد',
  inactive: 'متوقف',
}

export function money(value: string | number | null | undefined, symbol = '$'): string {
  if (value === null || value === undefined || value === '') return '—'
  const amount = Number(value)
  if (Number.isNaN(amount)) return String(value)
  const sign = amount < 0 ? '-' : ''
  return `${sign}${symbol}${Math.abs(amount).toFixed(2)}`
}

export function qty(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const amount = Number(value)
  if (Number.isNaN(amount)) return String(value)
  return String(amount)
}

export function pct(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  return `${Number(value).toFixed(1)}%`
}

export function arabicDate(value: string | null | undefined): string {
  if (!value) return '—'
  const day = new Date(`${value}T00:00:00`)
  if (Number.isNaN(day.getTime())) return value
  return `${day.getDate()} ${MONTHS[day.getMonth()]} ${day.getFullYear()}`
}

export function productLabel(item: { name: string; color?: string; size?: string }): string {
  return [item.name, item.color, item.size].filter(Boolean).join(' · ')
}

export function today(): string {
  return new Date().toISOString().slice(0, 10)
}

export function monthStart(): string {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-01`
}
