import { formatDate, formatNumber } from '../format'

export default function DataStatusPage({ status, loading, error }) {
  return <>
    <p className="text-xs font-semibold uppercase text-[#66718d]">Workspace / Data</p>
    <h1 className="mt-2 text-3xl font-semibold">Data status</h1>
    <p className="mt-2 text-sm text-[#66718d]">Latest successful extract and the files used to build this newspaper.</p>
    {loading && <p className="mt-6 text-sm text-[#66718d]">Loading data status…</p>}
    {error && <p role="alert" className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
    {status && <div className="mt-6 space-y-5">
      <div className="grid gap-3 sm:grid-cols-3"><div className="status-card"><span>Load status</span><strong className="capitalize text-emerald-700">{status.load?.status || '—'}</strong></div><div className="status-card"><span>Data as of</span><strong>{formatDate(status.load?.as_of_date)}</strong></div><div className="status-card"><span>Source files</span><strong>{status.sources?.length || 0}</strong></div></div>
      <section className="rounded-lg border border-[#d9ddef] bg-white p-5"><h2 className="text-xl font-semibold">Latest record dates</h2><div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(status.latest_record_dates || {}).map(([name, date]) => <div key={name} className="rounded-lg bg-[#f5f5fb] p-3"><p className="text-sm capitalize text-[#66718d]">{name.replaceAll('_', ' ')}</p><p className="mt-1 font-semibold">{formatDate(date)}</p></div>)}</div></section>
      <section className="rounded-lg border border-[#d9ddef] bg-white p-5"><h2 className="text-xl font-semibold">Source files</h2><p className="mt-1 text-sm text-[#66718d]">Hashes identify the exact files in this load.</p><div className="mt-4 overflow-x-auto"><table className="w-full min-w-[520px] text-left text-sm"><thead><tr className="border-b border-[#d9ddef] text-[#66718d]"><th className="py-3 pr-4">File</th><th className="py-3">SHA-256</th></tr></thead><tbody>{status.sources?.map(source => <tr key={source.file_name} className="border-b border-[#eef0f6]"><td className="py-3 pr-4 font-semibold">{source.file_name}</td><td className="break-all py-3 font-mono text-xs text-[#66718d]">{source.sha256}</td></tr>)}</tbody></table></div></section>
      <section className="rounded-lg border border-[#d9ddef] bg-white p-5"><h2 className="text-xl font-semibold">ETL issue counts</h2><div className="mt-4 flex flex-wrap gap-3">{Object.entries(status.issue_counts || {}).map(([severity, count]) => <div key={severity} className="rounded-lg bg-[#f5f5fb] px-4 py-3 text-sm"><span className="capitalize text-[#66718d]">{severity}</span><strong className="ml-3 text-lg">{formatNumber(count)}</strong></div>)}</div></section>
    </div>}
  </>
}
