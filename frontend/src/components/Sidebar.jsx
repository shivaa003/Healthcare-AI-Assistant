import React from 'react'
import { IconChat, IconBook, IconChart, IconPlus, IconTrash, IconShield } from './icons.jsx'

const NAV = [
  { id: 'chat', label: 'Chat', icon: IconChat },
  { id: 'knowledge', label: 'Knowledge Base', icon: IconBook },
  { id: 'dashboard', label: 'Dashboard', icon: IconChart },
]

export default function Sidebar({ view, setView, conversations, activeId, onNew, onSelect, onDelete, health, online, onClose, open }) {
  return (
    <aside className={`sidebar ${open ? 'open' : ''}`}>
      <div className="brand">
        <div className="brand-mark">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round">
            <path d="M12 4v16M4 12h16" />
          </svg>
        </div>
        <div className="brand-text">
          <strong>Healthcare AI</strong>
          <span>Assistant</span>
        </div>
        <button className="icon-btn sidebar-close" onClick={onClose} title="Close menu">✕</button>
      </div>

      <button className="new-chat-btn" onClick={onNew}>
        <IconPlus width={16} height={16} /> New chat
      </button>

      <nav className="side-nav">
        {NAV.map((item) => (
          <button
            key={item.id}
            className={`nav-item ${view === item.id ? 'active' : ''}`}
            onClick={() => setView(item.id)}
          >
            <item.icon width={17} height={17} /> {item.label}
          </button>
        ))}
      </nav>

      <div className="side-section">
        <p className="side-label">Recent chats</p>
        <div className="conv-list">
          {conversations.length === 0 && <p className="conv-empty">No conversations yet</p>}
          {conversations.map((c) => (
            <div key={c.id} className={`conv-item ${c.id === activeId ? 'active' : ''}`}>
              <button className="conv-title" onClick={() => onSelect(c.id)} title={c.title}>
                {c.title}
              </button>
              <button className="icon-btn conv-del" onClick={() => onDelete(c.id)} title="Delete chat">
                <IconTrash width={13} height={13} />
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="side-footer">
        <div className="status-card">
          <div className="status-row">
            <span className={`status-dot ${online ? 'on' : 'off'}`} />
            <strong>{online ? 'Backend online' : 'Backend offline'}</strong>
          </div>
          {health && (
            <p className="status-detail">
              {health.mode === 'live' ? '🤖 Gemini AI mode' : '🧪 Demo mode (no API key needed)'}
              <br />{health.documents} documents · {health.chunks} indexed chunks
            </p>
          )}
        </div>
        <p className="side-disclaimer">
          <IconShield width={12} height={12} /> For education only — not medical advice.
        </p>
      </div>
    </aside>
  )
}
