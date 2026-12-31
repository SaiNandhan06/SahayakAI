import { useEffect, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import SmsHighlight from './SmsHighlight'

const EXAMPLES = [
  { text: 'Your HDFC Bank Account XXXX1234 has been debited with INR 450.00 on 21-Feb-26. Info: SWIGGY.', pick: ['INR 450.00', '21-Feb-26', 'SWIGGY'], row: ['21 Feb', 'Swiggy', 'Food & Dining', '₹450'] },
  { text: 'Dear customer, your A/c XX5678 is debited by Rs.1,240 on 22Feb26 trf to IRCTC. Ref 634512345678. -SBI', pick: ['Rs.1,240', '22Feb26', 'IRCTC'], row: ['22 Feb', 'IRCTC', 'Travel', '₹1,240'] },
  { text: 'Rs.350 paid to Raj Kirana Store via Google Pay on 23 Feb 2026. UPI Ref: 1234567890.', pick: ['Rs.350', 'Raj Kirana Store', '23 Feb 2026'], row: ['23 Feb', 'Raj Kirana Store', 'Groceries', '₹350'] },
].map((e) => ({ ...e, spans: e.pick.map((p) => ({ field: 'x', start: e.text.indexOf(p), end: e.text.indexOf(p) + p.length })) }))

export default function Welcome({ onSample, onAdd }) {
  const calm = useReducedMotion()
  const [step, setStep] = useState(calm ? EXAMPLES.length - 1 : 0)
  const [written, setWritten] = useState(calm ? EXAMPLES.length : 0)
  const [busy, setBusy] = useState(false)

  // Plays once: each message is marked up, then written into the ledger.
  useEffect(() => {
    if (calm) return
    const write = setTimeout(() => setWritten(step + 1), 1750)
    const next = step < EXAMPLES.length - 1 ? setTimeout(() => setStep(step + 1), 2700) : undefined
    return () => { clearTimeout(write); clearTimeout(next) }
  }, [step, calm])

  const example = EXAMPLES[step]
  return (
    <div className="welcome">
      <div className="welcome-copy">
        <h1>Your bank already texts you where the money goes. Sahayak reads it.</h1>
        <p className="lede">Paste your bank and UPI messages to get spending by category, budget alerts and upcoming bills. No bank login needed.</p>
        <div className="row">
          <button className="btn primary" disabled={busy} onClick={async () => { setBusy(true); await onSample(); setBusy(false) }}>{busy ? 'Adding sample data…' : 'Try with sample data'}</button>
          <button className="btn" onClick={onAdd}>Paste my messages</button>
        </div>
      </div>
      <div className="demo" aria-hidden="true">
        <div className="demo-phone">
          <AnimatePresence mode="wait">
            <motion.div key={step} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -14 }} transition={{ duration: 0.25 }}>
              <SmsHighlight text={example.text} spans={example.spans} delay={0.4} />
            </motion.div>
          </AnimatePresence>
        </div>
        <div className="demo-ledger">
          {EXAMPLES.map(({ row }, i) => (
            <div className="demo-line" key={row[1]}>
              {i < written && (
                <motion.div className="demo-row" initial={calm ? false : { opacity: 0, y: -46, scale: 1.03 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ type: 'spring', stiffness: 260, damping: 26 }}>
                  <span>{row[0]}</span><b>{row[1]}</b><span>{row[2]}</span><b>{row[3]}</b>
                </motion.div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
