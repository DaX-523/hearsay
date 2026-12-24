// The plain page for milestones 1 and 2. The real screens replace it in milestone 3.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { ApiError, api, type Building, type Character, listen, type Message, type Notebook } from './api'

export function App() {
  const building = useQuery({ queryKey: ['building'], queryFn: () => api<Building>('GET', '/building') })
  const [openId, setOpenId] = useState<number>()

  if (building.isPending) return <main>Loading…</main>
  if (building.error instanceof ApiError && building.error.status === 401) return <FirstScreen />
  if (building.error) return <main role="alert">{building.error.message}</main>

  const { name, characters, closed } = building.data
  const open = characters.find((c) => c.id === openId)
  return (
    <main>
      <header>
        <h1>{name}</h1>
        <DeleteEverything />
      </header>
      {closed && <p role="alert">This chat has ended. Hearsay is only for people aged 18 and over.</p>}
      <nav aria-label="Neighbours">
        {characters.map((c) => (
          <button key={c.id} aria-pressed={c.id === openId} onClick={() => setOpenId(c.id)}>
            {c.flat} {c.name}
          </button>
        ))}
      </nav>
      {open ? <Flat key={open.id} character={open} closed={closed} /> : <p>Choose someone to visit.</p>}
    </main>
  )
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
      Delete all chats and memories? <button onClick={() => remove.mutate()}>Yes, delete everything</button>{' '}
      <button onClick={() => setAsking(false)}>Keep them</button>
      {remove.error && <span role="alert"> {remove.error.message}</span>}
    </span>
  )
}

function Flat({ character, closed }: { character: Character; closed: boolean }) {
  const client = useQueryClient()
  const key = ['messages', character.id]
  const messages = useQuery({ queryKey: key, queryFn: () => api<Message[]>('GET', `/characters/${character.id}/messages`) })
  const [draft, setDraft] = useState('')
  const [saying, setSaying] = useState<string[]>([]) // sentences of the reply that is coming in
  const [note, setNote] = useState('')
  const end = useRef<HTMLDivElement>(null)

  const say = useMutation({
    mutationFn: (text: string) => api<Message[]>('POST', `/characters/${character.id}/messages`, { text }),
    onMutate: () => setNote(''),
    onSuccess: (added) => client.setQueryData<Message[]>(key, (old = []) => [...old, ...added]),
    onError: (_, text) => setDraft(text), // the message was not heard, so give it back
    onSettled: () => {
      setSaying([])
      client.invalidateQueries({ queryKey: ['building'] })
    },
  })
  const leave = useMutation({
    mutationFn: () => api('POST', `/characters/${character.id}/leave`),
    onSuccess: () => setNote(`You said goodbye. ${character.name} is thinking about what you said…`),
  })

  useEffect(
    () =>
      listen((event) => {
        if (event.character_id !== character.id) return
        if (event.kind === 'sentence') setSaying((old) => [...old, event.text ?? ''])
        if (event.kind === 'memory_saved') {
          setNote(event.problem ?? `Chat over. ${character.name} will remember ${event.count} new thing${event.count === 1 ? '' : 's'}.`)
          client.invalidateQueries({ queryKey: ['notebook', character.id] })
        }
      }),
    [character.id, character.name, client],
  )
  useEffect(() => {
    // The braces matter: newer browsers return a Promise here, and React would take it for a cleanup function.
    end.current?.scrollIntoView({ block: 'nearest' })
  }, [messages.data, saying, say.isPending])

  const send = (event: FormEvent) => {
    event.preventDefault()
    const text = draft.trim()
    if (!text || say.isPending) return
    setDraft('')
    say.mutate(text)
  }

  return (
    <div className="flat">
      <section aria-label={`Chat with ${character.name}`}>
        <h2>{character.name}</h2>
        <p>{character.about}</p>
        <p>{character.traits.join(' · ')}</p>
        <div className="messages" role="log">
          {messages.isPending && <p>Loading…</p>}
          {messages.error && <p role="alert">{messages.error.message}</p>}
          {messages.data?.length === 0 && !say.isPending && <p>Nobody has said anything yet. Say hello.</p>}
          {messages.data?.map((m) => <Bubble key={m.id} message={m} name={character.name} />)}
          {say.isPending && (
            <>
              <p className="user"><b>You</b> {say.variables}</p>
              <p className="character"><b>{character.name}</b> {saying.join(' ') || '…'}</p>
            </>
          )}
          <div ref={end} />
        </div>
        {!closed && (
          <form onSubmit={send}>
            <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={1000} aria-label="Your message" />
            <button disabled={say.isPending || !draft.trim()}>Send</button>
            <button type="button" onClick={() => leave.mutate()} disabled={say.isPending || leave.isPending || !messages.data?.length}>
              Say goodbye
            </button>
          </form>
        )}
        {(say.error || leave.error) && <p role="alert">{(say.error ?? leave.error)?.message}</p>}
        <p role="status">{note}</p>
      </section>
      <NotebookView character={character} />
    </div>
  )
}

function Bubble({ message, name }: { message: Message; name: string }) {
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
    client.invalidateQueries({ queryKey: ['messages', character.id] })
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
              {m.sources.map((s) => <Bubble key={s.id} message={s} name={character.name} />)}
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
