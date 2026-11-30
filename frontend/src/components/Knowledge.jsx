import React, { useEffect, useRef, useState } from 'react'
import { getDocuments, getKnowledge, uploadPdf } from '../api.js'
import { IconFile, IconUpload, IconCheck, IconBook } from './icons.jsx'

export default function Knowledge({ notify }) {
  const [docs, setDocs] = useState([])
  const [topics, setTopics] = useState([])
  const [loading, setLoading] = useState(true)
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(null) // {name, pct}
  const fileRef = useRef(null)

  const load = async () => {
    setLoading(true)
    try {
      const [d, k] = await Promise.all([getDocuments(), getKnowledge()])
      setDocs(d.documents || [])
      setTopics(k.topics || [])
    } catch {
      notify('Could not load knowledge base — is the backend running?', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleFile = async (file) => {
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      notify('Only PDF files are supported', 'error')
      return
    }
    setUploading({ name: file.name, pct: 0 })
    try {
      const result = await uploadPdf(file, (pct) => setUploading({ name: file.name, pct }))
      notify(result.warning || `Indexed “${result.title}” — ${result.chunks} chunks ready`, result.warning ? 'warn' : 'success')
      await load()
    } catch (err) {
      notify(err.message, 'error')
    } finally {
      setUploading(null)
    }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h2>Knowledge Base</h2>
          <p>Medical documents the assistant searches. Upload a PDF to teach it something new.</p>
        </div>
        <button className="btn-ghost" onClick={load}>Refresh</button>
      </div>

      <div
        className={`dropzone ${dragging ? 'dragging' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); handleFile(e.dataTransfer.files[0]) }}
        onClick={() => fileRef.current?.click()}
      >
        <IconUpload width={28} height={28} />
        <strong>{uploading ? `Uploading ${uploading.name}… ${uploading.pct}%` : 'Drag & drop a PDF here, or click to browse'}</strong>
        <span>PDFs up to 10 MB · indexed instantly · works in demo mode too</span>
        {uploading && <div className="progress-bar"><div style={{ width: `${uploading.pct}%` }} /></div>}
        <input ref={fileRef} type="file" accept=".pdf" hidden onChange={(e) => handleFile(e.target.files[0])} />
      </div>

      <h3 className="section-title"><IconBook width={16} height={16} /> Topics covered</h3>
      <div className="topic-grid">
        {topics.map((t) => (
          <div key={t.title} className="topic-card">
            <strong>{t.title}</strong>
            <p>{t.description}</p>
          </div>
        ))}
      </div>

      <h3 className="section-title"><IconFile width={16} height={16} /> Indexed documents {loading && '(loading…)'}</h3>
      <div className="doc-list">
        {docs.map((d) => (
          <div key={d.filename} className="doc-card">
            <div className="doc-icon"><IconFile width={20} height={20} /></div>
            <div className="doc-info">
              <strong>{d.title}</strong>
              <span>
                {d.filename} · {d.pages ? `${d.pages} pages · ` : ''}{d.size_kb ? `${d.size_kb} KB · ` : ''}
                {d.chunks} chunks
                {d.scanned && ' · scanned (no extractable text)'}
              </span>
            </div>
            <span className={`doc-badge ${d.scanned ? 'warn' : 'ok'}`}>
              {d.scanned ? 'Scanned' : <><IconCheck width={12} height={12} /> Indexed</>}
            </span>
          </div>
        ))}
        {docs.length === 0 && !loading && <p className="empty-note">No documents indexed yet.</p>}
      </div>
    </div>
  )
}
