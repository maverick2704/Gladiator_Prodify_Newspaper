const API_ROOT = import.meta.env.VITE_API_BASE_URL || ''

export async function api(path, options = {}) {
  const response = await fetch(`${API_ROOT}/api/v1${path}`, {
    credentials: 'include',
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
  })
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      detail = typeof body.detail === 'string' ? body.detail : detail
    } catch { /* An error response may not contain JSON. */ }
    const error = new Error(detail)
    error.status = response.status
    throw error
  }
  if (response.status === 204) return null
  return response.json()
}

export async function exportHtml(query = '') {
  const response = await fetch(`${API_ROOT}/api/v1/newspaper/export${query}`, { credentials: 'include' })
  if (!response.ok) {
    const error = new Error(`Export failed (${response.status})`)
    error.status = response.status
    throw error
  }
  return response.text()
}

export function queryFor(teamId, asOf) {
  const params = new URLSearchParams()
  if (teamId != null) params.set('team_id', String(teamId))
  if (asOf) params.set('as_of', asOf)
  const query = params.toString()
  return query ? `?${query}` : ''
}
