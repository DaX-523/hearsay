// Home: the front of the building. Each window is somebody.
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useEffect, useRef } from 'react'
import { api, type Building, type Case, type Character } from '../api'
import { Again, EndCase, Heard, useCaseAction, Version } from '../case'
import { BuiltBy } from '../credits'
import { DEMO } from '../mode'
import { Act, Ask, firstName, names, Pane, Problem, Swatch, Title } from '../parts'
import { go } from '../route'

const FLOORS = [['3A', '3B'], ['2A', '2B'], ['1A', '1B']]

/** The painted front, with a place for each flat. The first screen, the loading screen and the reveal use it too. */
export function Front({ name, flat, below, attic, big = false }: {
  name: ReactNode
  flat: (flat: string) => ReactNode
  attic?: ReactNode
  below?: ReactNode
  big?: boolean
}) {
  return (
    <div className="w-full">
      {attic && (
        <div className="mx-auto w-[56%] sm:w-[44%]">
          <div className="roof" />
          <div className="house px-4 pt-4 pb-3">{attic}</div>
        </div>
      )}
      <div className="px-[0.5rem]"><div className="roof" /></div>
      <div className="house">
        <div className={`px-4 pt-4 pb-3 text-center ${big ? 'text-[length:inherit]' : ''}`}>{name}</div>
        {FLOORS.map((floor) => (
          <div key={floor[0]} className="floor grid grid-cols-2 gap-x-[7%] px-[6%] pt-4 pb-3">
            {floor.map((number) => <div key={number}>{flat(number)}</div>)}
          </div>
        ))}
        {below && <div className="floor px-[6%] pt-4">{below}</div>}
      </div>
      <div className="street mx-[-0.9rem]" />
    </div>
  )
}

export const Sign = ({ children }: { children: ReactNode }) => (
  <span className="block font-sign text-[clamp(2rem,9.5vw,4rem)] leading-none font-extrabold tracking-[-0.03em] [font-stretch:80%]">{children}</span>
)

const ToRead = () => <span className="block w-full font-read text-base font-normal">New lines to read</span>

function Home({ person, lit, night, unread }: { person: Character; lit: boolean; night: boolean; unread?: boolean }) {
  return (
    <button className="place block w-full text-left" onClick={() => go(`/flat/${person.id}`)}>
      <Pane curtain={person.curtain} lit={lit} className="aspect-[16/9]" />
      <span className="mt-1 flex flex-wrap items-baseline gap-x-2 font-sign text-lg leading-tight font-bold">
        <span className="font-medium">{person.flat}</span> {firstName(person.name)}
        {lit && !night && ' '}
        {lit && !night && <span className="w-full font-read text-base font-bold"><mark>Has something new to say</mark></span>}
        {unread && !lit && !night && <ToRead />}
      </span>
    </button>
  )
}

function ToLet({ flat }: { flat: string }) {
  return (
    <button className="place block w-full text-left" onClick={() => go('/cast/new')}>
      <Pane className="aspect-[16/9]">
        <span className="absolute inset-x-[18%] top-[30%] bg-white py-1 text-center font-sign font-bold">To let</span>
      </Pane>
      <span className="mt-1 block font-sign text-lg leading-tight font-bold"><span className="font-medium">{flat}</span> Empty flat</span>
    </button>
  )
}

export function BuildingScreen({ building, now }: { building: Building; now: Case | null }) {
  const { characters, name } = building
  const night = now?.state === 'night'
  const news = night ? [] : (now?.news ?? []) // a lit window at night would give away who visited whom
  const home = (flat: string) => {
    const person = characters.find((c) => c.flat === flat)
    return person ? <Home person={person} lit={news.includes(person.id)} night={night} unread={now?.unread?.includes(person.id)} /> : <ToLet flat={flat} />
  }
  const today = useRef<HTMLDivElement>(null)
  useEffect(() => today.current?.focus({ preventScroll: true }), []) // before the button that comes next, not after it
  return (
    <main className="sky" data-time={night ? 'night' : 'day'}>
      {/* What to do next comes first. On a phone that is above the building, and on a wide screen it is beside it. */}
      <div className="mx-auto grid max-w-[78rem] gap-x-14 gap-y-6 px-4 pt-5 pb-10 sm:px-8 lg:grid-cols-[minmax(0,43rem)_minmax(0,1fr)] lg:grid-rows-[auto_1fr]">
        <div ref={today} tabIndex={-1} className="outline-none lg:col-start-2 lg:pt-3"><Today now={now} building={building} /></div>
        <nav aria-label="The building" className="px-2 lg:col-start-1 lg:row-span-2 lg:row-start-1">
          <Front
            name={<Title focus={false}><Sign>{name}</Sign></Title>}
            attic={characters.some((c) => c.flat === '4A') && home('4A')}
            flat={(flat) => flat === '2B' ? (
              <button className="place block w-full text-left" onClick={() => go('/notebook')}>
                <Pane className="aspect-[16/9]">
                  <span aria-hidden className="folds absolute inset-x-0 top-0 h-[45%] border-b-4 border-plum bg-white bg-[repeating-linear-gradient(#fff_0_10px,#3a1d3b_10px_11.5px)]" />
                  <span aria-hidden className="absolute bottom-0 left-[30%] h-[22%] w-[40%] border-2 border-b-0 border-plum bg-white shadow-[inset_0_-5px_0_#ffc46b]" />
                </Pane>
                <span className="mt-1 block font-sign text-lg leading-tight font-bold"><span className="mr-1 font-medium">2B</span> You</span>
                <span className="quiet">Notebook: {DEMO ? 'what you’ve heard' : <><span className="lg:hidden">what you’ve heard</span><span className="hidden lg:inline">what they remember</span></>}</span>
              </button>
            ) : home(flat)}
            below={
              <button className="place mx-auto block w-[64%] text-center" onClick={() => go('/courtyard')}>
                <span className="arch grid h-24 place-content-center px-3 pt-4 text-white">
                  <span className="font-sign text-lg leading-tight font-bold">Courtyard</span>
                  <span className="leading-tight">{DEMO ? 'Everyone together' : 'Talk together'}</span>
                </span>
                {now?.unread?.includes(0) && !night && <span className="block pt-1 pb-2"><ToRead /></span>}
              </button>
            }
          />
        </nav>
        <div className="space-y-6 lg:col-start-2">
          {!building.closed && <Notes now={now} characters={characters} />}
          <Housekeeping />
        </div>
      </div>
    </main>
  )
}

const running = (now: Case | null): now is Case => !!now && now.state !== 'closed'

/** Where the game is, and the one thing to do next. */
function Today({ now, building }: { now: Case | null; building: Building }) {
  if (building.closed) return <p role="alert" className="problem">This chat has ended. Hearsay is only for people aged 18 and over.</p>
  if (running(now)) return <Nights now={now} characters={building.characters} />
  if (DEMO) return <DemoOver now={now} building={building} />
  return (
    <section aria-labelledby="now">
      <h2 id="now" className="text-3xl">Give them something to talk about</h2>
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="act act-main" onClick={() => go('/new')}>{now ? 'Start another case' : 'Make up a secret'}</button>
        {now && <button className="act" onClick={() => go('/reveal/end')}>See what happened last time</button>}
      </div>
      <p className="mt-2">Or just visit someone. Pick a window.</p>
    </section>
  )
}

function DemoOver({ now, building }: { now: Case | null; building: Building }) {
  const accused = now?.accusation
  return (
    <section aria-labelledby="now">
      <h2 id="now" className="text-3xl">This case is over</h2>
      {accused && <p className="mt-2">You accused {nameOf(building.characters, accused.character_id)}, and you were {accused.correct ? 'right' : 'wrong'}.</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="act act-main" onClick={() => go('/reveal/end')}>See what really happened</button>
        <Again />
      </div>
    </section>
  )
}

const nameOf = (characters: Character[], id: number, gone = 'Someone') => firstName(characters.find((c) => c.id === id)?.name ?? gone)

function Nights({ now, characters }: { now: Case; characters: Character[] }) {
  const pass = useCaseAction<{ ok: boolean }>('/night')
  const heading = useRef<HTMLHeadingElement>(null)
  const waiting = now.state === 'night' || pass.isPending
  const over = now.night >= now.last_night
  const few = 2 - now.told.length
  const news = now.news.map((id) => nameOf(characters, id))
  const heard = now.heard.filter((h) => h.night === now.night).map((h) => nameOf(characters, h.character_id)) // this morning
  const { reset } = pass
  useEffect(() => reset(), [reset, now.state, now.night]) // an old problem says nothing about the new day
  useEffect(() => {
    if (over && document.activeElement === document.body) heading.current?.focus() // the button is gone after the last night
  }, [over])
  return (
    <section aria-labelledby="now">
      <h2 id="now" ref={heading} tabIndex={-1} className="text-3xl">{now.state === 'night' ? `Night ${now.night + 1} of ${now.last_night}` : now.night === 0 ? 'Before the first night' : `Morning after night ${now.night} of ${now.last_night}`}</h2>
      <p role="status" className="mt-2">
        {waiting ? 'The night is passing. Someone may be talking.'
          : few > 0 ? `Tell ${few === 2 ? '2 or 3 neighbours' : '1 or 2 more neighbours'}. Pick a window, then “Tell a secret”.`
          : DEMO && now.night === 0 ? `Pick a window to read how ${names(now.told.map((t) => nameOf(characters, t.character_id)))} took the secret. Then let the first night pass.`
          : now.night === 0 ? (now.told.length < 3 ? 'You can tell one more, or let the first night pass.' : 'Now let the first night pass.')
          : news.length ? `${news.join(' and ')} ${news.length > 1 ? 'have' : 'has'} something new to say. Visit ${news.length > 1 ? 'them' : 'the lit window'}.`
          : over ? 'All 5 nights have passed. Time to accuse someone.'
          : `${heard.length ? `You have heard ${names(heard)}. Nobody else has` : 'Nobody has'} anything new to say about the secret this morning.${now.unread?.length ? ' You can still read what else was said.' : ''}`}
      </p>
      {!over && (
        <Act className="act act-main mt-3" onClick={() => pass.mutate(undefined)} waiting={waiting} disabled={few > 0}>
          {waiting ? 'The night is passing…' : 'Let the night pass'}
        </Act>
      )}
      <Problem error={pass.error} />
    </section>
  )
}

/** Only in the demo: all the rules. The first screen has a short form of them. */
export const DemoRules = () => (
  <ul className="mt-1 max-w-[32rem] list-disc space-y-1 pl-5">
    <li>There are 5 nights. Each night, neighbours visit each other, and anyone who knows your secret may pass it on.</li>
    <li>More than one of them may tell. But on the first night that it happens, only one does. That is who you are looking for.</li>
    <li>A detail can change on the way, but only into a version that you gave to nobody. The same person can tell it in two ways.</li>
    <li>Whoever has heard it has a lit window the next morning, and mentions it in the version they heard.</li>
    <li>Once you have heard a first hint, you can ask one neighbour if they told anyone. Whoever told will dodge the question or lie.</li>
    <li>You get one accusation: who told first?</li>
  </ul>
)

/** What you know so far, and what you can still do. */
function Notes({ now, characters }: { now: Case | null; characters: Character[] }) {
  if (DEMO && !running(now)) return null
  if (!running(now)) {
    return (
      <section aria-labelledby="how">
        <h3 id="how">How it works</h3>
        <ol className="mt-1 list-decimal space-y-1 pl-5">
          <li>Make up a secret. Tell it to 2 or 3 neighbours, each in a slightly different version.</li>
          <li>Let up to 5 nights pass. Someone will not keep it to themselves. Others may follow, but only one of them is the first.</li>
          <li>Whoever has heard it has a lit window the next morning, and mentions it in the version they heard. Work out who told first.</li>
        </ol>
      </section>
    )
  }
  return (
    <>
      <section>
        <h3>You told</h3>
        {now.told.length === 0 ? <p>Nobody yet. The secret: {now.sentence}</p> : (
          <ul className="mt-2 space-y-2">
            {now.told.map((t) => (
              <li key={t.character_id} className="flex items-center gap-3">
                <Swatch curtain={characters.find((c) => c.id === t.character_id)?.curtain ?? 'you'} />
                <span><b>{nameOf(characters, t.character_id)}</b>: “<Version now={now} version={t.version} />”</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      {/* On a phone this is in the notebook, so that the page stays short. */}
      <section className="hidden lg:block">
        <h3>What you’ve heard</h3>
        <div className="mt-2"><Heard now={now} characters={characters} /></div>
      </section>
      <section>
        <h3>Your one question</h3>
        <p>{now.asked ? <>You asked {nameOf(characters, now.asked.character_id)} if they told anyone, after night {now.asked.night}.<span className="lg:hidden"> The answer is in your notebook.</span></>
          : !now.heard.length ? 'Not used yet. It unlocks when you have heard the first hint. Then you can ask one neighbour if they told anyone.'
          : 'Not used yet. Visit one neighbour, and press “Ask if they told anyone”.'}</p>
        {!now.asked && <p className="mt-1">Whoever told will dodge it or lie.{!DEMO && ' If you only type the question, everyone refuses to answer, whether they told or not.'}</p>}
      </section>
      <section>
        <h3>Who told first?</h3>
        <p>{now.can_accuse ? 'It was one of the neighbours you told. You get one try. A detail can change on its way, but only into a version that you gave to nobody.' : 'You can accuse someone as soon as one neighbour hints that they heard it.'}</p>
        <div className="mt-2 flex flex-wrap items-start gap-2">
          <button className="act" onClick={() => go('/accuse')} disabled={!now.can_accuse || now.state === 'night'}>Accuse someone</button>
          {!DEMO && now.state !== 'night' && <EndCase onEnded={() => go('/reveal')} />}
        </div>
      </section>
      {DEMO && <details><summary className="quiet font-bold">How it works</summary><DemoRules /></details>}
    </>
  )
}

function Housekeeping() {
  if (DEMO) {
    return (
      <footer className="space-y-1 border-t-2 border-current pt-3">
        <Again look="quiet alone" sure />
        <p className="text-[0.95rem]">Everyone here is an AI character. This is a recording: you cannot type, and nothing you do leaves your browser.</p>
        <BuiltBy className="pt-3 text-[0.95rem]" />
      </footer>
    )
  }
  const client = useQueryClient()
  const remove = useMutation({ mutationFn: () => api('DELETE', '/me'), onSuccess: () => { go('/deleted'); client.resetQueries() } })
  return (
    <footer className="space-y-2 border-t-2 border-current pt-3">
      <div className="flex flex-wrap items-center gap-x-6">
        <a href="#/cast" className="quiet alone">Change who lives here</a>
        <Ask label="Delete everything" look="quiet alone" question="Delete all chats, memories, neighbours and cases? This cannot be undone."
          yes="Yes, delete everything" busy="Deleting…" no="Keep it all" waiting={remove.isPending} error={remove.error} onYes={() => remove.mutate()} />
      </div>
      <p className="text-[0.95rem]">Everyone here is an AI character. What you write goes to AI model providers.</p>
    </footer>
  )
}
