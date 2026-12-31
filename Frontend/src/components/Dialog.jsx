import { useEffect, useId, useRef } from 'react'
import { X } from 'lucide-react'

/** The browser's own modal: it traps focus and closes on Escape. */
export default function Dialog({ open, title, onClose, children }) {
  const ref = useRef(null)
  const id = useId()

  useEffect(() => {
    if (open && !ref.current.open) {
      ref.current.showModal()
      ref.current.querySelector('[data-autofocus]')?.focus() // React's autoFocus runs before the dialog opens
    }
    if (!open && ref.current.open) ref.current.close()
  }, [open])

  return (
    <dialog ref={ref} aria-labelledby={id} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      {open && (
        <div className="dialog-body">
          <div className="row between"><h2 id={id}>{title}</h2><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={20} /></button></div>
          {children}
        </div>
      )}
    </dialog>
  )
}
