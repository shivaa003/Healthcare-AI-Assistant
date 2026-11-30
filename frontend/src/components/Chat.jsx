import React, { useEffect, useRef, useState } from 'react'
import Markdown from './markdown.jsx'
import { IconSend, IconCopy, IconCheck, IconChevron, IconSparkles, IconShield, IconActivity, IconBook } from './icons.jsx'

function useTypewriter(fullText, active) {
  const [shown, setShown] = useState(active ? '' : fullText)
  useEffect(() => {
    if (!active) { setShown(fullText); return }
    setShown('')
    const words = fullText.split(/(\s+)/)
    let i = 0
    const id = setInterval(() => {
      i += 2
      setShown(words.slice(0, i).join(''))
      if (i >= words.length) clearInterval(id)
    }, 14)
    return () => clearInterval(id)
  }, [fullText, active])
  return shown
}

function SourceList({ sources }) {
  const [open, setOpen] = useState(false)
  if (!sources || sources.length === 0) return null
  return (
    <div className="sources">
      <button className="sources-toggle" onClick={() => setOpen(!open)} aria-expanded={open}>
        <IconBook width={14} height={14} />
        <span>{sources.length} source{sources.length > 1 ? 's' : ''}</span>
        <span className={`chev ${open ? 'open' : ''}`}><IconChevron width={14} height={14} /></span>
      </button>
      {open && (
        <div className="sources-list">
          {sources.map((s, i) => (
            <div key={i} className="source-item">
              <div className="source-head">
                <span className="source-title">{s.title}</span>
                <span className="source-score">{Math.round((s.relevance_score || 0) * 100)}% match</span>
              </div>
              <div className="relevance-bar"><div style={{ width: `${Math.round((s.relevance_score || 0) * 100)}%` }} /></div>
              <p className="source-preview">{s.preview}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function MessageBubble({ message, isLatest }) {
  const isUser = message.role === 'user'
  const [copied, setCopied] = useState(false)
  const shown = useTypewriter(message.content, !isUser && isLatest)

  const copy = async () => {
    try { await navigator.clipboard.writeText(message.content) } catch { /* clipboard unavailable */ }
    setCopied(true)
    setTimeout(() => setCopied(false), 1600)
  }

  const time = message.timestamp
    ? new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : ''

  return (
    <div className={`msg-row ${isUser ? 'user' : 'assistant'}`}>
      <div className={`avatar ${isUser ? 'avatar-user' : 'avatar-ai'}`}>
        {isUser ? 'You' : <IconSparkles width={16} height={16} />}
      </div>
      <div className="msg-body">
        <div className={`bubble ${isUser ? 'bubble-user' : 'bubble-ai'}`}>
          {isUser ? <p className="user-text">{message.content}</p> : <Markdown text={shown} />}
        </div>
        {!isUser && <SourceList sources={message.sources} />}
        <div className="msg-meta">
          {time && <span>{time}</span>}
          {message.latency_ms != null && <span>· {message.latency_ms} ms</span>}
          {message.mode && <span className="mode-chip">{message.mode === 'live' ? 'Gemini AI' : 'Demo mode'}</span>}
          {!isUser && (
            <button className="icon-btn" onClick={copy} title="Copy answer">
              {copied ? <IconCheck width={13} height={13} /> : <IconCopy width={13} height={13} />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

function TypingIndicator() {
  return (
    <div className="msg-row assistant">
      <div className="avatar avatar-ai"><IconSparkles width={16} height={16} /></div>
      <div className="bubble bubble-ai typing-bubble">
        <span className="dot" /><span className="dot" /><span className="dot" />
      </div>
    </div>
  )
}

export default function Chat({ messages, loading, suggestions, onSend }) {
  const [input, setInput] = useState('')
  const scrollRef = useRef(null)
  const textareaRef = useRef(null)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, loading])

  useEffect(() => {
    const el = textareaRef.current
    if (el) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 160) + 'px' }
  }, [input])

  const submit = (text) => {
    const value = (text ?? input).trim()
    if (!value || loading) return
    onSend(value)
    setInput('')
  }

  const empty = messages.length === 0

  return (
    <div className="chat-wrap">
      <div className="chat-scroll" ref={scrollRef}>
        {empty ? (
          <div className="hero">
            <div className="hero-badge"><IconShield width={14} height={14} /> Evidence-based · Source-cited answers</div>
            <h1>Your Healthcare<br /><span className="grad-text">AI Assistant</span></h1>
            <p className="hero-sub">
              Ask questions about <strong>diabetes</strong>, <strong>hypertension</strong> and <strong>fever</strong>.
              Every answer is grounded in medical documents — with sources you can verify.
            </p>
            <div className="hero-features">
              <span><IconActivity width={14} height={14} /> Instant answers</span>
              <span><IconBook width={14} height={14} /> Cited sources</span>
              <span><IconSparkles width={14} height={14} /> Upload your own PDFs</span>
            </div>
            <p className="suggest-label">Try asking</p>
            <div className="suggest-grid">
              {(suggestions || []).map((s) => (
                <button key={s} className="suggest-chip" onClick={() => submit(s)} disabled={loading}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="messages">
            {messages.map((m, i) => (
              <MessageBubble key={m.id || i} message={m} isLatest={i === messages.length - 1} />
            ))}
            {loading && <TypingIndicator />}
          </div>
        )}
      </div>

      <div className="composer-area">
        <div className="composer">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() } }}
            placeholder="Ask about diabetes, hypertension, fever…"
            disabled={loading}
          />
          <button className="send-btn" onClick={() => submit()} disabled={loading || !input.trim()} title="Send">
            <IconSend width={18} height={18} />
          </button>
        </div>
        <p className="composer-note">
          Educational information only — not medical advice. Always consult a healthcare professional.
        </p>
      </div>
    </div>
  )
}
