import { motion } from 'motion/react'

const NAMES = { amount: 'Amount', merchant: 'Merchant', date: 'Date', account: 'Account' }

/** Shows a bank message with the parts Sahayak read marked, as if with a highlighter pen. */
export default function SmsHighlight({ text, spans = [], delay = 0, muted = false }) {
  const parts = []
  let at = 0
  spans.forEach((span, i) => {
    if (span.start < at) return
    parts.push(<span key={`t${i}`}>{text.slice(at, span.start)}</span>)
    parts.push(
      <motion.mark key={`m${i}`} title={NAMES[span.field]} initial={{ backgroundSize: '0% 100%' }} animate={{ backgroundSize: '100% 100%' }}
        transition={{ delay: delay + i * 0.28, duration: 0.45, ease: [0.65, 0, 0.35, 1] }}>
        {text.slice(span.start, span.end)}
      </motion.mark>,
    )
    at = span.end
  })
  parts.push(<span key="end">{text.slice(at)}</span>)
  return <p className={`sms ${muted ? 'muted' : ''}`}>{parts}</p>
}
