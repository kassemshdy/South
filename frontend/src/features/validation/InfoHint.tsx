import { Info } from 'lucide-react'
import { useId, useState, type ReactNode } from 'react'

/**
 * A topic with its explanation one tap away (the owners' request, 24 Dec
 * 2026: "a description near every topic"). A tap, not a hover, because
 * most owners are on a phone, where a hover tooltip never appears.
 */
export function InfoHint({ label, hint }: { label: ReactNode; hint: string }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  return (
    <span className="inline">
      {label}
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-controls={id}
        aria-label={hint}
        title={hint}
        className="ms-1 inline-flex h-5 w-5 items-center justify-center rounded-full align-middle text-ink-400 hover:bg-sand-100 hover:text-brand-700"
      >
        <Info className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      {open ? (
        <span id={id} className="mt-1 block rounded-lg bg-sand-50 px-2.5 py-1.5 text-xs font-normal leading-relaxed text-ink-600">
          {hint}
        </span>
      ) : null}
    </span>
  )
}
