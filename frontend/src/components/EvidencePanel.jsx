import { useEffect, useState } from 'react'
import { api } from '../api'
import { formatMetric } from '../format'

const PAGE_SIZE = 5

function RecordDetails({ reference, onBack }) {
  const [record, setRecord] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api(`/sources/${encodeURIComponent(reference.id)}`).then(result => { if (active) setRecord(result.record) }).catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [reference])
  return <div className="mt-5">
    <button className="text-sm font-semibold text-[#5145ec]" onClick={onBack}>← Back to evidence</button>
    <h3 className="mt-4 text-xl font-semibold">Raw source record</h3>
    <p className="mt-1 text-sm text-[#66718d]">{reference.file} · {reference.record}</p>
    {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
    {!record && !error && <p className="mt-4 text-sm text-[#66718d]">Loading record…</p>}
    {record && <dl className="mt-5 divide-y divide-[#e2e4f1] rounded-lg border border-[#d9ddef] bg-white px-4">{Object.entries(record).map(([key, value]) => <div key={key} className="grid gap-1 py-3 text-sm sm:grid-cols-[180px_1fr]"><dt className="font-semibold text-[#5b6785]">{key.replaceAll('_', ' ')}</dt><dd className="break-words">{value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}</dl>}
  </div>
}

export default function EvidencePanel({ metric, context, onClose }) {
  const [tab, setTab] = useState('explanation')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState(null)
  const refs = metric.sources || []
  const pages = Math.max(1, Math.ceil(refs.length / PAGE_SIZE))
  const visible = refs.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  useEffect(() => { setTab('explanation'); setPage(1); setSelected(null) }, [metric])
  useEffect(() => {
    function onKeyDown(event) { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return <div className="fixed inset-0 z-40 flex bg-[#10102d]/45" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
    <section role="dialog" aria-modal="true" aria-label={`Source evidence for ${metric.name}`} className="ml-auto h-full w-full max-w-[940px] overflow-y-auto bg-white p-5 shadow-2xl sm:p-8">
      <div className="flex items-start justify-between gap-4">
        <div><h2 className="text-2xl font-semibold">Source evidence</h2><p className="mt-1 text-sm text-[#66718d]">{metric.name} / {context}</p></div>
        <button onClick={onClose} className="shrink-0 rounded px-2 py-1 text-sm font-semibold text-[#5145ec] hover:bg-[#e9e8fd]">Close ×</button>
      </div>
      {selected ? <RecordDetails reference={selected} onBack={() => setSelected(null)} /> : <>
        <div className="mt-5 flex gap-2 border-b border-[#d9ddef] pb-3">
          <button className={`tab-button ${tab === 'explanation' ? 'tab-button-active' : ''}`} onClick={() => setTab('explanation')}>How it is calculated</button>
          <button className={`tab-button ${tab === 'technical' ? 'tab-button-active' : ''}`} onClick={() => setTab('technical')}>Technical details</button>
        </div>
        <div className="mt-5 flex items-center gap-5 rounded-lg bg-[#edecff] p-5">
          <strong className="text-4xl text-[#5145ec]">{metric.value == null ? 'Record' : formatMetric(metric)}</strong>
          <div><p className="font-semibold">{metric.name}</p><p className="mt-1 text-sm text-[#66718d]">{metric.detail || metric.coverage || `${refs.length} contributing source record${refs.length === 1 ? '' : 's'} in this view.`}</p></div>
        </div>
        {tab === 'explanation' ? <>
          <h3 className="mt-6 text-lg font-semibold">How this value is reported</h3>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <div className="info-step"><b>1. Select the scope</b><p>{context}</p></div>
            <div className="info-step"><b>2. Read the measure</b><p>{metric.name} · {metric.kind || 'reported'}</p></div>
            <div className="info-step"><b>3. Check the evidence</b><p>{refs.length} source reference{refs.length === 1 ? '' : 's'} supplied by the API.</p></div>
          </div>
        </> : <div className="mt-6 rounded-lg border border-[#d9ddef] p-4 text-sm">
          <h3 className="text-lg font-semibold">Technical details</h3>
          <dl className="mt-3 grid gap-3 sm:grid-cols-[160px_1fr]"><dt className="font-semibold text-[#66718d]">Source field</dt><dd className="break-all">{metric.source || '—'}</dd><dt className="font-semibold text-[#66718d]">Measure type</dt><dd>{metric.kind || '—'}</dd><dt className="font-semibold text-[#66718d]">Coverage</dt><dd>{metric.coverage || '—'}</dd><dt className="font-semibold text-[#66718d]">Status</dt><dd>{metric.status || '—'}</dd></dl>
        </div>}
        <div className="mt-7 flex items-end justify-between gap-3"><div><h3 className="text-lg font-semibold">The contributing records</h3><p className="text-sm text-[#66718d]">Select a reference to inspect its raw record.</p></div><span className="text-xs text-[#66718d]">Rows per page: {PAGE_SIZE}</span></div>
        {refs.length ? <div className="mt-3 overflow-x-auto rounded-lg border border-[#d9ddef]">
          <table className="w-full min-w-[520px] text-left text-sm"><thead className="bg-[#1d1b4c] text-white"><tr><th className="p-3">Source file</th><th className="p-3">Record location</th><th className="p-3">Action</th></tr></thead><tbody>{visible.map(ref => <tr key={ref.id} className="border-t border-[#e2e4f1] even:bg-[#f6f6fb]"><td className="p-3">{ref.file}</td><td className="p-3">{ref.record}</td><td className="p-3"><button className="font-semibold text-[#5145ec] hover:underline" onClick={() => setSelected(ref)}>Inspect raw record</button></td></tr>)}</tbody></table>
        </div> : <p className="mt-4 text-sm text-[#66718d]">No source records are available for this metric.</p>}
        {refs.length > PAGE_SIZE && <div className="mt-4 flex items-center justify-between gap-2 text-sm"><span className="text-[#66718d]">Showing {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, refs.length)} of {refs.length}</span><div className="flex items-center gap-2"><button className="pager" disabled={page === 1} onClick={() => setPage(page - 1)}>Prev</button><span>{page} / {pages}</span><button className="pager" disabled={page === pages} onClick={() => setPage(page + 1)}>Next</button></div></div>}
      </>}
    </section>
  </div>
}
