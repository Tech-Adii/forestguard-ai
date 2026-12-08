import { useEffect, useState } from 'react'
import type { Filters } from './types'

const BASE = (import.meta.env.VITE_API_ORIGIN || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message)
  }
}

export function withQuery(path: string, filters: Filters) {
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== ''))
  return query.size ? path + '?' + query : path
}

async function request(path: string, token?: string | null, options: RequestInit = {}) {
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', 'Bearer ' + token)
  if (options.body) headers.set('Content-Type', 'application/json')
  let response: Response
  try {
    response = await fetch(BASE + '/api' + path, { ...options, headers })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError('The ForestGuard API is unreachable. Check that the backend is running.', 0)
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(body?.error?.message || 'Request failed (' + response.status + ').', response.status)
  }
  return response
}

export async function api<T>(path: string, token?: string | null, options?: RequestInit): Promise<T> {
  return (await request(path, token, options)).json()
}

export async function download(id: string, format: 'csv' | 'json' | 'geojson' | 'patches', token?: string | null) {
  const response = await request('/analyses/' + encodeURIComponent(id) + '/export?format=' + format, token)
  const href = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = href
  link.download = 'forestguard-' + id + '.' + (format === 'patches' ? 'patches.geojson' : format)
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(href), 1000)
}

export function useApi<T>(path: string | null, token?: string | null, refreshMs?: number) {
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<{ path: string; token?: string | null; data?: T; error?: string }>()
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    setState(undefined)
    let timer: number | undefined
    async function load(currentPath: string) {
      try {
        const data = await api<T>(currentPath, token, { signal: controller.signal })
        if (!controller.signal.aborted) setState({ path: currentPath, token, data })
      } catch (error) {
        if (!controller.signal.aborted) setState({ path: currentPath, token, error: (error as Error).message })
      } finally {
        if (refreshMs && !controller.signal.aborted) timer = window.setTimeout(() => load(currentPath), refreshMs)
      }
    }
    void load(path)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [path, token, attempt, refreshMs])
  const entry = state?.path === path && state?.token === token ? state : undefined
  return { data: entry?.data, error: entry?.error, loading: !!path && !entry, retry: () => setAttempt(n => n + 1) }
}
