import { formatMetric, formatRange } from '../../format'

export default function ComparisonPanel({ comparison, onClose, onEvidence }) {
  return <section className="panel comparison-panel"><div className="section-title"><div><h2>Previous week comparison</h2>{comparison.selected && <p>{formatRange(comparison.previous.start_date, comparison.previous.end_date)} → {formatRange(comparison.selected.start_date, comparison.selected.end_date)}</p>}</div><button className="subtle-button" onClick={onClose}>Close ×</button></div>
    {!comparison.available ? <p className="empty-chart">{comparison.reason}</p> : <div className="comparison-grid">{comparison.metrics.map(row => <div key={row.id} className="comparison-row"><strong>{row.name}</strong><button onClick={() => onEvidence(row, 'previous')} title="Inspect previous period evidence">Previous {formatMetric({ value: row.previous, unit: row.unit })} ↗</button><button onClick={() => onEvidence(row, 'selected')} title="Inspect selected period evidence">Selected {formatMetric({ value: row.current, unit: row.unit })} ↗</button><b>{row.delta > 0 ? '+' : ''}{row.delta}{row.change_unit === 'pp' ? ' pp' : row.unit === '%' ? ' pp' : row.unit || ''}{row.percent_change != null && !row.change_unit ? ` (${row.percent_change > 0 ? '+' : ''}${row.percent_change}%)` : ''}</b></div>)}</div>}
  </section>
}
