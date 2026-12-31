import { useEffect, useRef, useState } from 'react'
import { exportHtml, queryFor } from '../api'

export default function ExportPreviewPage({ teamId, setTeamId, teamOptions = [], role, asOf, edition, setSelectedEdition, sprintId, onAuthError }) {
  const [html, setHtml] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [previewEdition, setPreviewEdition] = useState(edition || 'current')
  const frameRef = useRef(null)

  useEffect(() => { setPreviewEdition(edition || 'current') }, [edition])
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    const params = new URLSearchParams(queryFor(teamId, asOf).slice(1))
    if (previewEdition !== 'all') params.set('edition', previewEdition)
    if (sprintId != null) params.set('sprint_id', String(sprintId))
    exportHtml(`?${params}`).then(result => { if (active) setHtml(result) }).catch(err => { if (active) { setError(err.message); if (err.status === 401) onAuthError() } }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [teamId, asOf, previewEdition, sprintId, onAuthError])

  function download() {
    const url = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'prodify-newspaper.html'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  function print() {
    frameRef.current?.contentWindow?.focus()
    frameRef.current?.contentWindow?.print()
  }

  function chooseEdition(value) {
    setPreviewEdition(value)
    if (value !== 'all') setSelectedEdition(value)
  }

  return <div className="publication-preview-page">
    <div className="publication-preview-heading"><div><p className="eyebrow">Workspace / Export</p><h1>Export Preview</h1><p>Review the publication exactly as it will be downloaded. Print or save it as PDF from your browser.</p></div></div>
    <div className="publication-preview-controls"><label>Edition <select value={previewEdition} onChange={event => chooseEdition(event.target.value)}><option value="past">Past Week</option><option value="current">Current Week</option><option value="next">Next Week</option><option value="all">All editions</option></select></label>
      {role === 'SM' && <label>Team <select value={teamId ?? ''} onChange={event => setTeamId(Number(event.target.value))}>{teamOptions.map(team => <option value={team.team_id} key={team.team_id}>{team.name}</option>)}</select></label>}
      <div className="publication-preview-actions"><button disabled={!html || loading} onClick={download}>↓ Download HTML</button><button disabled={!html || loading} onClick={print}>Print / Save as PDF</button></div>
    </div>
    {loading && <p role="status" className="loading-box">Preparing newspaper…</p>}
    {error && <p role="alert" className="error-box">{error}</p>}
    {html && !loading && <iframe ref={frameRef} title="Newspaper publication preview" sandbox="allow-same-origin allow-modals" srcDoc={html} className="publication-preview-frame" />}
  </div>
}
