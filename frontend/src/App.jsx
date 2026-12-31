import { useCallback, useEffect, useState } from 'react'
import { api, exportHtml, queryFor } from './api'
import Shell from './components/Shell'
import EvidencePanel from './components/EvidencePanel'
import LoginPage from './pages/LoginPage'
import NewspaperPage from './pages/NewspaperPage'
import DataStatusPage from './pages/DataStatusPage'
import ExportPreviewPage from './pages/ExportPreviewPage'

export default function App() {
  const [booting, setBooting] = useState(true)
  const [user, setUser] = useState(null)
  const [page, setPage] = useState('newspaper')
  const [teamOptions, setTeamOptions] = useState([])
  const [teamId, setTeamId] = useState(null)
  const [asOf, setAsOf] = useState('')
  const [paper, setPaper] = useState(null)
  const [sprint, setSprint] = useState(null)
  const [sprints, setSprints] = useState([])
  const [sprintId, setSprintId] = useState(null)
  const [compareOpen, setCompareOpen] = useState(false)
  const [snapshots, setSnapshots] = useState(null)
  const [status, setStatus] = useState(null)
  const [selectedEdition, setSelectedEdition] = useState('current')
  const [evidence, setEvidence] = useState(null)
  const [dataLoading, setDataLoading] = useState(false)
  const [statusLoading, setStatusLoading] = useState(false)
  const [loginLoading, setLoginLoading] = useState(false)
  const [loginError, setLoginError] = useState('')
  const [dataError, setDataError] = useState('')
  const [statusError, setStatusError] = useState('')

  const authExpired = useCallback(() => {
    setUser(null)
    setPaper(null)
    setSprint(null)
    setSprints([])
    setSprintId(null)
    setSnapshots(null)
    setStatus(null)
    setEvidence(null)
    setTeamId(null)
    setTeamOptions([])
    setLoginError('Your session expired. Please sign in again.')
  }, [])

  useEffect(() => {
    let active = true
    api('/auth/me').then(account => { if (active) setUser(account) }).catch(() => {}).finally(() => { if (active) setBooting(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!user) return
    if (user.role === 'SM') {
      let active = true
      api('/teams').then(teams => { if (active) { setTeamOptions(teams); setTeamId(teams[0]?.team_id ?? null) } }).catch(err => { if (active) setDataError(err.message) })
      return () => { active = false }
    }
    setTeamOptions([])
    setTeamId(null)
  }, [user])

  useEffect(() => {
    if (!user || (user.role === 'SM' && teamId == null)) return
    let active = true
    setDataLoading(true)
    setDataError('')
    const scopedTeamId = user.role === 'SM' ? teamId : null
    const teamQuery = queryFor(scopedTeamId, '')
    Promise.all([api(`/newspaper${queryFor(scopedTeamId, asOf)}${asOf || scopedTeamId != null ? '&' : '?'}include_sources=false`), api(`/sprints${teamQuery}`), api(`/snapshots${teamQuery}${teamQuery ? '&' : '?'}include_sources=false`)])
      .then(([newspaper, sprintList, snapshotData]) => { if (active) { setPaper(newspaper); setSprints(sprintList.sprints); setSnapshots(snapshotData); const anchor = newspaper.as_of; const matching = sprintList.sprints.find(item => item.start_date <= anchor && item.end_date >= anchor) || sprintList.sprints.find(item => item.start_date <= anchor) || sprintList.sprints[0]; setSprintId(current => sprintList.sprints.some(item => item.sprint_id === current) ? current : matching?.sprint_id ?? null) } })
      .catch(err => { if (active) { if (err.status === 401) authExpired(); else setDataError(err.message) } })
      .finally(() => { if (active) setDataLoading(false) })
    return () => { active = false }
  }, [user, teamId, asOf, authExpired])

  useEffect(() => {
    if (!user || sprintId == null || (user.role === 'SM' && teamId == null)) return
    let active = true
    const query = queryFor(user.role === 'SM' ? teamId : null, '')
    api(`/sprints/${sprintId}${query}${query ? '&' : '?'}include_sources=false`).then(result => { if (active) setSprint(result) }).catch(err => { if (active) setDataError(err.message) })
    return () => { active = false }
  }, [user, sprintId, teamId])

  useEffect(() => {
    if (!user || page !== 'status') return
    let active = true
    setStatusLoading(true)
    setStatusError('')
    api('/data-status').then(result => { if (active) setStatus(result) }).catch(err => { if (active) { if (err.status === 401) authExpired(); else setStatusError(err.message) } }).finally(() => { if (active) setStatusLoading(false) })
    return () => { active = false }
  }, [user, page, authExpired])

  async function login(username, password) {
    setLoginLoading(true)
    setLoginError('')
    try {
      const account = await api('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) })
      setUser(account)
      setPage('newspaper')
      setAsOf('')
      setSelectedEdition('current')
    } catch (err) { setLoginError(err.message) }
    finally { setLoginLoading(false) }
  }

  async function logout() {
    try { await api('/auth/logout', { method: 'POST' }) } finally { authExpired(); setLoginError('') }
  }

  async function downloadExport() {
    try {
      const params = new URLSearchParams(queryFor(user.role === 'SM' ? teamId : null, asOf).slice(1))
      params.set('edition', selectedEdition)
      if (sprintId != null) params.set('sprint_id', String(sprintId))
      const html = await exportHtml(`?${params}`)
      const url = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }))
      const link = document.createElement('a')
      link.href = url
      link.download = 'prodify-newspaper.html'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (err) { if (err.status === 401) authExpired(); else setDataError(err.message) }
  }

  if (booting) return <div className="flex min-h-screen items-center justify-center bg-[#f5f5fb] text-[#66718d]">Loading Prodify…</div>
  if (!user) return <LoginPage onLogin={login} error={loginError} loading={loginLoading} />
  const selectedTeamName = user.role === 'SM' ? teamOptions.find(team => team.team_id === Number(teamId))?.name : user.team_name
  return <Shell user={user} selectedTeamName={selectedTeamName} page={page} setPage={setPage} dataAsOf={paper?.data_as_of || status?.load?.as_of_date} onLogout={logout} editions={paper?.editions || []} selectedEdition={selectedEdition} setSelectedEdition={setSelectedEdition} compareOpen={compareOpen} setCompareOpen={setCompareOpen} onExport={downloadExport}>
    {page === 'newspaper' && <NewspaperPage user={user} paper={paper} sprint={sprint} sprints={sprints} sprintId={sprintId} setSprintId={setSprintId} snapshots={snapshots} selectedEdition={selectedEdition} setSelectedEdition={setSelectedEdition} compareOpen={compareOpen} setCompareOpen={setCompareOpen} onEvidence={setEvidence} teamOptions={teamOptions} teamId={teamId} setTeamId={setTeamId} asOf={asOf} setAsOf={setAsOf} onExport={downloadExport} loading={dataLoading} error={dataError} />}
    {page === 'status' && <DataStatusPage status={status} loading={statusLoading} error={statusError} />}
    {page === 'export' && (user.role === 'SM' && teamId == null ? <p className="text-sm text-[#66718d]">Loading teams…</p> : <ExportPreviewPage teamId={user.role === 'SM' ? teamId : null} setTeamId={setTeamId} teamOptions={teamOptions} role={user.role} asOf={asOf} edition={selectedEdition} setSelectedEdition={setSelectedEdition} sprintId={sprintId} onAuthError={authExpired} />)}
    {evidence && <EvidencePanel {...evidence} teamId={user.role === 'SM' ? teamId : null} onClose={() => setEvidence(null)} />}
  </Shell>
}
