import type { Preferences, RecommendResponse } from '../types'

/** Empty in local dev so Vite proxy can forward `/recommend` and `/meta`. */
const API_BASE = import.meta.env.VITE_API_URL?.replace(/\/$/, '') ?? ''

function apiUrl(path: string): string {
  return `${API_BASE}${path}`
}

async function readError(response: Response): Promise<string> {
  try {
    const payload = await response.json()
    const detail = payload?.detail ?? payload?.message
    if (Array.isArray(detail)) {
      return detail.map((d) => d.msg || JSON.stringify(d)).join(' ')
    }
    if (detail) return String(detail)
  } catch {
    // ignore parse errors
  }
  return `Request failed (${response.status}).`
}

export async function fetchLocations(): Promise<string[]> {
  const response = await fetch(apiUrl('/meta/locations'))
  if (!response.ok) return []
  const data = await response.json()
  return data.items || []
}

export async function fetchCuisines(): Promise<string[]> {
  const response = await fetch(apiUrl('/meta/cuisines'))
  if (!response.ok) return []
  const data = await response.json()
  return data.items || []
}

export async function recommend(
  prefs: Preferences,
  signal?: AbortSignal,
): Promise<RecommendResponse> {
  const response = await fetch(apiUrl('/recommend'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(prefs),
    signal,
  })

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}
