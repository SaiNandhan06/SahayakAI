import { useCallback, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { AnimatePresence, motion } from 'motion/react'
import { FlaskConical, LayoutGrid, MessageCircle, MessageSquarePlus, Moon, Sun, Trash2 } from 'lucide-react'
import { api } from './api'
import Dialog from './components/Dialog'
import Welcome from './components/Welcome'
import Overview from './views/Overview'
import AddMessages from './views/AddMessages'
import Assistant from './views/Assistant'
import Report from './views/Report'

const VIEWS = [
  { id: 'overview', label: 'Overview', icon: LayoutGrid },
  { id: 'add', label: 'Add messages', icon: MessageSquarePlus },
  { id: 'assistant', label: 'Assistant', icon: MessageCircle },
  { id: 'report', label: 'How well it works', short: 'Accuracy', icon: FlaskConical },
]

const readHash = () => VIEWS.find((v) => `#${v.id}` === window.location.hash)?.id ?? 'overview'

function useTheme() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme)

  const toggle = (event) => {
    const next = theme === 'dark' ? 'light' : 'dark'
    const apply = () => {
      document.documentElement.dataset.theme = next
      try { localStorage.setItem('sahayak.theme', next) } catch { /* the choice lasts until reload */ }
      flushSync(() => setTheme(next))
    }
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (!document.startViewTransition || calm) return apply()

    // The new theme opens as a circle from the button that was pressed.
    const box = event.currentTarget.getBoundingClientRect()
    const x = box.left + box.width / 2
    const y = box.top + box.height / 2
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))
    document.startViewTransition(apply).ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 550, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', pseudoElement: '::view-transition-new(root)' },
      )
    }).catch(() => { /* the theme still changed, only the animation was skipped */ })
  }
  return [theme, toggle]
}

export default function App() {
  const [view, setView] = useState(readHash)
  const [theme, toggleTheme] = useTheme()
  const [health, setHealth] = useState(null)
  const [data, setData] = useState({ status: 'loading' })
  const [month, setMonth] = useState(null)
  const [toast, setToast] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const [question, setQuestion] = useState(null)
  const [workspace, setWorkspace] = useState(0) // changes when everything is deleted, to reset the chat
  const latest = useRef(0)

  const notify = useCallback((text, bad = false) => setToast({ text, bad, id: Date.now() }), [])

  const refresh = useCallback(async () => {
    const ticket = ++latest.current
    try {
      const [overview, transactions] = await Promise.all([api.overview(month), api.transactions()])
      if (ticket === latest.current) setData({ status: 'ready', overview, ...transactions })
    } catch (error) {
      if (ticket === latest.current) setData((old) => (old.status === 'ready' ? old : { status: 'error', message: error.message }))
      if (ticket === latest.current) notify(error.message, true)
    }
  }, [month, notify])

  useEffect(() => { refresh() }, [refresh])
  useEffect(() => { api.health().then(setHealth).catch(() => setHealth(null)) }, [])
  useEffect(() => {
    const onHash = () => setView(readHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(null), toast.bad ? 7000 : 4000)
    return () => clearTimeout(timer)
  }, [toast])
  useEffect(() => { window.scrollTo(0, 0) }, [view])

  const go = useCallback((id) => { window.location.hash = id }, [])
  const ask = (text) => { setQuestion(text); go('assistant') }

  const loadSample = async () => {
    try {
      const { added } = await api.loadSample()
      setMonth(null)
      await refresh()
      notify(added ? `Added ${added} sample payments` : 'The sample payments are already here')
      go('overview')
    } catch (error) { notify(error.message, true) }
  }

  const deleteEverything = async () => {
    setConfirming(false)
    try {
      await api.deleteEverything()
      setMonth(null)
      setWorkspace((n) => n + 1)
      await refresh()
      notify('All your data was deleted')
      go('overview')
    } catch (error) { notify(error.message, true) }
  }

  const empty = data.status === 'ready' && data.items.length === 0

  return (
    <div className="shell">
      <header className="rail">
        <a className="brand" href="#overview"><img src="/icon.png" alt="" width="40" height="40" /><span>Sahayak</span></a>
        <nav aria-label="Main">
          {VIEWS.map(({ id, label, short, icon: Icon }) => (
            <a key={id} href={`#${id}`} aria-label={label} aria-current={view === id ? 'page' : undefined}>
              {view === id && <motion.span layoutId="nav-pill" className="nav-pill" transition={{ type: 'spring', stiffness: 420, damping: 36 }} />}
              <Icon size={20} aria-hidden="true" />
              <span className="nav-long">{label}</span><span className="nav-short">{short ?? label.replace(' messages', '')}</span>
            </a>
          ))}
        </nav>
        <div className="rail-foot">
          <button className="btn ghost" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Use light theme' : 'Use dark theme'}>
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}<span>{theme === 'dark' ? 'Light theme' : 'Dark theme'}</span>
          </button>
          <button className="btn ghost" onClick={() => setConfirming(true)} aria-label="Delete my data"><Trash2 size={18} /><span>Delete my data</span></button>
        </div>
      </header>

      <main>
        {/* The assistant stays mounted, so an answer keeps streaming while you look at another page. */}
        <div hidden={view !== 'assistant'}>
          <Assistant key={workspace} active={view === 'assistant'} question={question} onAsked={() => setQuestion(null)}
            health={health} onDataChanged={refresh} notify={notify} />
        </div>
        <AnimatePresence mode="wait" initial={false}>
          {view !== 'assistant' && (
            <motion.div key={view} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.16 }}>
              {view === 'overview' && data.status === 'loading' && <div className="skeleton" role="status"><span className="sr">Loading your overview</span><i /><i /><i /></div>}
              {view === 'overview' && data.status === 'error' && (
                <div className="page"><h1>Could not load your overview</h1><p className="lede">{data.message}</p><button className="btn primary" onClick={refresh}>Try again</button></div>
              )}
              {view === 'overview' && data.status === 'ready' && (empty
                ? <Welcome onSample={loadSample} onAdd={() => go('add')} />
                : <Overview data={data} onMonth={setMonth} refresh={refresh} notify={notify} onAsk={ask} />)}
              {view === 'add' && <AddMessages notify={notify} onSample={loadSample} onSaved={async () => { setMonth(null); await refresh(); go('overview') }} />}
              {view === 'report' && <Report />}
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      <div aria-live="polite" className="toast-area">
        <AnimatePresence>
          {toast && (
            <motion.div key={toast.id} className={`toast ${toast.bad ? 'bad' : ''}`} initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 12 }}>
              {toast.text}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <Dialog open={confirming} title="Delete all your data?" onClose={() => setConfirming(false)}>
        <p>This removes every payment, budget and chat in this workspace. It cannot be undone.</p>
        <div className="row end">
          <button className="btn" onClick={() => setConfirming(false)}>Keep my data</button>
          <button className="btn danger" onClick={deleteEverything}>Delete everything</button>
        </div>
      </Dialog>
    </div>
  )
}
