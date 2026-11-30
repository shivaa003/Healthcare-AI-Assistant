
// API client — connects to the FastAPI backend.
const API_ORIGIN = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
const API_BASE = API_ORIGIN ? `${API_ORIGIN}/api` : '/api'

async function request(path, options = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), options.timeout || 60000)

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
    })

    if (!res.ok) {
      const text = await res.text().catch(() => '')
      throw new Error(
        `Request failed (${res.status})${text ? `: ${text.slice(0, 160)}` : ''}`
      )
    }

    return await res.json()
  } finally {
    clearTimeout(timer)
  }
}

export const getHealth = () => request('/health', { timeout: 10000 })
export const getDocuments = () => request('/documents')
export const getSuggestions = () => request('/suggestions')
export const getKnowledge = () => request('/knowledge')
export const getStats = () => request('/stats')

export const searchDocs = (q) =>
  request(`/search?q=${encodeURIComponent(q)}`)

export async function sendChat(message, history) {
  return request('/chat', {
    method: 'POST',
    body: JSON.stringify({
      message,
      conversation_history: history.map((m) => ({
        role: m.role,
        content: m.content,
      })),
    }),
    timeout: 90000,
  })
}

export function uploadPdf(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}/upload`)

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    }

    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText)

        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data)
        } else {
          reject(new Error(data.detail || `Upload failed (${xhr.status})`))
        }
      } catch {
        reject(new Error(`Upload failed (${xhr.status})`))
      }
    }

    xhr.onerror = () => reject(new Error('Network error during upload'))

    const form = new FormData()
    form.append('file', file)
    xhr.send(form)
  })
}
