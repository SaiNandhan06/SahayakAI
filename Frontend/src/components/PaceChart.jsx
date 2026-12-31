import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import { monthName, rupees, shortRupees } from '../format'

const HEIGHT = 250
const PAD = { top: 18, right: 16, bottom: 28, left: 52 }

function niceTicks(max) {
  const rough = max / 4
  const power = 10 ** Math.floor(Math.log10(rough))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough)
  const ticks = []
  for (let v = 0; v < max + step; v += step) ticks.push(v)
  return ticks
}

/** Running total for the month against the month before. */
export default function PaceChart({ daily, month, previousMonth, daysInMonth }) {
  const box = useRef(null)
  const [width, setWidth] = useState(0)
  const [day, setDay] = useState(null)

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)))
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [])

  const { current, previous } = daily
  const days = Math.max(daysInMonth, previous.length)
  const max = Math.max(...current, ...previous, 1)
  const ticks = niceTicks(max)
  const top = ticks.at(-1)
  const x = (d) => PAD.left + ((d - 1) / (days - 1)) * (width - PAD.left - PAD.right)
  const y = (v) => HEIGHT - PAD.bottom - (v / top) * (HEIGHT - PAD.top - PAD.bottom)
  const line = (values) => values.map((v, i) => `${i ? 'L' : 'M'}${x(i + 1).toFixed(1)},${y(v).toFixed(1)}`).join('')
  const names = [monthName(month), monthName(previousMonth)]

  const move = (event) => {
    const left = box.current.getBoundingClientRect().left
    const ratio = (event.clientX - left - PAD.left) / (width - PAD.left - PAD.right)
    setDay(Math.min(days, Math.max(1, Math.round(ratio * (days - 1)) + 1)))
  }
  const onKey = (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!step) return
    event.preventDefault()
    setDay((d) => Math.min(days, Math.max(1, (d ?? current.length) + step)))
  }

  return (
    <figure className="pace">
      <figcaption className="legend">
        <span><i className="key now" />{names[0]}</span>
        {previous.length > 0 && <span><i className="key before" />{names[1]}</span>}
      </figcaption>
      <div ref={box} className="plot" tabIndex={0} role="img" onPointerMove={move} onPointerLeave={() => setDay(null)} onKeyDown={onKey} onBlur={() => setDay(null)}
        aria-label={`Running total. ${names[0]}: ${rupees(current.at(-1) ?? 0)} by day ${current.length}.${previous.length ? ` ${names[1]}: ${rupees(previous.at(-1))} in total.` : ''} Use the arrow keys to read each day.`}>
        {width > 0 && (
          <svg width={width} height={HEIGHT} aria-hidden="true">
            {ticks.map((t) => (
              <g key={t}><line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} /><text className="tick" x={PAD.left - 8} y={y(t) + 4} textAnchor="end">{shortRupees(t)}</text></g>
            ))}
            {[1, 8, 15, 22, 29].filter((d) => d <= days).map((d) => <text key={d} className="tick" x={x(d)} y={HEIGHT - 8} textAnchor="middle">{d}</text>)}
            {previous.length > 0 && <path className="line before" d={line(previous)} />}
            <motion.path key={`a${month}`} className="area" d={`${line(current)}L${x(current.length)},${y(0)}L${x(1)},${y(0)}Z`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6, duration: 0.5 }} />
            <motion.path key={`l${month}`} className="line now" d={line(current)} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease: [0.65, 0, 0.35, 1] }} />
            {day && <line className="cross" x1={x(day)} x2={x(day)} y1={PAD.top} y2={y(0)} />}
            {previous[(day ?? 0) - 1] !== undefined && <circle className="dot before" cx={x(day)} cy={y(previous[day - 1])} r="4.5" />}
            {current[(day ?? current.length) - 1] !== undefined && <circle className="dot now" cx={x(day ?? current.length)} cy={y(current[(day ?? current.length) - 1])} r="5" />}
          </svg>
        )}
        {day && (
          <div className="tip" style={{ left: Math.min(Math.max(x(day), 90), width - 90) }}>
            <b>Day {day}</b>
            {current[day - 1] !== undefined && <span><i className="key now" />{rupees(current[day - 1])}</span>}
            {previous[day - 1] !== undefined && <span><i className="key before" />{rupees(previous[day - 1])}</span>}
          </div>
        )}
      </div>
    </figure>
  )
}
