import { formatNumber } from '../../format'

const measures = [
  { id: 'committed_points', label: 'Committed', tone: 'committed' },
  { id: 'completed_points', label: 'Completed', tone: 'completed' },
  { id: 'capacity', label: 'Capacity', tone: 'capacity' },
]

export default function TeamSprintProgress({ metrics, onEvidence }) {
  const [committed, completed, capacity] = measures.map(measure => ({
    ...measure,
    metric: metrics.find(metric => metric.id === measure.id),
  }))
  const bars = [capacity, committed, completed]
  const max = Math.max(0, ...bars.map(({ metric }) => metric?.value ?? 0))
  const exceedsCommitment = completed.metric?.value != null && committed.metric?.value != null
    && completed.metric.value > committed.metric.value

  return <div className="panel team-sprint-progress" role="group" aria-label="Sprint plan and progress">
    <div className="team-sprint-totals">
      {[committed, completed, capacity].map(({ id, label, metric }) => (
        <div key={id} className="team-sprint-total">
          <span>{label}</span>
          {metric?.value == null ? <strong>No data</strong> :
            <button type="button" onClick={() => onEvidence(metric)} aria-label={`View source evidence for ${label}: ${formatNumber(metric.value)} SP`}>
              <strong>{formatNumber(metric.value)}</strong> <b>SP</b>
            </button>}
        </div>
      ))}
    </div>
    <div className="team-sprint-bars" aria-hidden="true">
      {bars.map(({ id, label, metric, tone }) => (
        <div key={id} className="team-sprint-bar">
          <span>{label}</span>
          <div className="team-sprint-track">
            <span className={tone} style={{ width: `${max ? Math.max(0, metric?.value ?? 0) / max * 100 : 0}%` }} />
          </div>
          <strong>{metric?.value == null ? '—' : formatNumber(metric.value)}</strong>
        </div>
      ))}
    </div>
    <p>
      {exceedsCommitment && 'Completed points exceed the recorded commitment. Review the recorded scope before interpreting performance. '}
      Capacity shows the planned allocation for the sprint.
    </p>
  </div>
}
