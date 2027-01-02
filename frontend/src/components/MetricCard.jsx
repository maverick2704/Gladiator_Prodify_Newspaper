import { useEffect, useRef, useState } from 'react'
import { formatMetric, formatNumber, shortLabel } from '../format'
import MetricTooltip from './dashboard/MetricTooltip'
import { metricInfo } from '../config/dashboard'

function useAnimatedValue(metric, enabled) {
  const finalLabel = formatMetric(metric)
  const raw = metric?.value
  const numeric = raw != null && !Array.isArray(raw) && typeof raw !== 'object' && !Number.isNaN(Number(raw))
  const target = numeric ? Number(raw) : null
  const [display, setDisplay] = useState(finalLabel)

  useEffect(() => {
    if (!enabled || target == null) {
      setDisplay(finalLabel)
      return undefined
    }
    const prefersReduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (prefersReduced) {
      setDisplay(finalLabel)
      return undefined
    }
    const duration = 680
    const start = performance.now()
    let frame
    const tick = now => {
      const progress = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - progress, 3)
      if (progress >= 1) {
        setDisplay(finalLabel)
        return
      }
      const current = target * eased
      const decimals = Number.isInteger(target) ? 0 : Math.min(2, (String(target).split('.')[1] || '').length)
      const rounded = Number(current.toFixed(decimals))
      if (metric.unit === '%') setDisplay(`${formatNumber(rounded)}%`)
      else if (metric.unit === '$' || metric.unit === 'USD') {
        const prefix = target < 0 ? '-' : target > 0 && metric.id === 'spending_change' ? '+' : ''
        setDisplay(`${prefix}$${formatNumber(Math.abs(rounded))}`)
      } else if (metric.unit === 'hours') setDisplay(`${formatNumber(rounded)} h`)
      else setDisplay(`${formatNumber(rounded)}${metric.unit ? ` ${metric.unit}` : ''}`)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [enabled, target, finalLabel, metric?.unit, metric?.id])

  return display
}

export default function MetricCard({ metric, comparison, period, scope, section = 'weekly', showPrevious, onEvidence }) {
  const cardRef = useRef(null)
  const [seen, setSeen] = useState(false)

  useEffect(() => {
    const node = cardRef.current
    if (!node || typeof IntersectionObserver === 'undefined') {
      setSeen(true)
      return undefined
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setSeen(true)
          observer.disconnect()
        }
      },
      { threshold: 0.1 },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  const animatedText = useAnimatedValue(metric, seen)
  const info = metricInfo(metric.id, section)
  const delta = comparison?.delta
  const countUnit = metric.unit || (showPrevious ? (Math.abs(delta) === 1 ? 'item' : 'items') : '')
  const change = delta == null ? null : `${delta > 0 ? '↑' : delta < 0 ? '↓' : '→'} ${comparison.change_unit === 'pp' ? `${Math.abs(delta)} pp` : comparison.percent_change == null ? `${Math.abs(delta)} ${countUnit}` : `${Math.abs(comparison.percent_change)}%`}`
  const tone = info.direction === 'neutral' || delta === 0 ? 'neutral' : (delta > 0) === (info.direction === 'higher') ? 'good' : 'watch'

  return <article ref={cardRef} className={`panel metric-card${seen ? ' is-revealed' : ''}`}>
    <div className="metric-value-row"><strong>{animatedText}</strong>{change && <span className={`change-pill ${tone}`}>{change}</span>}</div>
    <div className="metric-top"><p className="metric-label">{shortLabel(metric)}</p>
      {onEvidence && <MetricTooltip metric={metric} period={period} scope={scope} previous={comparison?.previous} section={section} />}
    </div>
    {showPrevious && comparison?.previous != null && <p className="metric-previous">Previous week: {formatMetric({ ...metric, value: comparison.previous })}</p>}
    {onEvidence && <button className="evidence-link screen-only" onClick={() => onEvidence(metric)} type="button"
      aria-label={`View source evidence for ${metric.name}`}>Source evidence <span aria-hidden="true">↗</span></button>}
  </article>
}
