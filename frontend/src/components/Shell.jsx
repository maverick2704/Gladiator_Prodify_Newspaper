import { useState } from 'react'
import { formatRange, roleNames } from '../format'

const navigation = [{ id: 'newspaper', label: 'Newspaper', icon: '▤' }, { id: 'status', label: 'Data Status', icon: '▣' }, { id: 'export', label: 'Export Preview', icon: '↗' }]

export default function Shell({ children, page, setPage, user, selectedTeamName, onLogout, editions, selectedEdition, setSelectedEdition, compareOpen, setCompareOpen, onExport }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const identity = `${roleNames[user.role] || user.role} / ${selectedTeamName || user.team_name || 'All teams'}`
  const edition = editions.find(item => item.name === selectedEdition)
  return <div className="app-shell"><aside className={`sidebar ${menuOpen ? 'open' : ''}`}><button className="brand" onClick={() => { setPage('newspaper'); setMenuOpen(false) }}><span>P</span><strong>Prodify</strong></button><nav aria-label="Main navigation">{navigation.map(item => <button key={item.id} className={page === item.id ? 'active' : ''} onClick={() => { setPage(item.id); setMenuOpen(false) }} aria-current={page === item.id ? 'page' : undefined}><span aria-hidden="true">{item.icon}</span>{item.label}</button>)}</nav></aside>
    <div className="app-content"><header className="topbar"><button className="menu-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle navigation" aria-expanded={menuOpen}>☰</button><div className="topbar-identity" title={identity}>{identity}</div>{page === 'newspaper' && <div className="topbar-actions"><label className="edition-select"><span>Weekly Edition</span><select value={selectedEdition} onChange={event => setSelectedEdition(event.target.value)}>{editions.map(item => <option key={item.name} value={item.name}>{item.name[0].toUpperCase() + item.name.slice(1)} ({formatRange(item.start_date, item.end_date)})</option>)}</select></label><button className={`header-button ${compareOpen ? 'active' : ''}`} onClick={() => setCompareOpen(!compareOpen)} aria-expanded={compareOpen}>Compare: Previous Week</button><button className="export-button" onClick={onExport}>↧ Export</button></div>}<span className="avatar" aria-label={user.username}>{user.username[0]?.toUpperCase()}</span><button className="logout-button" onClick={onLogout}>Log out</button></header><main className="main-content">{children}</main></div>
  </div>
}
