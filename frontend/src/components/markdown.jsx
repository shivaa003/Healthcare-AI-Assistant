import React from 'react'

// Minimal, safe markdown-lite renderer: **bold**, *italic*, bullets, line breaks.
function renderInline(text, keyPrefix) {
  const parts = []
  const regex = /(\*\*[^*]+\*\*|\*[^*]+\*)/g
  let last = 0
  let match
  let i = 0
  while ((match = regex.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index))
    const token = match[0]
    if (token.startsWith('**')) {
      parts.push(<strong key={`${keyPrefix}-b${i}`}>{token.slice(2, -2)}</strong>)
    } else {
      parts.push(<em key={`${keyPrefix}-i${i}`}>{token.slice(1, -1)}</em>)
    }
    last = match.index + token.length
    i += 1
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts
}

export default function Markdown({ text }) {
  const lines = String(text || '').split('\n')
  const blocks = []
  let listItems = []
  let key = 0

  const flushList = () => {
    if (listItems.length) {
      blocks.push(
        <ul key={`list-${key++}`} className="md-list">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderInline(item, `li-${key}-${idx}`)}</li>
          ))}
        </ul>
      )
      listItems = []
    }
  }

  for (const raw of lines) {
    const line = raw.trim()
    if (/^[•\-*]\s+/.test(line)) {
      listItems.push(line.replace(/^[•\-*]\s+/, ''))
    } else if (/^\d+[.)]\s+/.test(line)) {
      listItems.push(line.replace(/^\d+[.)]\s+/, ''))
    } else {
      flushList()
      if (line === '') {
        blocks.push(<div key={`sp-${key++}`} className="md-spacer" />)
      } else if (line === '---') {
        blocks.push(<hr key={`hr-${key++}`} className="md-hr" />)
      } else {
        blocks.push(<p key={`p-${key++}`} className="md-p">{renderInline(line, `p-${key}`)}</p>)
      }
    }
  }
  flushList()
  return <div className="md">{blocks}</div>
}
