// Talking to people, in a flat or in the courtyard.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, Fragment, type ReactNode, useEffect, useRef, useState } from 'react'
import { ApiError, api, type Case, type Character, listen, type Message } from './api'
import { EndCase } from './case'
import { Act, byId, firstName, Line, Loading, names, Problem } from './parts'
import { DEMO } from './mode'
import { firstAfterNight, withNew } from './story'

type Saying = { who: number; text: string } // one person's reply so far

/** One place to talk. `path` is where its messages live. */
export function useTalk(path: string, place: 'private' | 'courtyard', only?: Character) {
  const client = useQueryClient()
  const key = ['messages', path]
  const messages = useQuery({ queryKey: key, queryFn: () => api<Message[]>('GET', `${path}/messages`) })
  const [draft, setDraft] = useState('')
  const [saying, setSaying] = useState<Saying[]>([]) // replies that are coming in
  const [note, setNote] = useState('')
  const [others, setOthers] = useState(false) // a reply is coming that this page did not ask for: after a reload, or in another tab

  const say = useMutation({
    mutationFn: ({ to, body }: { to: string; body?: object; words: string }) => api<Message[]>('POST', path + to, body),
    onMutate: () => setNote(''),
    onSuccess: (added) => client.setQueryData<Message[]>(key, (old = []) => withNew(old, added)),
    onError: (_, { to, words }) => to === '/messages' && setDraft(words), // it was not heard, so give it back
    onSettled: () => {
      setSaying([])
      client.invalidateQueries({ queryKey: ['building'] })
      client.invalidateQueries({ queryKey: ['case'] })
    },
  })
  const leave = useMutation({
    mutationFn: () => api('POST', `${path}/leave`),
    onSuccess: () => setNote(only ? 'You said goodbye. They are thinking about what you said.' : 'You said goodbye. They will remember what matters.'),
  })

  const onlyId = only?.id
  const mine = useRef(false)
  mine.current = say.isPending
  useEffect(
    () =>
      listen((event) => {
        const here = event.place === place && (!onlyId || event.character_id === onlyId)
        const look = () => client.invalidateQueries({ queryKey: ['messages', path] })
        if ((event.kind === 'connected' || (DEMO && event.kind === 'morning')) && !mine.current) look()
        if (here && !mine.current && event.kind === 'typing') {
          setOthers(true)
          look()
        }
        if (here && !mine.current && event.kind === 'message_done')
          look().then(() => {
            setSaying([])
            setOthers(false)
          })
        if (here && event.kind === 'sentence') {
          setSaying((old) => {
            const last = old.at(-1)
            const [who, text] = [event.character_id!, event.text ?? '']
            return last?.who === who ? [...old.slice(0, -1), { who, text: `${last.text} ${text}` }] : [...old, { who, text }]
          })
        }
        if (event.kind === 'memory_saved' && event.character_id) {
          client.invalidateQueries({ queryKey: ['notebook', event.character_id] })
          if (event.character_id === onlyId)
            setNote(event.problem ?? (event.count ? `They will remember ${event.count} new thing${event.count === 1 ? '' : 's'} about you.` : 'They heard nothing new to remember about you.'))
        }
      }),
    [client, onlyId, path, place],
  )
  return { messages, draft, setDraft, saying, others, note, say, leave, busy: say.isPending || others }
}

/** What was said, set like the pages of a play. */
export function Script({ talk, people, empty, now, news, className = 'h-[max(16rem,calc(100dvh-23rem))]' }: {
  talk: ReturnType<typeof useTalk>
  people: Character[]
  empty: string
  now: Case | null
  news?: string // they are waiting for you to say something
  className?: string
}) {
  const { messages, saying, say, others, busy } = talk
  const end = useRef<HTMLDivElement>(null)
  const fresh = useRef<HTMLHeadingElement>(null)
  const who = byId(people)
  const nights = firstAfterNight(messages.data ?? [], now?.mornings ?? [])
  useEffect(() => {
    // The braces matter: newer browsers return a Promise here, and React would take it for a cleanup function.
    if (DEMO && say.isIdle) fresh.current?.scrollIntoView({ block: 'center' }) // a reader starts at what is new
    else end.current?.scrollIntoView({ block: 'nearest' })
  }, [messages.data, saying, busy])
  return (
    <div role="log" aria-label="What was said" tabIndex={0} id="said" className={`relative space-y-5 overflow-y-auto p-4 sm:p-6 ${className}`}>
      {messages.isPending && <Loading what="what was said" />}
      <Problem error={messages.error} retry={() => messages.refetch()} />
      {messages.data?.length === 0 && !busy && !news && <p className="max-w-[32rem]">{empty}</p>}
      {messages.data?.map((m) => (
        <Fragment key={m.id}>
          {nights.has(m.id) && (
            <h2 ref={m.fresh && !talk.messages.data?.find((other) => other.fresh && other.id < m.id) ? fresh : undefined} className="border-b-2 border-ledge pb-1 text-base">
              After night {nights.get(m.id)}{DEMO && m.present && `. ${names(m.present.map((id) => firstName(who.get(id)?.name ?? '')))} came down.`}
            </h2>
          )}
          <Said message={m} person={who.get(m.character_id ?? 0) ?? (people.length === 1 ? people[0] : undefined)} />
        </Fragment>
      ))}
      {news && !busy && messages.data && <p className="max-w-[32rem] font-bold"><mark>{news}</mark></p>}
      {(say.isPending || others) && (
        <>
          {say.isPending && <Line who="You" curtain="you">{say.variables.words}</Line>}
          {saying.map((s, i) => <Line key={i} who={who.get(s.who)?.name ?? ''} curtain={who.get(s.who)?.curtain ?? 'you'}>{s.text}</Line>)}
          {!saying.length && <p role="status" className="pl-[1.45rem]">{people.length === 1 ? 'Thinking…' : 'They look at each other…'}</p>}
        </>
      )}
      <div ref={end} />
    </div>
  )
}

export function Said({ message, person }: { message: Message; person?: Character }) {
  if (message.sender === 'app')
    return <div className="sheet max-w-[40rem] p-3"><b className="font-sign">Hearsay, the app</b><p>{message.text}</p></div>
  return (
    <Line who={message.sender === 'user' ? 'You' : (person?.name ?? 'Someone who moved out')} curtain={message.sender === 'user' ? 'you' : (person?.curtain ?? 'you')}>
      {message.text}
      {message.forgotten && <i className="block">{person?.name} has forgotten this.</i>}
    </Line>
  )
}

/** The window sill in the demo. The lines are recorded, so there is nothing to type. */
export function RecordedSill({ talk, children }: { talk: ReturnType<typeof useTalk>; children?: ReactNode }) {
  return (
    <div className="sill">
      <Problem error={talk.say.error} />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <p>These lines are recorded, so you cannot type here.</p>
        {children}
        <a href="#/" className="alone ml-auto underline underline-offset-3">Back to the building</a>
      </div>
    </div>
  )
}

/** Where you type: the window sill, or the bench in the courtyard. */
export function Sill({ talk, to, now, closed, extra, children }: {
  talk: ReturnType<typeof useTalk>
  to: string
  now: Case | null
  closed: boolean
  extra?: object
  children?: ReactNode
}) {
  const { draft, setDraft, say, leave, note, messages, busy } = talk
  const night = now?.state === 'night'
  const spoils = say.error instanceof ApiError && say.error.spoils
  const send = (event: FormEvent) => {
    event.preventDefault()
    const text = draft.trim()
    if (!text || busy || night) return
    setDraft('')
    document.getElementById('message')?.focus() // the button may have had it
    say.mutate({ to: '/messages', body: { text, ...extra }, words: text })
  }
  return (
    <div className="sill">
      <Problem error={say.error} />
      {spoils && (
        <div className="mb-3 flex flex-wrap gap-2">
          <button className="act act-main" onClick={() => { say.reset(); document.getElementById('message')?.focus() }}>Change my message</button>
          <EndCase onEnded={() => say.reset()} />
        </div>
      )}
      {night && <p role="status" className="pb-2">It is night. Everybody will be back in the morning.</p>}
      {closed ? <p>This chat has ended. Hearsay is only for people aged 18 and over.</p> : (
        <form onSubmit={send} className="flex flex-wrap items-center gap-2">
          <label htmlFor="message" className="sr-only">Say something to {to}</label>
          <input id="message" autoComplete="off" value={draft} maxLength={1000} onChange={(e) => setDraft(e.target.value)}
            placeholder={`Say something to ${to}`} className="min-w-0 flex-1 basis-52 text-plum" />
          <button className="act act-main" disabled={busy || night || !draft.trim()}>{busy ? 'Listening…' : 'Say it'}</button>
          {children}
          <Act className="quiet alone px-2" onClick={() => leave.mutate()} waiting={leave.isPending} disabled={busy || !messages.data?.length}>
            Say goodbye
          </Act>
        </form>
      )}
      <Problem error={leave.error} />
      <p role="status" className={note ? 'pt-2' : ''}>{note}</p>
    </div>
  )
}
