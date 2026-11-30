import React, { useCallback, useEffect, useRef, useState } from 'react'
import Sidebar from './components/Sidebar.jsx'
import Chat from './components/Chat.jsx'
import Knowledge from './components/Knowledge.jsx'
import Dashboard from './components/Dashboard.jsx'
import { IconMenu, IconCheck } from './components/icons.jsx'
import { getHealth, getSuggestions, sendChat } from './api.js'

const STORAGE_KEY = 'healthcare-ai-conversations-v1'
const uid = () => `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`

function loadConversations() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

export default function App() {
  const [view, setView] = useState('chat')
  const [conversations, setConversations] = useState(loadConversations)
  const [activeId, setActiveId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [suggestions, setSuggestions] = useState([])
  const [health, setHealth] = useState(null)
  const [online, setOnline] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [toasts, setToasts] = useState([])
  const activeIdRef = useRef(activeId)
  activeIdRef.current = activeId

  const notify = useCallback((message, type = 'success') => {
    const id = uid()
    setToasts((t) => [...t, { id, message, type }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500)
  }, [])

  // Persist conversations
  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations.slice(0, 30))) } catch { /* storage full */ }
  }, [conversations])

  // Health polling
  const pollHealth = useCallback(async () => {
    try {
      const h = await getHealth()
      setHealth(h)
      setOnline(true)
    } catch {
      setOnline(false)
    }
  }, [])

  useEffect(() => {
    pollHealth()
    getSuggestions().then((d) => setSuggestions(d.suggestions || [])).catch(() => {})
    const id = setInterval(pollHealth, 15000)
    return () => clearInterval(id)
  }, [pollHealth])

  const activeConversation = conversations.find((c) => c.id === activeId) || null
  const messages = activeConversation ? activeConversation.messages : []

  const newChat = useCallback(() => {
    const id = uid()
    setConversations((prev) => [{ id, title: 'New conversation', messages: [], createdAt: Date.now() }, ...prev])
    setActiveId(id)
    setView('chat')
    setSidebarOpen(false)
  }, [])

  const selectChat = useCallback((id) => {
    setActiveId(id)
    setView('chat')
    setSidebarOpen(false)
  }, [])

  const deleteChat = useCallback((id) => {
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (activeIdRef.current === id) setActiveId(null)
  }, [])

  const handleSend = useCallback(async (text) => {
    let convId = activeIdRef.current
    if (!convId) {
      convId = uid()
      setActiveId(convId)
      setConversations((prev) => [{ id: convId, title: text.slice(0, 48), messages: [], createdAt: Date.now() }, ...prev])
    }

    const userMsg = { id: uid(), role: 'user', content: text, timestamp: new Date().toISOString() }
    const history = messages.map((m) => ({ role: m.role, content: m.content })).slice(-6)

    setConversations((prev) => prev.map((c) => c.id === convId
      ? { ...c, title: c.messages.length === 0 ? text.slice(0, 48) : c.title, messages: [...c.messages, userMsg] }
      : c))
    setLoading(true)

    try {
      const result = await sendChat(text, history)
      const aiMsg = {
        id: uid(),
        role: 'assistant',
        content: result.answer,
        sources: result.sources || [],
        mode: result.mode,
        latency_ms: result.latency_ms,
        timestamp: result.timestamp,
      }
      setConversations((prev) => prev.map((c) => c.id === convId ? { ...c, messages: [...c.messages, aiMsg] } : c))
    } catch (err) {
      const errMsg = {
        id: uid(),
        role: 'assistant',
        content: `⚠️ I couldn't reach the backend (${err.message}).\n\nPlease make sure the API server is running on port 8000, then try again.`,
        sources: [],
        timestamp: new Date().toISOString(),
      }
      setConversations((prev) => prev.map((c) => c.id === convId ? { ...c, messages: [...c.messages, errMsg] } : c))
    } finally {
      setLoading(false)
    }
  }, [messages])

  const viewTitle = { chat: 'Chat', knowledge: 'Knowledge Base', dashboard: 'Dashboard' }[view]

  return (
    <div className="app-shell">
      <div className={`sidebar-backdrop ${sidebarOpen ? 'show' : ''}`} onClick={() => setSidebarOpen(false)} />
      <Sidebar
        view={view}
        setView={(v) => { setView(v); setSidebarOpen(false) }}
        conversations={conversations}
        activeId={activeId}
        onNew={newChat}
        onSelect={selectChat}
        onDelete={deleteChat}
        health={health}
        online={online}
        onClose={() => setSidebarOpen(false)}
        open={sidebarOpen}
      />

      <main className={`main ${sidebarOpen ? 'shifted' : ''}`}>
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setSidebarOpen(true)} title="Open menu">
            <IconMenu width={20} height={20} />
          </button>
          <h2>{viewTitle}</h2>
          <div className="topbar-right">
            <span className={`health-pill ${online ? 'online' : 'offline'}`}>
              <span className="status-dot" /> {online ? 'Online' : 'Offline'}
            </span>
            {health && (
              <span className="mode-pill">{health.mode === 'live' ? '🤖 Gemini AI' : '🧪 Demo mode'}</span>
            )}
          </div>
        </header>

        {view === 'chat' && (
          <Chat messages={messages} loading={loading} suggestions={suggestions} onSend={handleSend} />
        )}
        {view === 'knowledge' && <Knowledge notify={notify} />}
        {view === 'dashboard' && <Dashboard notify={notify} />}
      </main>

      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.type}`}>
            <IconCheck width={14} height={14} /> {t.message}
          </div>
        ))}
      </div>
    </div>
  )
}
