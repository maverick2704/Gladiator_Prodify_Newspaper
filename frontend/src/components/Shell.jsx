import { formatDate, roleNames } from '../format'

const navigation = [
  { id: 'newspaper', label: 'Newspaper' },
  { id: 'status', label: 'Data status' },
  { id: 'export', label: 'Export preview' },
]

export default function Shell({ children, page, setPage, user, selectedTeamName, dataAsOf, onLogout }) {
  const identity = `${roleNames[user.role] || user.role} / ${selectedTeamName || user.team_name || 'All teams'}`
  return (
    <div className="min-h-screen bg-[#f5f5fb] text-[#1d1b4c]">
      <header className="fixed inset-x-0 top-0 z-30 h-[62px] bg-[#1d1b4c] text-white shadow-sm">
        <div className="flex h-full items-center gap-3 px-4 sm:px-6">
          <button className="flex items-center gap-3" onClick={() => setPage('newspaper')} aria-label="Prodify newspaper home">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#4e44eb] text-2xl font-bold">P</span>
            <span className="text-[23px] font-bold tracking-tight">prodify</span>
          </button>
          <span className="ml-3 hidden text-sm text-[#c7c6de] sm:inline">/ newspaper</span>
          <span className="ml-auto hidden text-sm font-semibold sm:inline">{identity}</span>
          <button className="ml-auto rounded px-2 py-1 text-sm hover:bg-white/10 sm:ml-8" onClick={onLogout}>Log out</button>
        </div>
      </header>
      <aside className="fixed bottom-0 left-0 top-[62px] z-20 hidden w-[200px] flex-col border-r border-[#e2e4f1] bg-white px-3 py-8 md:flex">
        <p className="px-3 text-xs font-semibold uppercase text-[#606b88]">Workspace</p>
        <nav className="mt-4 grid gap-1" aria-label="Workspace navigation">
          {navigation.map(item => (
            <button key={item.id} onClick={() => setPage(item.id)} className={`rounded-lg px-4 py-2.5 text-left text-sm ${page === item.id ? 'bg-[#e9e8fd] font-semibold text-[#4e44eb]' : 'text-[#596582] hover:bg-[#f5f5fb]'}`} aria-current={page === item.id ? 'page' : undefined}>{item.label}</button>
          ))}
        </nav>
        <div className="mt-8 border-t border-[#e2e4f1] px-3 pt-5">
          <p className="text-xs font-semibold uppercase text-[#606b88]">Data extract</p>
          <p className="mt-2 font-semibold">{formatDate(dataAsOf)}</p>
          <p className="mt-2 text-xs text-[#606b88]">Read-only workspace</p>
        </div>
      </aside>
      <main className="pt-[62px] md:pl-[200px]">
        <nav className="flex gap-1 overflow-auto border-b border-[#e2e4f1] bg-white p-2 md:hidden" aria-label="Mobile workspace navigation">
          {navigation.map(item => <button key={item.id} onClick={() => setPage(item.id)} className={`whitespace-nowrap rounded-lg px-3 py-2 text-sm ${page === item.id ? 'bg-[#e9e8fd] font-semibold text-[#4e44eb]' : 'text-[#596582]'}`}>{item.label}</button>)}
        </nav>
        <div className="mx-auto max-w-[1480px] px-5 py-6 sm:px-7 lg:px-8">{children}</div>
      </main>
    </div>
  )
}
