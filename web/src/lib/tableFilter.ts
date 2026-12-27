export function haystack(...parts: (string | number | null | undefined)[]): string {
  return parts
    .map((part) => String(part ?? '').trim().toLowerCase())
    .filter(Boolean)
    .join(' ')
}

export function matchesQuery(query: string, ...parts: (string | number | null | undefined)[]): boolean {
  const needle = query.trim().toLowerCase()
  if (!needle) return true
  return haystack(...parts).includes(needle)
}

export function matchesChoice(selected: string, actual: string | number | null | undefined): boolean {
  if (!selected) return true
  return String(actual ?? '') === selected
}

export function matchesDateRange(value: string, from: string, to: string): boolean {
  if (from && value < from) return false
  if (to && value > to) return false
  return true
}

export function matchesAmount(value: string | number, min: string, max: string): boolean {
  const amount = Number(value)
  if (!Number.isFinite(amount)) return !min && !max
  if (min !== '' && amount < Number(min)) return false
  if (max !== '' && amount > Number(max)) return false
  return true
}

export function uniqueSorted(values: (string | null | undefined)[]): string[] {
  return [...new Set(values.map((value) => String(value ?? '').trim()).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, 'ar'),
  )
}
