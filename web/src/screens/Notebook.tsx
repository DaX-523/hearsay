// Your notebook, in 2B: what each neighbour remembers about you, where it came from, and "Forget this". On a phone it
// also holds what you have heard, which a wide screen shows on the home page.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef } from 'react'
import { api, type Building, type Case, type Character, type Message, type Notebook } from '../api'
import { Heard } from '../case'
import { DEMO } from '../mode'
import { Ask, BackHome, firstName, Line, Loading, Problem, Swatch, Title } from '../parts'

const TAB = 'flex items-center gap-3 rounded-l-[3px] border-2 border-plum bg-mint px-2 py-1.5 font-sign font-bold aria-[current=page]:bg-white sm:border-r-0'

export function NotebookScreen({ building, now, open }: { building: Building; now: Case | null; open?: Character }) {
  if (DEMO) {
    return (
      <main className="close-up">
        <div className="mx-auto max-w-[60rem] px-3 pt-4 pb-10 sm:px-8">
          <BackHome />
          <Title className="mt-3 mb-4">What you’ve heard</Title>
          <div className="sheet p-4 sm:p-7"><Heard now={now} characters={building.characters} /></div>
        </div>
      </main>
    )
  }
  return (
    <main className="close-up">
      <div className="mx-auto max-w-[60rem] px-3 pt-4 pb-10 sm:px-8">
        <BackHome />
        <header className="mt-3 mb-5 max-w-[44rem]">
          <Title>Your notebook</Title>
          <p className="mt-1">What each neighbour remembers about you. In their words, “the neighbour” is you. If you make someone forget a thing, it is gone for good.</p>
        </header>
        <div className="grid items-start gap-x-0 sm:grid-cols-[13rem_minmax(0,1fr)]">
          <nav aria-label="Pages" className="flex flex-wrap gap-2 pb-3 sm:flex-col sm:pb-0">
            <a href="#/notebook" aria-current={open ? undefined : 'page'} className={`${TAB} lg:hidden`}><Swatch curtain="you" />What you’ve heard</a>
            {building.characters.map((c) => (
              <a key={c.id} href={`#/notebook/${c.id}`} aria-current={open?.id === c.id ? 'page' : undefined}
                className={TAB}>
                <Swatch curtain={c.curtain} />{firstName(c.name)}
              </a>
            ))}
          </nav>
          <div className="sheet min-h-[24rem] p-4 sm:p-7">
            {open ? <Page key={open.id} person={open} people={building.characters} /> : (
              <>
                <section className="lg:hidden">
                  <h2>What you’ve heard</h2>
                  <div className="mt-3"><Heard now={now} characters={building.characters} /></div>
                </section>
                <p className="mt-6 lg:mt-0">Pick a neighbour to read what they remember about you.</p>
              </>
            )}
          </div>
        </div>
      </div>
    </main>
  )
}

/** One thing that somebody remembers, the lines it came from, and "Forget this". */
function Kept({ name, text, sources, people, waiting, error, onForget }: {
  name: string
  text: string
  sources: Message[]
  people: Character[]
  waiting: boolean
  error: Error | null
  onForget: () => void
}) {
  return (
    <li className="border-b-2 border-ledge pb-4">
      <p className="text-lg">{text}</p>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-3">
        <details className="min-w-0 flex-1">
          <summary className="quiet">Where it came from</summary>
          <div className="mt-3 space-y-3">
            {sources.map((s) => {
              const who = people.find((c) => c.id === s.character_id)
              return <Line key={s.id} who={who ? firstName(who.name) : 'You'} curtain={who?.curtain ?? 'you'}>{s.text}</Line>
            })}
          </div>
        </details>
        <Ask label="Forget this" about={`Forget this: ${text}`} question={`Make ${name} forget this? It cannot come back.`} yes="Yes, forget this" busy="Forgetting…" no="Keep it"
          waiting={waiting} error={error} onYes={onForget} />
      </div>
    </li>
  )
}

function Page({ person, people }: { person: Character; people: Character[] }) {
  const client = useQueryClient()
  const name = firstName(person.name)
  const key = ['notebook', person.id]
  const book = useQuery({
    queryKey: key,
    queryFn: () => api<Notebook>('GET', `/characters/${person.id}/notebook`),
    refetchInterval: ({ state: { data } }) => (data?.summary_pending || data?.courtyard_pending ? 5000 : false),
  })
  const heading = useRef<HTMLHeadingElement>(null)
  const refresh = () => {
    client.invalidateQueries({ queryKey: key })
    client.invalidateQueries({ queryKey: ['messages', `/characters/${person.id}`] })
  }
  const forget = useMutation({ mutationFn: (id: number) => api<{ also_forgotten: string[] }>('DELETE', `/memories/${id}`), onSuccess: () => heading.current?.focus(), onSettled: refresh })
  const forgetNote = useMutation({ mutationFn: (text: string) => api<{ also_forgotten: string[] }>('POST', `/characters/${person.id}/courtyard-notes/forget`, { text }), onSuccess: () => heading.current?.focus(), onSettled: refresh })
  const forgetChats = useMutation({ mutationFn: () => api('DELETE', `/characters/${person.id}/summary`), onSuccess: () => heading.current?.focus(), onSettled: refresh })
  if (book.isPending) return <Loading what={`what ${name} remembers`} />
  if (book.error) return <Problem error={book.error} retry={() => book.refetch()} />
  const { memories, summary, summary_pending, courtyard, courtyard_pending } = book.data
  const done = [forget, forgetNote].filter((f) => f.isSuccess).sort((a, b) => b.submittedAt - a.submittedAt)[0]
  return (
    <>
      <h2 ref={heading} tabIndex={-1}>What {name} remembers</h2>
      <p role="status">{done && `${name} has forgotten it.`} {!!done?.data?.also_forgotten.length && `These were close to it, so they went too: ${done.data.also_forgotten.join(' ')}`}</p>
      {memories.length === 0 && courtyard.length === 0 && !courtyard_pending && <p className="mt-2">Nothing yet. Visit {name}, tell them something about yourself, and say goodbye. It takes them a moment to think it over.</p>}
      <ul className="mt-3 space-y-5">
        {memories.map((m) => (
          <Kept key={m.id} name={name} text={m.text} sources={m.sources} people={people}
            waiting={forget.isPending} error={forget.variables === m.id ? forget.error : null} onForget={() => forget.mutate(m.id)} />
        ))}
      </ul>
      {(courtyard.length > 0 || courtyard_pending) && (
        <section className="mt-6">
          <h3>From the courtyard</h3>
          <p className="mt-1">{courtyard_pending ? 'Being written again, without what you removed…' : `What ${name} said or was told when several of you talked together.`}</p>
          <ul className="mt-3 space-y-5">
            {courtyard.map((n) => (
              <Kept key={n.text} name={name} text={n.text} sources={n.sources} people={people}
                waiting={forgetNote.isPending} error={forgetNote.variables === n.text ? forgetNote.error : null} onForget={() => forgetNote.mutate(n.text)} />
            ))}
          </ul>
        </section>
      )}
      {(summary || summary_pending) && (
        <section className="mt-6">
          <h3>Your earlier chats, in short</h3>
          <p className="mt-1">{summary || 'Being written again, without what you removed…'}</p>
          {summary && <div className="mt-3"><Ask label="Forget these chats" question={`Make ${name} forget all your earlier chats? They cannot come back.`} yes="Yes, forget them" busy="Forgetting…" no="Keep them"
            waiting={forgetChats.isPending} error={forgetChats.error} onYes={() => forgetChats.mutate()} /></div>}
        </section>
      )}
    </>
  )
}
