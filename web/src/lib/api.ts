export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function token(): string | null {
  return localStorage.getItem('anas_token')
}

export function setToken(value: string | null): void {
  if (value) localStorage.setItem('anas_token', value)
  else localStorage.removeItem('anas_token')
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (!(init.body instanceof FormData) && !headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json')
  }
  const current = token()
  if (current) headers.set('Authorization', `Bearer ${current}`)
  const response = await fetch(path, { ...init, headers })
  const text = await response.text()
  let data: unknown = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = { detail: text }
    }
  }
  if (!response.ok) {
    const detail =
      typeof data === 'object' && data && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : `خطأ ${response.status}`
    if (response.status === 401) setToken(null)
    throw new ApiError(response.status, detail)
  }
  return data as T
}

export type Page<T> = {
  items: T[]
  total: number
  page: number
  page_size: number
  facets?: Record<string, string[]>
}

export function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

function count(value: unknown, fallback: number): number {
  const amount = Number(value)
  return Number.isFinite(amount) ? amount : fallback
}

export function asPage<T>(data: unknown): Page<T> {
  if (Array.isArray(data)) {
    return { items: data as T[], total: data.length, page: 1, page_size: data.length || 10 }
  }
  const row = (data ?? {}) as Record<string, unknown>
  const rawItems = row.items ?? row.rows
  const items = Array.isArray(rawItems) ? (rawItems as T[]) : []
  const page = Math.max(1, count(row.page, 1))
  const pageSize = Math.max(1, count(row.page_size, items.length || 10))
  const hasTotal = row.total !== undefined && row.total !== null && row.total !== ''
  const loaded = (page - 1) * pageSize + items.length
  const total = hasTotal
    ? count(row.total, items.length)
    : items.length < pageSize
      ? loaded
      : loaded + 1
  const facets =
    row.facets && typeof row.facets === 'object' && !Array.isArray(row.facets)
      ? (row.facets as Record<string, string[]>)
      : undefined
  return { items, total, page, page_size: pageSize, facets }
}

function withParams(path: string, params: Record<string, string | number | boolean | undefined | null>): string {
  const url = new URL(path, 'http://local.invalid')
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') url.searchParams.delete(key)
    else url.searchParams.set(key, String(value))
  }
  url.searchParams.delete('lookup')
  return `${url.pathname}${url.search}`
}

export function itemsOf<T>(data: T[] | Page<T> | unknown): T[] {
  return asPage<T>(data).items
}

export async function getItems<T>(path: string): Promise<T[]> {
  const data = await get<T[] | Page<T>>(path)
  if (Array.isArray(data)) return data
  const first = asPage<T>(data)
  if (first.total <= first.items.length) return first.items
  return allPages<T>((page, pageSize) => withParams(path, { page, page_size: pageSize }), 500)
}

export async function getPage<T>(path: string): Promise<Page<T>> {
  return asPage<T>(await get<T[] | Page<T>>(path))
}

export async function allPages<T>(
  path: (page: number, pageSize: number) => string,
  pageSize = 500,
): Promise<T[]> {
  const items: T[] = []
  let page = 1
  while (true) {
    const result = asPage<T>(await get<Page<T>>(path(page, pageSize)))
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) break
    page += 1
  }
  return items
}

export const get = <T>(path: string) => api<T>(path)
export const post = <T>(path: string, body: unknown) =>
  api<T>(path, { method: 'POST', body: JSON.stringify(body) })
export const patch = <T>(path: string, body: unknown) =>
  api<T>(path, { method: 'PATCH', body: JSON.stringify(body) })
export const del = <T>(path: string) => api<T>(path, { method: 'DELETE' })
