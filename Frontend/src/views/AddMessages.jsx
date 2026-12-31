import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { api } from '../api'
import SmsHighlight from '../components/SmsHighlight'
import { dayMonth, rupees } from '../format'

const EXAMPLE = `Your HDFC Bank Account XXXX1234 has been debited with INR 450.00 on 21-Feb-26. Info: SWIGGY. Available Bal: INR 12,340.50.

Rs.350 paid to Raj Kirana Store via Google Pay on 21 Feb 2026 at 09:15 AM. UPI Ref: 1234567890.

482913 is your OTP for Rs.500 at AMAZON. Do not share it.`

export default function AddMessages({ onSaved, onSample, notify }) {
  const [text, setText] = useState('')
  const [items, setItems] = useState([])
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const control = new AbortController()
    const timer = setTimeout(async () => {
      if (!text.trim()) { setItems([]); setError(null); return }
      try {
        setItems((await api.preview(text, control.signal)).items)
        setError(null)
      } catch (e) {
        if (e.name !== 'AbortError') setError(e.message)
      }
    }, 450)
    return () => { clearTimeout(timer); control.abort() }
  }, [text])

  const good = items.filter((i) => i.ok).length

  const save = async () => {
    setSaving(true)
    try {
      const r = await api.addMessages(text)
      notify([`Added ${r.added} payment${r.added === 1 ? '' : 's'}`, r.duplicates && `${r.duplicates} already saved`, r.needs_review && `${r.needs_review} to check`].filter(Boolean).join(', '))
      await onSaved()
    } catch (e) {
      notify(e.message, true)
      setSaving(false)
    }
  }

  return (
    <div className="page">
      <h1>Add messages</h1>
      <p className="lede">Copy payment messages from your phone and paste them here, with a blank line between each one. Sahayak saves the payment details, not the message.</p>
      <div className="add">
        <div>
          <label className="field">Bank or UPI messages
            <textarea rows="12" maxLength={50000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Rs.350 paid to Raj Kirana Store via Google Pay on 21 Feb 2026…" /></label>
          <div className="row">
            <button className="btn primary" disabled={!good || saving} onClick={save}>{saving ? 'Adding…' : good ? `Add ${good} payment${good === 1 ? '' : 's'}` : 'Add payments'}</button>
            {!text && <button className="btn" onClick={() => setText(EXAMPLE)}>Show an example</button>}
            {!text && <button className="btn" onClick={onSample}>Load sample data</button>}
          </div>
        </div>
        <section aria-labelledby="read-title">
          <h2 id="read-title">What Sahayak read</h2>
          {error && <p className="problem" role="alert">{error}</p>}
          {!items.length && !error && <p className="quiet">Each message appears here with the amount, merchant and date marked, so you can check it before adding.</p>}
          <ul className="readings">
            <AnimatePresence initial={false}>
              {items.slice(0, 30).map((item, i) => (
                <motion.li key={item.text + i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                  <SmsHighlight text={item.text} spans={item.spans} delay={Math.min(i, 6) * 0.12} muted={!item.ok} />
                  {item.ok ? (
                    <div className="reading"><span>{dayMonth(item.transaction.txn_date)}</span><b>{item.transaction.merchant}</b><span>{item.transaction.category}{item.transaction.needs_review ? ', please check' : ''}</span><b>{item.transaction.direction === 'credit' ? '+' : ''}{rupees(item.transaction.amount)}</b></div>
                  ) : <p className="skipped">Skipped. {item.reason}</p>}
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
          {items.length > 30 && <p className="quiet">And {items.length - 30} more.</p>}
        </section>
      </div>
    </div>
  )
}
