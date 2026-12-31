import { formatMetric, shortLabel } from '../format'
import MetricTooltip from './dashboard/MetricTooltip'
import { metricInfo } from '../config/dashboard'

export default function MetricCard({ metric, comparison, period, scope, section = 'weekly', onEvidence }) {
  const info = metricInfo(metric.id, section)
  const delta = comparison?.delta
  const change = delta == null ? null : `${delta > 0 ? '↑' : delta < 0 ? '↓' : '→'} ${comparison.change_unit === 'pp' ? `${Math.abs(delta)} pp` : comparison.percent_change == null ? `${Math.abs(delta)} ${metric.unit || ''}` : `${Math.abs(comparison.percent_change)}%`}`
  const tone = info.direction === 'neutral' || delta === 0 ? 'neutral' : (delta > 0) === (info.direction === 'higher') ? 'good' : 'watch'
  return <article className="panel metric-card"><div className="metric-top"><span className="icon-badge" aria-hidden="true">{({ prs_created: '⌘', prs_merged: '⑂', pr_cycle: '◷', pr_rework: '⚠', tokens: '✦', spending: '$', bugs: '◇' })[metric.id] || '▥'}</span><MetricTooltip metric={metric} period={period} scope={scope} previous={comparison?.previous} section={section} /></div>
    <div className="metric-value-row"><strong>{formatMetric(metric)}</strong>{change && <span className={`change-pill ${tone}`}>{change}</span>}</div><p className="metric-label">{shortLabel(metric)}</p>
    <button className="evidence-link" onClick={() => onEvidence(metric)} type="button">View source evidence <span aria-hidden="true">↗</span></button>
  </article>
}
