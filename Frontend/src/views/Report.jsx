import { useEffect, useState } from 'react'
import { motion } from 'motion/react'
import { api } from '../api'

const percent = (v) => `${Math.round(v * 100)}%`

function Bars({ rows }) {
  return (
    <ul className="bars report">
      {rows.map(({ name, value, best }, i) => (
        <li key={name}>
          <div className="bar-head"><span>{name}</span><b>{percent(value)}</b></div>
          <div className="bar"><motion.i className={best ? '' : 'rest'} initial={{ scaleX: 0 }} animate={{ scaleX: value }} transition={{ delay: i * 0.07, duration: 0.7, ease: [0.22, 1, 0.36, 1] }} /></div>
        </li>
      ))}
    </ul>
  )
}

function Confusion({ labels, matrix }) {
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Predictions by category">
      <table className="confusion">
        <caption>Each row is the true category and each column is what the model chose. The diagonal is correct.</caption>
        <thead><tr><td />{labels.map((l) => <th key={l} scope="col"><span>{l}</span></th>)}</tr></thead>
        <tbody>
          {matrix.map((row, r) => {
            const total = row.reduce((a, b) => a + b, 0) || 1
            return <tr key={labels[r]}><th scope="row">{labels[r]}</th>{row.map((n, c) => <td key={labels[c]} className={n / total > 0.55 ? 'deep' : ''} style={{ '--share': `${Math.round((n / total) * 100)}%` }}>{n || ''}</td>)}</tr>
          })}
        </tbody>
      </table>
    </div>
  )
}

export default function Report() {
  const [state, setState] = useState({ status: 'loading' })
  const load = () => api.report().then((report) => setState({ status: 'ready', report })).catch((e) => setState({ status: 'error', message: e.message }))
  useEffect(() => { load() }, [])

  if (state.status === 'loading') return <div className="skeleton" role="status"><span className="sr">Loading</span><i /><i /><i /></div>
  if (state.status === 'error') return <div className="page"><h1>How well it works</h1><p className="problem" role="alert">{state.message} <button className="link" onClick={load}>Try again</button></p></div>

  const { classifier: c, retrieval: r } = state.report
  return (
    <div className="page prose-page">
      <h1>How well it works</h1>
      <p className="lede">Sahayak's models are scored on names and questions kept out of training. These are the results, mistakes included.</p>

      {c && (
        <section>
          <h2>Choosing a category</h2>
          <p>The test uses {c.merchants.challenge} merchants the model never saw while it learned from {c.merchants.known} others. When it is confident enough to skip your review, it is right <b>{percent(c.challenge.with_threshold.accuracy_when_accepted)}</b> of the time. That covers {percent(c.challenge.with_threshold.auto_accepted)} of payments; it asks you about the rest.</p>
          <h3>Correct on unseen merchants, with no review</h3>
          <Bars rows={[
            { name: 'Sahayak: spelling and meaning together', value: c.challenge.blend.accuracy, best: true },
            { name: 'Spelling patterns only (TF-IDF)', value: c.challenge.tfidf.accuracy },
            { name: 'Meaning only (embeddings)', value: c.challenge.embedding.accuracy },
            { name: 'Keyword list', value: c.challenge.keywords.accuracy },
          ]} />
          <p className="quiet">In a tougher test, 5-fold cross-validation split by merchant, the combined model scores {percent(c.cross_validation.blend.accuracy)}. The names are real, but the bank-style noise added around them is synthetic.</p>
          <h3>Where it gets confused</h3>
          <Confusion {...c.confusion} />
        </section>
      )}
      {r && (
        <section>
          <h2>Finding the right article</h2>
          <p>The assistant answers general questions from {r.documents} short articles. Over {r.questions} test questions, the right article came first {percent(r.hybrid.hit_at_1)} of the time and was in the top four {percent(r.hybrid.hit_at_4)} of the time.</p>
          <h3>Right article ranked first</h3>
          <Bars rows={[
            { name: 'Sahayak: both searches merged', value: r.hybrid.hit_at_1, best: true },
            { name: 'Exact words only (BM25)', value: r.bm25.hit_at_1 },
            { name: 'Meaning only (embeddings)', value: r.dense.hit_at_1 },
          ]} />
          {r.misses.length > 0 && <><h3>Questions it still misses</h3><ul className="misses">{r.misses.map((m) => <li key={m}>{m}</li>)}</ul></>}
        </section>
      )}
      {!c && !r && <p className="quiet">No results yet. Run the training and evaluation scripts first.</p>}
    </div>
  )
}
