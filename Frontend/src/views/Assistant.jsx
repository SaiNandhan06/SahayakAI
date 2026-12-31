import { useCallback, useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import { ArrowUp, Check, LoaderCircle, Square, X } from 'lucide-react'
import { api } from '../api'
import Dialog from '../components/Dialog'

const STARTERS = [
  'Where did my money go this month?',
  'What bills are due next?',
  'Set my travel budget to ₹4,000',
  'I earn ₹60,000 a month. How should I split it?',
  'How can I reduce my food delivery spending?',
  'Someone asked me to scan a QR to get a refund. Is it safe?',
]

/** Renders the small set of formatting the assistant uses. Builds elements, never raw HTML. */
function Answer({ text, sources, onSource }) {
  const inline = (line, key) => line.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((part, i) => {
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={`${key}-${i}`}>{part.slice(2, -2)}</strong>
    const source = /^\[\d+\]$/.test(part) && sources.find((s) => s.n === Number(part.slice(1, -1)))
    if (source) return <button key={`${key}-${i}`} className="cite" onClick={() => onSource(source)} aria-label={`Source: ${source.title}`}>{source.n}</button>
    return part
  })
  const blocks = []
  text.split('\n').forEach((line, i) => {
    const bullet = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)/)
    if (bullet) {
      if (!Array.isArray(blocks.at(-1))) blocks.push([])
      blocks.at(-1).push(<li key={i}>{inline(bullet[1], i)}</li>)
    } else if (line.trim()) blocks.push(<p key={i}>{inline(line.replace(/^#+\s*/, ''), i)}</p>)
  })
  return blocks.map((b, i) => (Array.isArray(b) ? <ul key={`u${i}`}>{b}</ul> : b))
}

function Steps({ steps }) {
  return (
    <ul className="steps">
      {steps.map((s) => (
        <motion.li key={s.id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} className={s.status}>
          {s.status === 'running' ? <LoaderCircle size={15} className="spin" /> : s.status === 'error' ? <X size={15} /> : <Check size={15} />}
          {s.label}{s.status === 'error' && ' did not work'}
        </motion.li>
      ))}
    </ul>
  )
}

export default function Assistant({ active, question, onAsked, health, onDataChanged, notify }) {
  const [turns, setTurns] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [source, setSource] = useState(null)
  const control = useRef(null)
  const end = useRef(null)
  const box = useRef(null)

  useEffect(() => {
    let live = true
    api.chatHistory().then(({ items }) => {
      if (!live) return
      const past = []
      for (let i = 0; i < items.length - 1; i += 2) {
        past.push({ id: `h${i}`, question: items[i].content, text: items[i + 1].content, steps: items[i + 1].meta.steps ?? [], sources: items[i + 1].meta.sources ?? [], status: 'done' })
      }
      setTurns((now) => [...past, ...now])
    }).catch(() => { /* the overview already reports connection problems */ })
    return () => { live = false; control.current?.abort() }
  }, [])

  const send = useCallback(async (raw) => {
    const message = raw.trim()
    if (!message || control.current) return
    const id = crypto.randomUUID?.() ?? String(Math.random())
    const update = (change) => setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...change(t) } : t)))
    control.current = new AbortController()
    setInput('')
    setBusy(true)
    setTurns((all) => [...all, { id, question: message, text: '', steps: [], sources: [], status: 'working' }])
    try {
      await api.chat(message, (event) => {
        if (event.type === 'token') update((t) => ({ text: t.text + event.text }))
        if (event.type === 'sources') update(() => ({ sources: event.items }))
        if (event.type === 'step') update((t) => ({ steps: t.steps.some((s) => s.id === event.id) ? t.steps.map((s) => (s.id === event.id ? event : s)) : [...t.steps, event] }))
        if (event.type === 'error') update(() => ({ status: 'error', error: event.message }))
        if (event.type === 'done') update(() => ({ status: 'done' }))
        if (event.data_changed) onDataChanged()
      }, control.current.signal)
    } catch (error) {
      update(() => (error.name === 'AbortError' ? { status: 'stopped' } : { status: 'error', error: error.message }))
    } finally {
      control.current = null
      setBusy(false)
    }
  }, [onDataChanged])

  useEffect(() => {
    if (question) { onAsked(); send(question) }
  }, [question, onAsked, send])

  // Follow the answer, unless the reader has scrolled up.
  useEffect(() => {
    if (!active || !turns.length) return
    const gap = document.documentElement.scrollHeight - window.innerHeight - window.scrollY
    if (gap < 260 || turns.at(-1).text === '') end.current?.scrollIntoView({ block: 'end' })
  }, [turns, active])

  const clear = async () => {
    try { await api.clearChat(); setTurns([]) } catch (error) { notify(error.message, true) }
  }

  return (
    <div className="chat">
      <div className="row between chat-head">
        <h1>Assistant</h1>
        {turns.length > 0 && !busy && <button className="btn ghost" onClick={clear}>Clear chat</button>}
      </div>
      {health?.mode === 'demo' && <p className="notice">Demo mode: answers come from fixed templates, not an AI model. Add an API key in <code>backend/.env</code> to turn on the full assistant.</p>}

      {turns.length === 0 && (
        <div className="starters">
          <p className="lede">Ask about your spending, set a budget, or get a money question answered with sources. You can also paste a bank message.</p>
          <ul>{STARTERS.map((s) => <li key={s}><button onClick={() => send(s)}>{s}</button></li>)}</ul>
        </div>
      )}

      <div className="turns" aria-live="polite" aria-busy={busy}>
        {turns.map((t) => {
          const cited = t.sources.filter((s) => t.text.includes(`[${s.n}]`))
          return (
            <article key={t.id}>
              <motion.p className="question" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>{t.question}</motion.p>
              {t.steps.length > 0 && <Steps steps={t.steps} />}
              {t.status === 'working' && !t.text && !t.steps.some((s) => s.status === 'running') && <p className="thinking"><span className="sr">Thinking</span><i /><i /><i /></p>}
              <div className={`answer ${t.status}`}><Answer text={t.text} sources={t.sources} onSource={setSource} /></div>
              {t.status === 'stopped' && <p className="quiet">Stopped. This answer was not saved.</p>}
              {t.status === 'error' && <p className="problem" role="alert">{t.error} <button className="link" disabled={busy} onClick={() => { setTurns((all) => all.filter((x) => x.id !== t.id)); send(t.question) }}>Ask again</button></p>}
              {t.status === 'done' && cited.length > 0 && <div className="sources"><span>Sources</span>{cited.map((s) => <button key={s.n} onClick={() => setSource(s)}><b>{s.n}</b>{s.title}</button>)}</div>}
            </article>
          )
        })}
        <div ref={end} className="end" />
      </div>

      <form className="composer" onSubmit={(e) => { e.preventDefault(); send(input) }}>
        <label className="sr" htmlFor="ask">Your question</label>
        <textarea id="ask" ref={box} rows="1" maxLength={4000} value={input} placeholder="Ask about your money" onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(input) } }} />
        {busy ? <button type="button" className="send" onClick={() => control.current?.abort()} aria-label="Stop"><Square size={16} fill="currentColor" /></button>
          : <button className="send" disabled={!input.trim()} aria-label="Send"><ArrowUp size={20} /></button>}
      </form>
      <p className="fine">Sahayak gives general information, not financial advice. Check important figures.</p>

      <Dialog open={source !== null} title={source?.title} onClose={() => setSource(null)}><p>{source?.text}</p><p className="quiet">From Sahayak's knowledge base, {source?.category}</p></Dialog>
    </div>
  )
}
