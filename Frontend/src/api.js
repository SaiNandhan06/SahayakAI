const TOKEN_KEY = 'sahayak.token'
let memoryToken = null // used when the browser blocks storage
let creating = null

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.status = status
  }
}

function getToken() {
  try { return localStorage.getItem(TOKEN_KEY) ?? memoryToken } catch { return memoryToken }
}

function setToken(token) {
  memoryToken = token
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch { /* keep it in memory */ }
}

async function send(path, options) {
  try {
    return await fetch(path, options)
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('Cannot reach the Sahayak server. Check that it is running, then try again.')
  }
}

async function fail(response) {
  const body = await response.json().catch(() => null)
  const message = typeof body?.detail === 'string' ? body.detail : 'Cannot reach the Sahayak server. Check that it is running, then try again.'
  return new ApiError(message, response.status)
}

function newSession() {
  // Several requests may need a session at once; they all share one.
  creating ??= (async () => {
    const response = await send('/api/session', { method: 'POST' })
    if (!response.ok) throw await fail(response)
    setToken((await response.json()).token)
  })().finally(() => { creating = null })
  return creating
}

async function request(method, path, body, signal) {
  if (!getToken()) await newSession()
  for (let attempt = 0; ; attempt++) {
    const token = getToken()
    const response = await send(path, {
      method,
      signal,
      headers: { Authorization: `Bearer ${token}`, ...(body && { 'Content-Type': 'application/json' }) },
      body: body && JSON.stringify(body),
    })
    if (response.status === 401 && attempt === 0) {
      if (getToken() === token) {
        setToken(null)
        await newSession()
      }
      continue
    }
    if (!response.ok) throw await fail(response)
    return response
  }
}

const json = async (...args) => {
  const response = await request(...args)
  return response.status === 204 ? null : response.json()
}

export const api = {
  health: () => json('GET', '/api/health'),
  report: () => json('GET', '/api/report'),
  overview: (month) => json('GET', `/api/overview${month ? `?month=${month}` : ''}`),
  transactions: () => json('GET', '/api/transactions'),
  preview: (text, signal) => json('POST', '/api/messages/preview', { text }, signal),
  addMessages: (text) => json('POST', '/api/messages', { text }),
  loadSample: () => json('POST', '/api/sample'),
  setCategory: (id, category) => json('PATCH', `/api/transactions/${id}`, { category }),
  removeTransaction: (id) => json('DELETE', `/api/transactions/${id}`),
  setBudget: (category, limit) => json('PUT', '/api/budgets', { category, limit }),
  chatHistory: () => json('GET', '/api/chat'),
  clearChat: () => json('DELETE', '/api/chat'),
  async deleteEverything() {
    await json('DELETE', '/api/session')
    setToken(null)
  },

  /** Sends a question and calls onEvent for each streamed event. */
  async chat(message, onEvent, signal) {
    const response = await request('POST', '/api/chat', { message }, signal)
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    let finished = false
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += value
      const parts = buffer.split('\n\n')
      buffer = parts.pop()
      for (const part of parts) {
        if (!part.startsWith('data: ')) continue
        const event = JSON.parse(part.slice(6))
        finished ||= event.type === 'done' || event.type === 'error'
        onEvent(event)
      }
    }
    if (!finished) throw new ApiError('The connection dropped before the answer finished. Try again.')
  },
}
