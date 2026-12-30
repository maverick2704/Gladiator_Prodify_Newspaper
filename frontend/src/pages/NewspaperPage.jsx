import { useState } from 'react'
import MetricCard from '../components/MetricCard'
import { cleanStory, formatDate, formatMetric, formatNumber, formatRange, roleNames } from '../format'

const editionNames = { past: 'Past', current: 'Current', next: 'Next' }
const weeklyPriority = {
  TEAM: ['assigned_completed', 'bugs', 'stories', 'tasks', 'prs_created', 'prs_merged', 'upcoming_assigned'],
  CXO: ['completed_count', 'completed_points', 'bugs', 'spending', 'spending_change'],
  PM: ['features', 'stories', 'bugs', 'late_features', 'upcoming_targeted'],
  DEVOPS: ['prs_created', 'prs_merged', 'pr_cycle', 'pr_rework', 'tokens'],
  SM: ['completed_count', 'completed_points', 'bugs', 'delivery_by_type', 'stability_events'],
}

function MetricGrid({ metrics, onEvidence, notes = {} }) {
  if (!metrics?.length) return <div className="rounded-lg border border-[#d9ddef] bg-white p-5 text-sm text-[#66718d]">No metrics were reported for this period.</div>
  return <div className={`grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 ${metrics.length >= 5 ? 'xl:grid-cols-5' : ''}`}>
    {metrics.map(metric => <MetricCard key={metric.id} metric={metric} note={notes[metric.id]} onEvidence={onEvidence} />)}
  </div>
}

function StoryList({ title, subtitle, items, emptyText, onEvidence }) {
  return <section className="min-h-[185px] rounded-lg border border-[#d9ddef] bg-white p-4">
    <h3 className="text-lg font-semibold">{title}</h3>
    <p className="mt-1 text-sm text-[#3b4262]">{subtitle}</p>
    {items?.length ? <ul className="mt-5 grid gap-2.5 text-sm text-[#5b6785]">{items.slice(0, 2).map((item, index) => <li key={index} className="flex items-start gap-2.5"><span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-[#5145ec]" /><button className="text-left hover:text-[#5145ec] hover:underline" onClick={() => item.sources?.length && onEvidence({ name: cleanStory(item.text), value: null, sources: item.sources, source: item.rule || null })}>{cleanStory(item.text)}</button></li>)}</ul> : <p className="mt-5 text-sm text-[#66718d]">{emptyText}</p>}
  </section>
}

function BacklogSection({ snapshots, onEvidence }) {
  const backlog = snapshots?.metrics?.find(metric => metric.id === 'backlog')
  const rows = Array.isArray(backlog?.value) ? backlog.value : []
  const total = rows.reduce((sum, row) => sum + (Number(row.total_sp) || 0), 0)
  const completed = rows.reduce((sum, row) => sum + (Number(row.completed_sp) || 0), 0)
  const remaining = rows.reduce((sum, row) => sum + (Number(row.remaining_sp) || 0), 0)
  const percent = total ? Math.min(100, Math.max(0, completed / total * 100)) : 0
  return <section id="insights" className="scroll-mt-20">
    <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-xl font-semibold">Additional insights{backlog ? ': the backlog' : ''}</h2><span className="text-sm text-[#66718d]">Latest snapshot · {formatDate(snapshots?.as_of)}</span></div>
    {backlog ? <div className="grid gap-5 rounded-lg border border-[#d9ddef] bg-white p-4 lg:grid-cols-[1.5fr_1fr] lg:items-center">
      <div><button onClick={() => onEvidence(backlog)} className="text-left text-lg font-semibold hover:text-[#5145ec] hover:underline">{formatNumber(remaining)} SP remain out of {formatNumber(total)} SP total</button><p className="mt-1 text-sm text-[#66718d]">{formatNumber(completed)} SP completed across {rows.length} team{rows.length === 1 ? '' : 's'}.</p>{rows.length === 1 && <p className="mt-1 text-sm text-[#66718d]">{formatNumber(rows[0].pending_refinement_sp || 0)} SP pending refinement.</p>}</div>
      <div><div className="h-3 overflow-hidden rounded-full bg-[#e0e2f4]"><div className="h-full rounded-full bg-[#5145ec]" style={{ width: `${percent}%` }} /></div><div className="mt-1.5 flex justify-between text-xs text-[#66718d]"><span>Completed</span><span>Remaining</span></div></div>
    </div> : <div className="rounded-lg border border-[#d9ddef] bg-white p-4 text-sm text-[#66718d]">No snapshot metric is mapped to this role.</div>}
    {snapshots?.metrics?.filter(metric => metric.id !== 'backlog').map(metric => <div key={metric.id} className="mt-2"><MetricCard metric={metric} onEvidence={onEvidence} /></div>)}
  </section>
}

export default function NewspaperPage({ user, paper, sprint, snapshots, selectedEdition, setSelectedEdition, onEvidence, teamOptions, teamId, setTeamId, asOf, setAsOf, onExport, loading, error }) {
  const [showMore, setShowMore] = useState(false)
  const edition = paper?.editions?.find(item => item.name === selectedEdition) || paper?.editions?.[1]
  const prior = paper?.editions?.find(item => item.name === 'past')
  const roleLabel = roleNames[user.role] || user.role
  const scope = user.role === 'SM' ? teamOptions.find(team => team.team_id === Number(teamId))?.name : user.team_name
  const priority = weeklyPriority[user.role] || []
  const order = id => priority.indexOf(id) < 0 ? priority.length : priority.indexOf(id)
  const weekly = [...(edition?.metrics || [])].sort((a, b) => order(a.id) - order(b.id))
  const previousById = Object.fromEntries((prior?.metrics || []).map(metric => [metric.id, metric]))
  const weeklyNotes = selectedEdition === 'current' ? Object.fromEntries(weekly.filter(metric => typeof previousById[metric.id]?.value === 'number').map(metric => [metric.id, `${formatMetric(previousById[metric.id])} last week`])) : {}
  let primaryWeekly = weekly
  let extraWeekly = []
  if (user.role === 'TEAM' && selectedEdition !== 'next') {
    const created = weekly.find(metric => metric.id === 'prs_created')
    const merged = weekly.find(metric => metric.id === 'prs_merged')
    const combined = created && merged ? {
      id: 'prs_combined', name: 'PRs created / merged', value: `${formatMetric(created)} / ${formatMetric(merged)}`,
      source: 'pull_request.created_at / pull_request.merged_at', kind: 'actual',
      sources: [...new Map([...created.sources, ...merged.sources].map(ref => [ref.id, ref])).values()],
    } : null
    primaryWeekly = ['assigned_completed', 'bugs', 'stories', 'tasks'].map(id => weekly.find(metric => metric.id === id)).filter(Boolean)
    if (combined) {
      primaryWeekly.push(combined)
      if (selectedEdition === 'current' && previousById.prs_created && previousById.prs_merged) weeklyNotes.prs_combined = `${formatMetric(previousById.prs_created)} / ${formatMetric(previousById.prs_merged)} last week`
    }
    extraWeekly = weekly.filter(metric => !['assigned_completed', 'bugs', 'stories', 'tasks', 'prs_created', 'prs_merged'].includes(metric.id))
  } else if (weekly.length > 5) {
    primaryWeekly = weekly.slice(0, 5)
    extraWeekly = weekly.slice(5)
  }
  const sprintMetrics = sprint?.metrics || []
  const weeklyContext = `${formatDate(edition?.start_date)}–${formatDate(edition?.end_date)} / ${scope || 'All teams'}`
  const sprintContext = `Sprint ${sprint?.sprint_id || 24}, ${formatRange(sprint?.start_date, sprint?.end_date)} / ${scope || 'All teams'}`
  const snapshotContext = `Latest snapshot, ${formatDate(snapshots?.as_of)} / ${scope || 'All teams'}`
  return <>
    <div className="flex flex-wrap items-start justify-between gap-4"><div><h1 className="text-3xl font-semibold tracking-tight">Your newspaper</h1><p className="mt-1 text-sm text-[#66718d]">{roleLabel} / {scope || 'All teams'}</p></div><button className="outline-button" onClick={onExport}>Export HTML</button></div>
    {user.role === 'SM' && <label className="mt-5 flex max-w-sm items-center gap-3 text-sm font-semibold">Team <select value={teamId ?? ''} onChange={event => setTeamId(Number(event.target.value))} className="form-input py-2"><option value="" disabled>Select a team</option>{teamOptions.map(team => <option key={team.team_id} value={team.team_id}>{team.name}</option>)}</select></label>}
    <div className="mt-5 flex flex-wrap items-end justify-between gap-3 border-b border-[#d9ddef] pb-3"><div className="flex flex-wrap items-center gap-4 text-sm font-semibold text-[#5145ec]"><a href="#weekly" className="hover:underline">Weekly</a><span>/</span><a href="#sprint" className="hover:underline">Sprint</a><span>/</span><a href="#insights" className="hover:underline">Additional insights</a></div><label className="flex items-center gap-2 text-sm text-[#66718d]">As of <input type="date" value={asOf || paper?.as_of || ''} onChange={event => setAsOf(event.target.value)} className="rounded border border-[#d9ddef] bg-white px-2 py-1 text-sm text-[#1d1b4c]" /></label></div>
    {error && <div role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}
    {loading && <p className="mt-5 text-sm text-[#66718d]">Loading newspaper…</p>}
    {paper && <div className="mt-3 space-y-5">
      <section id="weekly" className="scroll-mt-20"><p className="text-xs font-semibold uppercase text-[#66718d]">Weekly edition</p><div className="mt-2 flex flex-wrap gap-2">{paper.editions.map(item => <button key={item.name} onClick={() => setSelectedEdition(item.name)} className={`rounded-lg border px-3 py-2 text-sm font-semibold ${item.name === selectedEdition ? 'border-[#5145ec] bg-[#5145ec] text-white' : 'border-[#d9ddef] bg-white text-[#5145ec] hover:bg-[#e9e8fd]'}`}>{editionNames[item.name]}&nbsp; {formatRange(item.start_date, item.end_date)}</button>)}</div>
        <h2 className="mt-4 text-[26px] font-semibold leading-tight">{edition?.headline?.text || 'No data for this period'}</h2>
        <p className="mt-1 text-sm text-[#66718d]">{selectedEdition === 'next' ? 'Work targeted for next week that was not completed by the selected as-of date.' : `Recorded activity from ${formatDate(edition?.start_date)} through ${formatDate(edition?.end_date)}.`}</p>
        <div className="mt-3"><MetricGrid metrics={primaryWeekly} notes={weeklyNotes} onEvidence={metric => onEvidence(metric, weeklyContext)} /></div>
        {extraWeekly.length > 0 && <div className="mt-2"><button className="text-sm font-semibold text-[#5145ec] hover:underline" onClick={() => setShowMore(!showMore)} aria-expanded={showMore}>{showMore ? 'Hide' : 'Show'} {extraWeekly.length} more weekly metric{extraWeekly.length === 1 ? '' : 's'}</button>{showMore && <div className="mt-2"><MetricGrid metrics={extraWeekly} notes={weeklyNotes} onEvidence={metric => onEvidence(metric, weeklyContext)} /></div>}</div>}
        <div className="mt-3 grid gap-3 lg:grid-cols-2"><StoryList title={selectedEdition === 'next' ? 'What is planned' : 'What happened'} subtitle="Selected records from this newspaper edition." items={edition?.stories} emptyText="No selected records in this edition." onEvidence={metric => onEvidence(metric, weeklyContext)} /><StoryList title={selectedEdition === 'current' ? 'Needs attention' : 'Edition context'} subtitle={selectedEdition === 'current' ? 'Open work past its recorded target date.' : 'Attention rules apply only to the current extract edition.'} items={edition?.attention} emptyText="No attention list for this edition." onEvidence={metric => onEvidence(metric, weeklyContext)} /></div>
        {edition?.notes?.length > 0 && <div className="mt-3 text-xs text-[#66718d]">{edition.notes.join(' · ')}</div>}
      </section>
      <section id="sprint" className="scroll-mt-20"><div className="mb-1 flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-xl font-semibold">Sprint {sprint?.sprint_id || 24}: progress against the plan</h2><span className="text-sm text-[#66718d]">{formatRange(sprint?.start_date, sprint?.end_date)} · Provisional</span></div><p className="mb-2 text-sm text-[#66718d]">Sprint totals are reported for the selected sprint period.</p><MetricGrid metrics={sprintMetrics} onEvidence={metric => onEvidence(metric, sprintContext)} /></section>
      <BacklogSection snapshots={snapshots} onEvidence={metric => onEvidence(metric, snapshotContext)} />
      {paper.freshness_notices?.length > 0 && <details className="rounded-lg border border-[#d9ddef] bg-white p-4 text-sm text-[#66718d]"><summary className="cursor-pointer font-semibold text-[#1d1b4c]">Source freshness notes</summary><ul className="mt-3 list-disc space-y-1 pl-5">{paper.freshness_notices.map(note => <li key={note}>{note}</li>)}</ul></details>}
    </div>}
  </>
}
