import React, { useEffect, useState } from 'react'
import { getStats, getHealth } from '../api.js'
import { IconChat, IconActivity, IconBook, IconRefresh } from './icons.jsx'

export default function Dashboard({ notify }) {
  const [stats, setStats] = useState(null)
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const [s, h] = await Promise.all([getStats(), getHealth()])
      setStats(s)
      setHealth(h)
    } catch {
      notify('Could not load dashboard — is the backend running?', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const maxTopic = stats?.top_topics?.[0]?.count || 1

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h2>Dashboard</h2>
          <p>Live usage and system health at a glance.</p>
        </div>
        <button className="btn-ghost" onClick={load}><IconRefresh width={14} height={14} /> Refresh</button>
      </div>

      {loading && !stats ? (
        <p className="empty-note">Loading…</p>
      ) : stats ? (
        <>
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-icon teal"><IconChat width={18} height={18} /></span>
              <div><strong>{stats.total_queries}</strong><span>Questions asked</span></div>
            </div>
            <div className="stat-card">
              <span className="stat-icon blue"><IconActivity width={18} height={18} /></span>
              <div><strong>{Math.round((stats.avg_relevance || 0) * 100)}%</strong><span>Avg. source relevance</span></div>
            </div>
            <div className="stat-card">
              <span className="stat-icon amber"><IconRefresh width={18} height={18} /></span>
              <div><strong>{stats.avg_latency_ms} ms</strong><span>Avg. response time</span></div>
            </div>
            <div className="stat-card">
              <span className="stat-icon violet"><IconBook width={18} height={18} /></span>
              <div><strong>{stats.documents} docs</strong><span>{stats.chunks} indexed chunks</span></div>
            </div>
          </div>

          <div className="dash-grid">
            <div className="panel">
              <h3>Most asked topics</h3>
              {stats.top_topics.length === 0 && <p className="empty-note">Ask a question in Chat to see topic trends here.</p>}
              {stats.top_topics.map((t) => (
                <div key={t.topic} className="topic-row">
                  <span className="topic-name">{t.topic}</span>
                  <div className="topic-bar"><div style={{ width: `${(t.count / maxTopic) * 100}%` }} /></div>
                  <span className="topic-count">{t.count}</span>
                </div>
              ))}
            </div>
            <div className="panel">
              <h3>System</h3>
              <dl className="kv">
                <div><dt>Status</dt><dd>{health?.status || '—'}</dd></div>
                <div><dt>Mode</dt><dd>{stats.mode === 'live' ? 'Gemini AI' : 'Demo (local retrieval)'}</dd></div>
                <div><dt>LLM model</dt><dd>{health?.llm_model || '—'}</dd></div>
                <div><dt>Uptime</dt><dd>{health ? `${Math.floor(health.uptime_seconds / 60)}m ${health.uptime_seconds % 60}s` : '—'}</dd></div>
              </dl>
              <p className="panel-note">
                {stats.mode === 'live'
                  ? 'Gemini is generating answers from retrieved medical context.'
                  : 'Add GEMINI_API_KEY to backend/.env to switch to Gemini-powered answers. Demo mode works fully without it.'}
              </p>
            </div>
          </div>
        </>
      ) : (
        <p className="empty-note">No data yet.</p>
      )}
    </div>
  )
}
