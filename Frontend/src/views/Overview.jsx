import { useState } from 'react'
import { motion } from 'motion/react'
import { OctagonAlert, Sparkles, TrendingUp } from 'lucide-react'
import { api } from '../api'
import Counter from '../components/Counter'
import Dialog from '../components/Dialog'
import Ledger from '../components/Ledger'
import PaceChart from '../components/PaceChart'
import { dayMonth, daysAway, monthName, monthYear, rupees } from '../format'

const previousOf = (month) => {
  const [y, m] = month.split('-').map(Number)
  return m === 1 ? `${y - 1}-12` : `${y}-${String(m - 1).padStart(2, '0')}`
}

function Comparison({ o }) {
  if (o.previous_spent_same_days === null) return 'Add another month of messages to compare.'
  const change = Math.round(o.spent - o.previous_spent_same_days)
  const before = monthName(previousOf(o.month))
  const period = o.days_elapsed < o.days_in_month ? `by this day in ${before}` : `in ${before}`
  if (!change) return `The same as ${period}.`
  return `${rupees(Math.abs(change))} ${change > 0 ? 'more' : 'less'} than ${period}.`
}

export default function Overview({ data, onMonth, refresh, notify, onAsk }) {
  const { overview: o, items, categories, budget_categories: budgetable } = data
  const [filter, setFilter] = useState(null)
  const [editing, setEditing] = useState(null)
  const months = o.months.includes(o.month) ? o.months : [o.month, ...o.months]
  const status = Object.fromEntries(o.budgets.map((b) => [b.category, b]))
  const alerts = o.budgets.filter((b) => b.status !== 'ok')
  // Budgeted categories stay visible even before any spending.
  const bars = [...o.categories, ...o.budgets.filter((b) => !o.categories.some((c) => c.category === b.category)).map((b) => ({ category: b.category, spent: 0, share: 0, limit: b.limit }))]
  const largest = Math.max(...bars.map((c) => Math.max(c.spent, c.limit ?? 0)), 1)

  const act = async (work, message) => {
    try {
      const result = await work()
      await refresh()
      notify(typeof message === 'function' ? message(result) : message)
    } catch (error) { notify(error.message, true) }
  }
  const showCategory = (category) => {
    setFilter(category)
    document.getElementById('payments').scrollIntoView({ behavior: 'smooth' })
  }
  const saveBudget = (event) => {
    event.preventDefault()
    const limit = Number(new FormData(event.currentTarget).get('limit'))
    const category = editing
    setEditing(null)
    act(() => api.setBudget(category, limit || null), limit ? `${category} limit saved` : `${category} limit removed`)
  }

  return (
    <div className="page">
      <div className="headline">
        <label className="month"><span className="sr">Month</span>
          <select value={o.month} onChange={(e) => { onMonth(e.target.value); setFilter(null) }}>{months.map((m) => <option key={m} value={m}>{monthYear(m)}</option>)}</select></label>
        <h1><span className="headline-label">You spent</span> <Counter value={o.spent} /></h1>
        <p className="lede"><Comparison o={o} /></p>
      </div>

      <PaceChart daily={o.daily} month={o.month} previousMonth={previousOf(o.month)} daysInMonth={o.days_in_month} />

      <dl className="aside-figures">
        <div><dt>Money in</dt><dd>{rupees(o.income)}</dd></div>
        <div><dt>Invested</dt><dd>{rupees(o.invested)}</dd></div>
        <div><dt>Sent to people</dt><dd>{rupees(o.transferred)}</dd></div>
      </dl>

      {(alerts.length > 0 || o.unusual.length > 0 || o.needs_review > 0) && (
        <section className="attention" aria-labelledby="attention-title">
          <h2 id="attention-title">Worth a look</h2>
          <ul>
            {alerts.map((b) => (
              <li key={b.category} className={b.status}>
                {b.status === 'over' ? <OctagonAlert size={20} aria-hidden="true" /> : <TrendingUp size={20} aria-hidden="true" />}
                <span><b>{b.category}</b> {b.status === 'over' ? `is ${rupees(-b.remaining)} over its limit.` : b.projected > b.limit ? `is on pace for ${rupees(b.projected)}, above its ${rupees(b.limit)} limit.` : `has ${rupees(b.remaining)} left of ${rupees(b.limit)}.`}</span>
              </li>
            ))}
            {o.unusual.map((u) => <li key={u.id}><Sparkles size={20} aria-hidden="true" /><span><b>{u.merchant}</b> on {dayMonth(u.date)} was {rupees(u.amount)}, {u.times_usual} times your usual {u.category} payment.</span></li>)}
            {o.needs_review > 0 && <li><Sparkles size={20} aria-hidden="true" /><span><button className="link" onClick={() => showCategory('review')}>Check {o.needs_review} {o.needs_review === 1 ? 'payment' : 'payments'}</button> where the category is a guess.</span></li>}
          </ul>
          <button className="btn" onClick={() => onAsk('How am I doing on my budgets this month, and where could I cut back?')}>Ask where to cut back</button>
        </section>
      )}

      <div className="split">
        <section aria-labelledby="where-title">
          <h2 id="where-title">Where it went</h2>
          {bars.length === 0 && <p className="quiet">No spending in {monthName(o.month)}.</p>}
          <ul className="bars">
            {bars.map((c, i) => (
              <li key={c.category}>
                <div className="bar-head">
                  <button className="link" onClick={() => showCategory(c.category)}>{c.category}</button>
                  <span><b>{rupees(c.spent)}</b>{c.limit ? ` of ${rupees(c.limit)}` : ''}</span>
                </div>
                <div className="bar" title={`${c.share}% of spending`}>
                  <motion.i className={status[c.category]?.status} initial={{ scaleX: 0 }} animate={{ scaleX: c.spent / largest }} transition={{ delay: 0.15 + i * 0.05, duration: 0.7, ease: [0.22, 1, 0.36, 1] }} />
                  {c.limit && <span className="limit" style={{ left: `${(100 * c.limit) / largest}%` }} />}
                </div>
                {budgetable.includes(c.category) && <button className="set" onClick={() => setEditing(c.category)} aria-label={`${c.limit ? 'Change' : 'Set'} limit for ${c.category}`}>{c.limit ? 'Change limit' : 'Set limit'}</button>}
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="bills-title">
          <h2 id="bills-title">Coming up</h2>
          {o.bills.length === 0 ? <p className="quiet">Monthly bills appear here once Sahayak has seen two payments to the same place, a month apart.</p> : (
            <ol className="bills">
              {o.bills.map((b) => (
                <li key={b.merchant}><time dateTime={b.next_date}>{dayMonth(b.next_date)}</time><span>{b.merchant}<small>{daysAway(b.days_away)}{b.confidence === 'medium' ? ', seen twice so far' : ''}</small></span><b>{rupees(b.amount)}</b></li>
              ))}
            </ol>
          )}
        </section>
      </div>

      <Ledger items={items.filter((t) => filter === 'review' || t.txn_date.startsWith(o.month))} categories={categories} filter={filter} onFilter={setFilter}
        onCategory={(t, category) => act(() => api.setCategory(t.id, category), (r) => `${t.merchant} is now ${category}${r.updated > 1 ? ` (${r.updated} payments)` : ''}`)}
        onRemove={(t) => act(() => api.removeTransaction(t.id), `Deleted ${t.merchant}, ${rupees(t.amount)}`)} />

      <Dialog open={editing !== null} title={`Monthly limit for ${editing}`} onClose={() => setEditing(null)}>
        <form onSubmit={saveBudget}>
          <label className="field">Limit in rupees<input name="limit" type="number" min="1" max="100000000" step="1" inputMode="numeric" data-autofocus defaultValue={status[editing]?.limit} /></label>
          <p className="quiet">Leave it empty to remove the limit.</p>
          <div className="row end"><button className="btn primary">Save limit</button></div>
        </form>
      </Dialog>
    </div>
  )
}
