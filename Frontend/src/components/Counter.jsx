import { useEffect, useRef } from 'react'
import { animate, useReducedMotion } from 'motion/react'
import { rupees } from '../format'

/** Rolls from the last value to the new one. */
export default function Counter({ value }) {
  const ref = useRef(null)
  const last = useRef(0)
  const calm = useReducedMotion()

  useEffect(() => {
    if (calm) {
      last.current = value
      ref.current.textContent = rupees(value)
      return
    }
    const run = animate(last.current, value, {
      duration: 0.9,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (v) => { last.current = v; if (ref.current) ref.current.textContent = rupees(v) },
    })
    return () => run.stop()
  }, [value, calm])

  return <><span ref={ref} aria-hidden="true">{rupees(0)}</span><span className="sr">{rupees(value)}</span></>
}
