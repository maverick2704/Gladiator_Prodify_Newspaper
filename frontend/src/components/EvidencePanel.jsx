import { useEffect, useState } from 'react'
import { api } from '../api'
import { formatMetric, formatNumber, formatRange } from '../format'
import { metricInfo } from '../config/dashboard'

export default function EvidencePanel({ metric, section, startDate, endDate, sprintId, pointLabel, scope, source, teamId, onClose }) {
  const [tab, setTab] = useState('calculation')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const localRefs = source ? [source] : metric.sources || []
  const canPage = Boolean(section && metric.id)
  const period = section === 'weekly' ? formatRange(startDate, endDate) : section === 'sprint' ? `Sprint ${sprintId}` : section === 'snapshot' ? 'Latest snapshot' : ''
  const info = metricInfo(metric.id, section)
  useEffect(() => { setTab('calculation'); setPage(1); setSelected(null) }, [metric, section, startDate, endDate, sprintId, teamId])
  useEffect(() => {
    if (!canPage) return
    let active = true
    setLoading(true); setError('')
    const params = new URLSearchParams({ section, metric_id: metric.id, page: String(page), page_size: String(pageSize) })
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    if (sprintId != null) params.set('sprint_id', String(sprintId))
    if (pointLabel) params.set('point_label', pointLabel)
    if (teamId != null) params.set('team_id', String(teamId))
    api(`/evidence?${params}`).then(result => { if (active) setData(result) }).catch(err => { if (active) setError(err.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [canPage, section, metric.id, page, pageSize, startDate, endDate, sprintId, pointLabel, teamId])
  useEffect(() => { const escape = event => { if (event.key === 'Escape') onClose() }; window.addEventListener('keydown', escape); return () => window.removeEventListener('keydown', escape) }, [onClose])
  useEffect(() => {
    if (!selected) return
    let active = true
    api(`/sources/${encodeURIComponent(selected.id)}`).then(result => { if (active) setSelected({ ...selected, record: result.record }) }).catch(err => { if (active) setSelected({ ...selected, error: err.message }) })
    return () => { active = false }
  }, [selected?.id])
  const refs = canPage ? data?.records || [] : localRefs.slice((page - 1) * pageSize, page * pageSize)
  const total = canPage ? data?.total || 0 : localRefs.length
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const goPage = next => { setSelected(null); setPage(next) }
  return <div className="drawer-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}><section className="evidence-drawer" role="dialog" aria-modal="true" aria-label={`Evidence for ${metric.name}`}><div className="drawer-head"><div><p className="eyebrow">Source evidence</p><h2>{metric.name}</h2><p>{period}{period && scope ? ' · ' : ''}{scope}</p></div><button onClick={onClose} aria-label="Close evidence">×</button></div>
    {selected ? <div className="drawer-body"><button className="subtle-button" onClick={() => setSelected(null)}>← Back to evidence</button><h3 className="mt-heading">Source record</h3>{selected.error && <p role="alert" className="error-box">{selected.error}</p>}{!selected.record && !selected.error && <p role="status">Loading record…</p>}{selected.record && <dl className="record-grid">{Object.entries(selected.record).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{value == null ? '—' : String(value)}</dd></div>)}</dl>}</div> : <><div className="drawer-tabs" role="tablist"><button role="tab" aria-selected={tab === 'calculation'} onClick={() => setTab('calculation')}>How it is calculated</button><button role="tab" aria-selected={tab === 'technical'} onClick={() => setTab('technical')}>Technical details</button></div><div className="drawer-body"><div className="drawer-value"><strong>{metric.value == null ? 'Record' : formatMetric(metric)}</strong><span>{metric.name}</span></div>{tab === 'calculation' ? <div className="drawer-copy"><h3>What this means</h3><p>{info.definition}</p><h3>Calculation</h3><p>{metric.detail || info.method}</p><p><b>Scope:</b> {scope || 'Authorized reporting scope'}{period ? ` · ${period}` : ''}</p>{data?.calculation && <><p><b>Eligible records:</b> {formatNumber(data.calculation.eligible_count)}</p>{data.calculation.sum != null && <p><b>Sum of eligible values:</b> {formatNumber(data.calculation.sum)}{metric.unit === '%' ? ' percentage points' : metric.unit ? ` ${metric.unit}` : ''}{['pr_cycle', 'pr_rework', 'pr_size', 'pr_pickup', 'pr_review'].includes(metric.id) && ` ÷ ${data.calculation.eligible_count} eligible records`}</p>}{data.calculation.numerator != null && <p><b>Numerator / denominator:</b> {formatNumber(data.calculation.numerator)} / {formatNumber(data.calculation.denominator)}{data.calculation.denominator ? ' × 100' : ' (no valid denominator)'}</p>}{data.calculation.excluded_count > 0 && <p><b>Excluded missing values:</b> {data.calculation.excluded_count}</p>}</>}{metric.coverage && <p>{metric.coverage}</p>}</div> : <div className="drawer-copy"><h3>Technical details</h3><dl className="technical-list"><dt>Source field</dt><dd>{metric.source || 'See contributing records'}</dd><dt>Aggregation</dt><dd>{info.method}</dd><dt>Measure type</dt><dd>{metric.kind || 'Recorded'}</dd><dt>Status</dt><dd>{metric.status || 'Available'}</dd></dl></div>}
      <div className="evidence-table-head"><h3>Contributing records</h3><label>Rows per page <select value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); setPage(1) }}>{[10, 25, 50].map(n => <option key={n}>{n}</option>)}</select></label></div>{loading && <p role="status">Loading evidence…</p>}{error && <p role="alert" className="error-box">{error}</p>}{!loading && !error && (refs.length ? <div className="evidence-rows">{refs.map(ref => <button key={ref.id} onClick={() => setSelected(ref)}><span><strong>{ref.label || ref.record}</strong><small>{ref.contribution != null ? `Contribution: ${formatNumber(ref.contribution)} · ` : ''}{tab === 'technical' ? `${ref.file} · ${ref.record}` : 'Select to inspect source'}</small></span><b aria-hidden="true">›</b></button>)}</div> : <p className="empty-chart">No source records are available.</p>)}<div className="pagination"><span>Showing {total ? (page - 1) * pageSize + 1 : 0}–{Math.min(page * pageSize, total)} of {total}</span><div><button disabled={page <= 1} onClick={() => goPage(page - 1)}>Previous</button>{Array.from({ length: Math.min(5, pages) }, (_, i) => Math.max(1, Math.min(pages - 4, page - 2)) + i).map(n => <button key={n} aria-current={page === n ? 'page' : undefined} onClick={() => goPage(n)}>{n}</button>)}<button disabled={page >= pages} onClick={() => goPage(page + 1)}>Next</button></div></div></div></>}
  </section></div>
}
