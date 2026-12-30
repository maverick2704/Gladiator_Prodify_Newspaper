import { formatMetric, shortLabel } from '../format'

export default function MetricCard({ metric, note, onEvidence }) {
  const hasEvidence = Boolean(metric?.sources?.length)
  return (
    <article className="min-w-0 rounded-lg border border-[#d9ddef] bg-white p-3 shadow-[0_1px_2px_rgba(29,27,76,.025)]">
      <div className="flex items-start justify-between gap-2">
        <h3 className="truncate text-xs font-semibold leading-5 text-[#5b6785]" title={shortLabel(metric)}>{shortLabel(metric)}</h3>
        <button className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-bold text-[#5145ec] hover:bg-[#e9e8fd] disabled:cursor-default disabled:text-[#adb2cb]" title={hasEvidence ? `View evidence for ${metric.name}` : 'No source records for this metric'} aria-label={hasEvidence ? `View evidence for ${metric.name}` : `No source records for ${metric.name}`} onClick={() => onEvidence(metric)} disabled={!hasEvidence}>i</button>
      </div>
      <p className="mt-1 truncate text-[27px] font-semibold leading-none text-[#5145ec]" title={formatMetric(metric)}>{formatMetric(metric)}</p>
      <p className="mt-1.5 min-h-4 truncate text-xs text-[#66718d]" title={note || metric.coverage || metric.detail || ''}>{note || metric.coverage || metric.detail || (hasEvidence ? `${metric.sources.length} source record${metric.sources.length === 1 ? '' : 's'}` : 'No records for this period')}</p>
    </article>
  )
}
