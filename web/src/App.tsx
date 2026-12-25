// The plain page for milestones 1 and 2. The real screens replace it in milestone 3.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { ApiError, api, type Building, type Case, type Character, listen, type Message, type Notebook } from './api'
import { CasePanel, EndCase } from './CasePanel'

export function App() {
  const building = useQuery({ queryKey: ['building'], queryFn: () => api<Building>('GET', '/building') })
  const theCase = useQuery({ queryKey: ['case'], queryFn: () => api<Case | null>('GET', '/case'), enabled: building.isSuccess })
  const [openId, setOpenId] = useState<number | 'courtyard'>()
  useCaseEvents(building.isSuccess)

  if (building.isPending) return <main>Loading…</main>
  if (building.error instanceof ApiError && building.error.status === 401) return <FirstScreen />
  if (building.error) return <main role="alert">{building.error.message}</main>

  const { name, characters, closed } = building.data
  const open = characters.find((c) => c.id === openId)
  const now = theCase.data ?? null
  return (
    <main>
      <header>
        <h1>{name}</h1>
        <DeleteEverything />
      </header>
      {closed && <p role="alert">This chat has ended. Hearsay is only for people aged 18 and over.</p>}
      {theCase.error && <p role="alert">{theCase.error.message}</p>}
      {theCase.isSuccess && !closed && <CasePanel now={now} characters={characters} />}
      <nav aria-label="Neighbours">
        {characters.map((c) => (
          <button key={c.id} aria-pressed={c.id === openId} onClick={() => setOpenId(c.id)}>
            {c.flat} {c.name}
            {now?.news.includes(c.id) && ' (something new to say)'}
          </button>
        ))}
        <button aria-pressed={openId === 'courtyard'} onClick={() => setOpenId('courtyard')}>
          Courtyard
        </button>
      </nav>
      {open && <Flat key={open.id} character={open} closed={closed} now={now} />}
      {openId === 'courtyard' && <Courtyard characters={characters} closed={closed} now={now} />}
      {!openId && <p>Choose someone to visit.</p>}
    </main>
  )
}

/** Nights pass in a worker, so the page hears about them as live events. */
function useCaseEvents(on: boolean) {
  const client = useQueryClient()
  useEffect(() => {
    if (!on) return
    return listen((event) => {
      if (['night_started', 'morning', 'case_closed'].includes(event.kind)) client.invalidateQueries({ queryKey: ['case'] })
    })
  }, [client, on])
}

function FirstScreen() {
  const client = useQueryClient()
  const start = useMutation({
    mutationFn: () => api('POST', '/session', { over_18: true }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['building'] }),
  })
  const [tooYoung, setTooYoung] = useState(false)
  if (tooYoung) return <main>Hearsay is only for people aged 18 and over. Thank you for being honest.</main>
  return (
    <main>
      <h1>Hearsay</h1>
      <p>A building full of AI characters who gossip. They are made up, and so is everything they say.</p>
      <p>Your messages go to AI model providers. Please do not write anything private or true about a real person.</p>
      <p>Are you 18 or over?</p>
      <button onClick={() => start.mutate()} disabled={start.isPending}>
        Yes, I am 18 or over
      </button>{' '}
      <button onClick={() => setTooYoung(true)}>No</button>
      {start.error && <p role="alert">{start.error.message}</p>}
    </main>
  )
}

function DeleteEverything() {
  const client = useQueryClient()
  const [asking, setAsking] = useState(false)
  const remove = useMutation({
    mutationFn: () => api('DELETE', '/me'),
    onSuccess: () => client.resetQueries(),
  })
  if (!asking) return <button onClick={() => setAsking(true)}>Delete everything</button>
  return (
    <span>
      Delete all chats, memories and cases? <button onClick={() => remove.mutate()}>Yes, delete everything</button>{' '}
      <button onClick={() => setAsking(false)}>Keep them</button>
      {remove.error && <span role="alert"> {remove.error.message}</span>}
    </span>
  )
}

type Saying = { who: number; text: string } // one person's reply so far

/** One chat, in a flat or in the courtyard. `path` is where its messages live. */
function useTalk(path: string, place: 'private' | 'courtyard', only?: number) {
  const client = useQueryClient()
  const key = ['messages', path]
  const messages = useQuery({ queryKey: key, queryFn: () => api<Message[]>('GET', `${path}/messages`) })
  const [draft, setDraft] = useState('')
  const [saying, setSaying] = useState<Saying[]>([]) // replies that are coming in
  const [note, setNote] = useState('')

  const say = useMutation({
    mutationFn: ({ to, body }: { to: string; body?: object; words: string }) => api<Message[]>('POST', path + to, body),
    onMutate: () => setNote(''),
    onSuccess: (added) => client.setQueryData<Message[]>(key, (old = []) => [...old, ...added]),
    onError: (_, { to, words }) => to === '/messages' && setDraft(words), // it was not heard, so give it back
    onSettled: () => {
      setSaying([])
      client.invalidateQueries({ queryKey: ['building'] })
      client.invalidateQueries({ queryKey: ['case'] })
    },
  })
  const leave = useMutation({ mutationFn: () => api('POST', `${path}/leave`) })

  useEffect(
    () =>
      listen((event) => {
        const here = event.place === place && (!only || event.character_id === only)
        if (here && event.kind === 'sentence') setSaying((old) => {
          const last = old.at(-1)
          const [who, text] = [event.character_id!, event.text ?? '']
          return last?.who === who ? [...old.slice(0, -1), { who, text: `${last.text} ${text}` }] : [...old, { who, text }]
        })
        if (event.kind === 'memory_saved' && event.character_id) {
          client.invalidateQueries({ queryKey: ['notebook', event.character_id] })
          if (event.character_id === only)
            setNote(event.problem ?? `Chat over. They will remember ${event.count} new thing${event.count === 1 ? '' : 's'}.`)
        }
      }),
    [client, only, place],
  )
  return { messages, draft, setDraft, saying, note, setNote, say, leave }
}

function Chat({
  talk,
  names,
  closed,
  now,
  extra,
  children,
}: {
  talk: ReturnType<typeof useTalk>
  names: Map<number, string>
  closed: boolean
  now: Case | null
  extra?: object
  children?: React.ReactNode
}) {
  const { messages, draft, setDraft, saying, note, setNote, say, leave } = talk
  const end = useRef<HTMLDivElement>(null)
  const night = now?.state === 'night'
  useEffect(() => {
    // The braces matter: newer browsers return a Promise here, and React would take it for a cleanup function.
    end.current?.scrollIntoView({ block: 'nearest' })
  }, [messages.data, saying, say.isPending])

  const send = (event: FormEvent) => {
    event.preventDefault()
    const text = draft.trim()
    if (!text || say.isPending || night) return
    setDraft('')
    say.mutate({ to: '/messages', body: { text, ...extra }, words: text })
  }
  const spoils = say.error instanceof ApiError && say.error.spoils
  return (
    <>
      <div className="messages" role="log">
        {messages.isPending && <p>Loading…</p>}
        {messages.error && <p role="alert">{messages.error.message}</p>}
        {messages.data?.length === 0 && !say.isPending && <p>Nobody has said anything yet. Say hello.</p>}
        {messages.data?.map((m) => <Bubble key={m.id} message={m} names={names} />)}
        {say.isPending && (
          <>
            <p className="user"><b>You</b> {say.variables.words}</p>
            {saying.map((s, i) => <p key={i} className="character"><b>{names.get(s.who)}</b> {s.text}</p>)}
            {!saying.length && <p>…</p>}
          </>
        )}
        <div ref={end} />
      </div>
      {say.error && <p role="alert">{say.error.message}</p>}
      {spoils && (
        <p>
          <button onClick={() => { say.reset(); document.getElementById('message')?.focus() }}>Change my message</button>{' '}
          <EndCase onEnded={() => say.reset()} />
        </p>
      )}
      {night && <p role="status">It is night. Everybody will be back in the morning.</p>}
      {!closed && (
        <form onSubmit={send}>
          <input id="message" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={1000} aria-label="Your message" />
          <button disabled={say.isPending || night || !draft.trim()}>Send</button>
          <button
            type="button"
            onClick={() => leave.mutate(undefined, { onSuccess: () => setNote('You said goodbye. They are thinking about what you said…') })}
            disabled={say.isPending || leave.isPending || !messages.data?.length}
          >
            Say goodbye
          </button>
          {children}
        </form>
      )}
      {leave.error && <p role="alert">{leave.error.message}</p>}
      <p role="status">{note}</p>
    </>
  )
}

function Flat({ character, closed, now }: { character: Character; closed: boolean; now: Case | null }) {
  const talk = useTalk(`/characters/${character.id}`, 'private', character.id)
  const names = new Map([[character.id, character.name]])
  const busy = talk.say.isPending
  const canTell = now?.state === 'telling' && now.told.length < 3 && !now.told.some((t) => t.character_id === character.id)
  const [version, setVersion] = useState(0)
  return (
    <div className="flat">
      <section aria-label={`Chat with ${character.name}`}>
        <h2>{character.name}</h2>
        <p>{character.about}</p>
        <p>{character.traits.join(' · ')}</p>
        {canTell && (
          <p>
            <label>
              Tell {character.name} that it is{' '}
              <select value={version} onChange={(e) => setVersion(Number(e.target.value))}>
                {now.values.map((value, i) => <option key={value} value={i}>{value}{i === 0 && ' (the truth)'}</option>)}
              </select>
            </label>{' '}
            <button disabled={busy} onClick={() => talk.say.mutate({ to: '/tell', body: { version }, words: `(the secret, with "${now.values[version]}")` })}>
              Tell the secret
            </button>
          </p>
        )}
        <Chat talk={talk} names={names} closed={closed} now={now}>
          {now?.state === 'day' && !now.asked && (
            <button type="button" disabled={busy} onClick={() => talk.say.mutate({ to: '/straight-question', words: 'Did you tell anyone?' })}>
              Ask if they told anyone (once in a case)
            </button>
          )}
        </Chat>
      </section>
      <NotebookView character={character} />
    </div>
  )
}

function Courtyard({ characters, closed, now }: { characters: Character[]; closed: boolean; now: Case | null }) {
  const talk = useTalk('/courtyard', 'courtyard')
  const [present, setPresent] = useState(() => characters.slice(0, 4).map((c) => c.id))
  const flip = (id: number) => setPresent((old) => (old.includes(id) ? old.filter((other) => other !== id) : [...old, id]))
  return (
    <section aria-label="Courtyard">
      <h2>Courtyard</h2>
      <fieldset>
        <legend>Who is here? Pick 2 to 4 people. Everyone here hears what is said.</legend>
        {characters.map((c) => (
          <label key={c.id}>
            <input type="checkbox" checked={present.includes(c.id)} onChange={() => flip(c.id)}
              disabled={talk.say.isPending || (present.includes(c.id) ? present.length <= 2 : present.length >= 4)} />{' '}
            {c.name}{' '}
          </label>
        ))}
      </fieldset>
      <Chat talk={talk} names={new Map(characters.map((c) => [c.id, c.name]))} closed={closed} now={now} extra={{ present }} />
    </section>
  )
}

function Bubble({ message, names }: { message: Message; names: Map<number, string> }) {
  const name = names.get(message.character_id ?? 0) ?? [...names.values()][0]
  const who = { user: 'You', character: name, app: 'Hearsay' }[message.sender]
  return (
    <p className={message.sender}>
      <b>{who}</b> {message.text}
      {message.forgotten && <i> ({name} has forgotten this)</i>}
    </p>
  )
}

function NotebookView({ character }: { character: Character }) {
  const client = useQueryClient()
  const key = ['notebook', character.id]
  const book = useQuery({
    queryKey: key,
    queryFn: () => api<Notebook>('GET', `/characters/${character.id}/notebook`),
    refetchInterval: (query) => (query.state.data?.summary_pending ? 5000 : false),
  })
  const refresh = () => {
    client.invalidateQueries({ queryKey: key })
    client.invalidateQueries({ queryKey: ['messages', `/characters/${character.id}`] })
  }
  const forget = useMutation({
    mutationFn: (id: number) => api<{ also_forgotten: string[] }>('DELETE', `/memories/${id}`),
    onSettled: refresh,
  })
  const forgetChats = useMutation({
    mutationFn: () => api('DELETE', `/characters/${character.id}/summary`),
    onSettled: refresh,
  })

  return (
    <section aria-label={`What ${character.name} remembers`}>
      <h2>Notebook</h2>
      {book.isPending && <p>Loading…</p>}
      {book.error && <p role="alert">{book.error.message}</p>}
      {book.data?.memories.length === 0 && <p>{character.name} remembers no facts about you yet.</p>}
      <ul>
        {book.data?.memories.map((m) => (
          <li key={m.id}>
            {m.text}{' '}
            <button onClick={() => forget.mutate(m.id)} disabled={forget.isPending} aria-label={`Forget this: ${m.text}`}>
              {forget.isPending && forget.variables === m.id ? 'Forgetting…' : 'Forget this'}
            </button>
            <details>
              <summary>Where it came from</summary>
              {m.sources.map((s) => <Bubble key={s.id} message={s} names={new Map([[character.id, character.name]])} />)}
            </details>
          </li>
        ))}
      </ul>
      {!!forget.data?.also_forgotten.length && (
        <p role="status">These said the same thing, so they went too: {forget.data.also_forgotten.join(' ')}</p>
      )}
      {(forget.error || forgetChats.error) && <p role="alert">{(forget.error ?? forgetChats.error)?.message}</p>}
      <h3>Your earlier chats, in short</h3>
      <p>{book.data?.summary || (book.data?.summary_pending ? 'Being written again…' : 'Nothing yet.')}</p>
      {book.data?.summary && (
        <button onClick={() => forgetChats.mutate()} disabled={forgetChats.isPending}>Forget these chats</button>
      )}
    </section>
  )
}
