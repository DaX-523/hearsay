// Small pieces that every screen uses.
import { type ComponentProps, type ReactNode, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import type { Character } from './api'
import { fabric } from './fabric'

export const firstName = (name: string) => name.split(' ')[0] ?? name

/** The heading of a screen. It takes the focus when the screen opens, so a keyboard or a screen reader starts here. */
export function Title({ children, className = '', focus = true }: { children: ReactNode; className?: string; focus?: boolean }) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (focus) ref.current?.focus({ preventScroll: true })
    scrollTo(0, 0)
    document.title = [...new Set([ref.current?.textContent, 'Hearsay'])].join(' - ')
  }, [focus])
  return <h1 ref={ref} tabIndex={-1} className={className}>{children}</h1>
}

export function Loading({ what }: { what: string }) {
  return <p role="status" className="py-3">Loading {what}…</p>
}

export function Problem({ error, retry }: { error: Error | null | undefined; retry?: () => void }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    box.current?.scrollIntoView({ block: 'nearest' }) // it can be below the edge of the screen
  }, [error])
  if (!error) return null
  return (
    <div role="alert" ref={box} className="problem my-3 scroll-my-4">
      <p>{error.message}</p>
      {retry && <button className="quiet mt-1 font-bold" onClick={retry}>Try again</button>}
    </div>
  )
}

/** A button that can wait. A `disabled` button would throw away the keyboard focus, so this one only ignores clicks. */
export function Act({ waiting = false, className = 'act', onClick, ...rest }: ComponentProps<'button'> & { waiting?: boolean }) {
  return (
    <button type="button" {...rest} className={className} aria-disabled={waiting || undefined}
      onClick={(event) => (waiting ? event.preventDefault() : onClick?.(event))} />
  )
}

/** A button that asks first. The focus goes to the safe answer, and back to the button when you take that. */
export function Ask({ label, about, look = 'act', question, yes, busy = yes, no, waiting, error, onYes }: {
  label: string
  about?: string // for a screen reader, when the label alone is not clear
  look?: string
  question: string
  yes: string
  busy?: string
  no: string
  waiting: boolean
  error?: Error | null
  onYes: () => void
}) {
  const [open, setOpen] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  const close = () => {
    flushSync(() => setOpen(false))
    opener.current?.focus()
  }
  if (!open) return <button type="button" ref={opener} className={look} aria-label={about} onClick={() => setOpen(true)}>{label}</button>
  return (
    <div role="group" aria-label={question} className="sheet w-full max-w-[36rem] p-4" onKeyDown={(event) => event.key === 'Escape' && close()}>
      <p className="font-bold">{question}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" autoFocus className="act" onClick={close}>{no}</button>
        <Act className="act act-main" waiting={waiting} onClick={onYes}>{waiting ? busy : yes}</Act>
      </div>
      <Problem error={error} />
    </div>
  )
}

/** A piece of someone's curtain. Their name always stands beside it. */
export function Swatch({ curtain, className = 'h-8 w-8' }: { curtain: string; className?: string }) {
  return <span aria-hidden className={`swatch folds ${className}`} style={fabric(curtain, 0.8)} />
}

/** One thing that somebody says, set like a play and not like a chat. */
export function Line({ who, curtain, children }: { who: string; curtain: string; children: ReactNode }) {
  return (
    <div className="line">
      <span aria-hidden className="edge" style={fabric(curtain, 0.55)} />
      <p><b>{who}</b><span className="sr-only">: </span><br aria-hidden />{children}</p>
    </div>
  )
}

export function BackHome() {
  return <a href="#/" className="quiet alone font-bold">Back to the building</a>
}

/** A window in the front of the building, with its curtains. Open and lit means: something new to say. */
export function Pane({ curtain, lit = false, children, className = '' }: {
  curtain?: string
  lit?: boolean
  children?: ReactNode
  className?: string
}) {
  return (
    <span className={`window ${className}`} data-lit={lit}>
      {curtain && <span aria-hidden className="curtain folds" style={fabric(curtain)} />}
      {curtain && <span aria-hidden className="curtain folds" style={fabric(curtain)} />}
      {children}
    </span>
  )
}

/** ['Talks a lot', 'Easily swayed'] becomes 'Talks a lot, easily swayed.' */
export const sentence = (parts: string[]) => `${parts.map((p, i) => (i ? p[0]?.toLowerCase() + p.slice(1) : p)).join(', ')}.`

/** ['June', 'Bram', 'Odile'] becomes 'June, Bram and Odile'. */
export const names = (all: string[]) => [all.slice(0, -1).join(', '), all.at(-1)].filter(Boolean).join(' and ')

export const byId = (characters: Character[]) => new Map(characters.map((c) => [c.id, c]))
