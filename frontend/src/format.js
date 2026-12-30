export function formatDate(date, options = { day: 'numeric', month: 'short', year: 'numeric' }) {
  if (!date) return '—'
  const value = new Date(`${String(date).slice(0, 10)}T12:00:00Z`)
  return Number.isNaN(value.getTime()) ? String(date) : new Intl.DateTimeFormat('en-GB', { ...options, timeZone: 'UTC' }).format(value)
}

export function formatRange(start, end) {
  if (!start || !end) return '—'
  const first = formatDate(start, { day: 'numeric', month: 'short' })
  const last = formatDate(end, { day: 'numeric', month: 'short' })
  return first.split(' ')[1] === last.split(' ')[1] ? `${first.split(' ')[0]}–${last}` : `${first}–${last}`
}

export function formatNumber(value) {
  return new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 }).format(value)
}

export function formatMetric(metric) {
  if (metric?.value == null) return 'No data'
  if (Array.isArray(metric.value)) return `${formatNumber(metric.value.length)} records`
  if (typeof metric.value === 'object') return 'View details'
  const value = Number(metric.value)
  if (!Number.isNaN(value) && metric.unit === '%') return `${formatNumber(value)}%`
  if (!Number.isNaN(value) && (metric.unit === '$' || metric.unit === 'USD')) return `${value < 0 ? '-' : value > 0 && metric.id === 'spending_change' ? '+' : ''}$${formatNumber(Math.abs(value))}`
  if (!Number.isNaN(value) && metric.unit === 'hours') return `${formatNumber(value)} h`
  if (!Number.isNaN(value)) return `${formatNumber(value)}${metric.unit ? ` ${metric.unit}` : ''}`
  return String(metric.value)
}

export function shortLabel(metric) {
  const labels = {
    assigned_completed: 'Assigned completions', completed_count: 'Completed items',
    completed_points: 'Completed points', stories: 'User stories', tasks: 'Tasks',
    features: 'Features', late_features: 'Late features', upcoming_targeted: 'Open targets',
    upcoming_assigned: 'Open assigned targets', prs_created: 'PRs created',
    prs_merged: 'PRs merged', prs_combined: 'PRs created / merged', pr_cycle: 'Cycle time', pr_rework: 'Rework rate',
    tokens: 'Copilot tokens', spending: 'Copilot net spend', spending_change: 'Spend change',
    committed_points: 'Committed', capacity: 'Capacity', achievement: 'Achievement',
    copilot_contribution: 'AI contribution',
  }
  return labels[metric.id] || metric.name
}

export function cleanStory(text) {
  const value = String(text || '')
  const overdue = value.match(/^Open item past target (\d{4}-\d{2}-\d{2}): (.*)$/i)
  if (overdue) return `${overdue[2]} — target ${formatDate(overdue[1], { day: 'numeric', month: 'short' })}`
  return value.replace(/^(Completed:|Merged PR #|Target )\s*/i, (match) => match.startsWith('Merged') ? 'PR #' : '')
}

export const roleNames = { CXO: 'CXO', PM: 'Product Manager', DEVOPS: 'DevOps', SM: 'Scrum Master', TEAM: 'Agile Team' }
