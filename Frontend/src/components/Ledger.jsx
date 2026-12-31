import { useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { CircleHelp, Search, Trash2 } from 'lucide-react'
import { dayMonth, rupees } from '../format'

const PAGE = 12

export default function Ledger({ items, categories, filter, onFilter, onCategory, onRemove }) {
  const [query, setQuery] = useState('')
  const [shown, setShown] = useState(PAGE)

  const rows = useMemo(() => {
    const wanted = query.trim().toLowerCase()
    return items.filter((t) => (!wanted || t.merchant.toLowerCase().includes(wanted))
      && (!filter || (filter === 'review' ? t.needs_review : t.category === filter)))
  }, [items, query, filter])

  return (
    <section className="ledger" id="payments" aria-labelledby="payments-title">
      <div className="section-head">
        <h2 id="payments-title">Payments</h2>
        <div className="row">
          <label className="search"><Search size={16} aria-hidden="true" /><span className="sr">Search by merchant</span>
            <input type="search" value={query} placeholder="Search merchants" onChange={(e) => { setQuery(e.target.value); setShown(PAGE) }} /></label>
          <label><span className="sr">Filter by category</span>
            <select value={filter ?? ''} onChange={(e) => { onFilter(e.target.value || null); setShown(PAGE) }}>
              <option value="">All categories</option><option value="review">Needs checking</option><option>Income</option>
              {categories.map((c) => <option key={c}>{c}</option>)}
            </select></label>
        </div>
      </div>
      {rows.length === 0 ? <p className="quiet">No payments match. Try another name or category.</p> : (
        <ul className="rows">
          <AnimatePresence initial={false}>
            {rows.slice(0, shown).map((t) => (
              <motion.li key={t.id} layout="position" exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.22 }}>
                <span className="when">{dayMonth(t.txn_date)}</span>
                <span className="who">{t.merchant}<small>{[t.bank, t.account_last4 && `ending ${t.account_last4}`].filter(Boolean).join(', ')}</small></span>
                <span className="what">
                  {t.direction === 'credit' ? 'Income' : (
                    <>
                      <select aria-label={`Category for ${t.merchant}`} value={t.category} onChange={(e) => onCategory(t, e.target.value)}>{categories.map((c) => <option key={c}>{c}</option>)}</select>
                      {t.needs_review && <button className="check" onClick={() => onCategory(t, t.category)} title="Sahayak was not sure. Pick a category, or press to keep this one."><CircleHelp size={15} aria-hidden="true" />Keep?</button>}
                    </>
                  )}
                </span>
                <span className={`much ${t.direction}`}>{t.direction === 'credit' ? '+' : ''}{rupees(t.amount)}</span>
                <button className="icon-btn" onClick={() => onRemove(t)} aria-label={`Delete ${t.merchant}, ${rupees(t.amount)}`}><Trash2 size={16} /></button>
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}
      {rows.length > shown && <button className="btn" onClick={() => setShown(shown + 30)}>Show more ({rows.length - shown} left)</button>}
    </section>
  )
}
