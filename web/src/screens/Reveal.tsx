// What really happened, night by night. This is the only screen that moves: windows light up in the order people heard,
// and the words travel from window to window. With reduced motion it is only the list.
import { useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { api, type Building, type Case, type Reveal } from '../api'
import { Again, Version } from '../case'
import { BuiltBy } from '../credits'
import { BackHome, firstName, Line, Loading, Pane, Problem, Swatch, Title } from '../parts'
import { DEMO } from '../mode'
import { go } from '../route'
import { type Beat, heardAfter, story, toldBy } from '../story'
import { Front, Sign } from './Building'

const still = matchMedia('(prefers-reduced-motion: reduce)')
const useStill = () =>
  useSyncExternalStore((change) => {
    still.addEventListener('change', change)
    return () => still.removeEventListener('change', change)
  }, () => still.matches)

const PAUSE = { night: 1100, visit: 900 }
const [FLIGHT, LANDED] = [1300, 700]

/** `seen` means that they have watched it before, so it opens at the end. */
export function RevealScreen({ building, now, seen }: { building: Building; now: Case | null; seen: boolean }) {
  const reveal = useQuery({ queryKey: ['reveal', now?.id], queryFn: () => api<Reveal>('GET', '/case/reveal'), enabled: now?.state === 'closed' })
  return (
    <main className="sky" data-time="night">
      <div className="mx-auto max-w-[78rem] px-4 pt-4 pb-12 sm:px-8">
        <BackHome />
        <Title className="mt-1 mb-2">What really happened</Title>
        {now?.state !== 'closed' ? (
          <p>{now ? 'The case is still open. You can read this when it is over.' : 'Nothing yet. Make up a secret first.'}</p>
        ) : reveal.isPending ? <Loading what="what happened" />
          : reveal.error ? <Problem error={reveal.error} retry={() => reveal.refetch()} />
          : <Story reveal={reveal.data} building={building} seenBefore={seen} />}
      </div>
    </main>
  )
}

function Story({ reveal, building, seenBefore }: { reveal: Reveal; building: Building; seenBefore: boolean }) {
  const beats = useMemo(() => story(reveal), [reveal])
  const simple = useStill()
  const [at, setAt] = useState(seenBefore ? beats.length : 0) // the beat that is playing. Everything before it has happened
  const over = simple || at >= beats.length
  const [ended, setEnded] = useState(0)
  const skip = () => {
    if (!over) setEnded(Date.now())
    else if (Date.now() - ended < 800) return // the second half of a double click must not start it again
    setAt(over ? 0 : beats.length)
  }
  const seen = over ? beats : beats.slice(0, at)
  const name = (id: number) => firstName(building.characters.find((c) => c.id === id)?.name ?? 'Someone')
  return (
    <>
      {/* The answer and the button stay above the picture, so both are always on the screen. */}
      <div className={`mb-5 flex max-w-[40rem] flex-wrap items-center justify-between gap-x-6 gap-y-2 ${simple ? '' : 'min-h-[5rem]'}`}>
        <div role="status">{over ? <Verdict reveal={reveal} name={name} /> : <p className="text-lg">Night by night, the way it spread.</p>}</div>
        {/* One button and not two, so it keeps the focus. */}
        {!simple && <button className="act" onClick={skip}>{over ? 'Watch the nights again' : 'Skip to the end'}</button>}
      </div>
      <div className={simple ? 'max-w-[44rem]' : 'grid gap-x-14 gap-y-8 lg:grid-cols-[clamp(22rem,calc((100dvh-33rem)*1.45),40rem)_minmax(0,1fr)]'}>
        {!simple && <Stage key={reveal.id} building={building} beats={beats} at={at} name={name} reveal={reveal} onNext={setAt} />}
        <div>
          <List reveal={reveal} seen={seen} building={building} name={name} />
          {over && reveal.asked && <Asked asked={reveal.asked} beats={beats} name={name} />}
          {over && <div className="mt-7">{DEMO ? <Again /> : <button className="act" onClick={() => go('/new')}>Start another case</button>}</div>}
          {DEMO && over && <BuiltBy className="mt-10 border-t-2 border-current pt-4" />}
        </div>
      </div>
    </>
  )
}

/** The straight question, seen from the end: had they told anyone by then? */
function Asked({ asked, beats, name }: { asked: NonNullable<Case['asked']>; beats: Beat[]; name: (id: number) => string }) {
  const who = name(asked.character_id)
  const hearers = toldBy(beats, asked.character_id, asked.night).map(name)
  return (
    <section className="mt-6">
      <h2>Your one question</h2>
      <p className="mt-1">You asked {who} if they told anyone, after night {asked.night}. {hearers.length ? `By then, ${who} had told ${hearers.join(' and ')}.` : `By then, ${who} had told nobody.`}</p>
    </section>
  )
}

function Verdict({ reveal, name }: { reveal: Reveal; name: (id: number) => string }) {
  const { first, accusation } = reveal
  return (
    <>
      <p className="font-sign text-3xl font-extrabold">
        {accusation ? (accusation.correct ? 'You were right.' : 'You were wrong.') : 'You ended the case without accusing anyone.'}
      </p>
      <p className="mt-1 text-lg">
        {first === null ? 'Nobody told anyone.' : toldFirst(name(first), reveal)}
        {accusation && !accusation.correct && ` You accused ${name(accusation.character_id)}.`}
      </p>
    </>
  )
}

/** 'June told first, on night 2.' */
const toldFirst = (who: string, { nights, first }: Reveal) =>
  `${who} told first, on night ${nights.find((n) => n.visits.some((v) => v.telling?.from === first))?.night}.`

/** A size at which this word fits its window, however big the window is. Up to 13 letters go on one line. */
const fit = (word: string) => {
  const letters = word.length <= 13 ? word.length : Math.max(Math.ceil(word.length / 2) + 1, ...word.split(' ').map((part) => part.length))
  return `max(0.6rem, min(1.15rem, 12cqw, ${(94 / (letters * 0.56 + 1)).toFixed(1)}cqw))`
}

/** The front of the building at night, with the words that travel. */
function Stage({ building, beats, at, name, reveal, onNext }: {
  building: Building
  beats: Beat[]
  at: number
  name: (id: number) => string
  reveal: Reveal
  onNext: (at: number) => void
}) {
  const stage = useRef<HTMLDivElement>(null)
  const flying = useRef<HTMLSpanElement>(null)
  const windows = useRef(new Map<number, HTMLElement>()) // 0 is yours
  const beat = beats[at]
  const first = beat ? null : reveal.first // it stays a secret until the last beat is over
  const heard = heardAfter(beats.slice(0, at))
  const lastNight = beats.slice(0, at + 1).findLast((b) => 'night' in b)
  const night = lastNight && 'night' in lastNight ? lastNight.night : 0

  useEffect(() => {
    if (!beat) return
    if (beat.kind === 'night' || beat.kind === 'visit') {
      const timer = setTimeout(() => onNext(at + 1), PAUSE[beat.kind])
      return () => clearTimeout(timer)
    }
    const word = flying.current!
    const box = stage.current!.getBoundingClientRect()
    const middle = (id: number) => {
      const r = windows.current.get(id)!.getBoundingClientRect()
      return [r.left + r.width / 2 - box.left - word.offsetWidth / 2, r.top + r.height * 0.6 - box.top - word.offsetHeight / 2] as const
    }
    const [[x1, y1], [x2, y2]] = [middle(beat.kind === 'telling' ? beat.from : 0), middle(beat.to)]
    const place = (x: number, y: number, more = '') => ({ transform: `translate(${x}px, ${y}px) ${more}` })
    const flight = word.animate(
      [place(x1, y1), { ...place((x1 + x2) / 2, Math.min(y1, y2) - 26, 'rotate(-3deg)') }, place(x2, y2)],
      { duration: FLIGHT, easing: 'ease-in-out', fill: 'both' },
    )
    let timer: ReturnType<typeof setTimeout>
    flight.onfinish = () => {
      timer = setTimeout(() => onNext(at + 1), beat.kind === 'telling' ? LANDED : 100)
    }
    return () => {
      flight.onfinish = null
      flight.cancel()
      clearTimeout(timer)
    }
  }, [at, beat, onNext])

  const caption = !beat ? (first === null ? 'Nobody told anyone.' : toldFirst(name(first), reveal))
    : beat.kind === 'you-told' ? `You told ${name(beat.to)}.`
    : beat.kind === 'telling' ? `${name(beat.from)} told ${name(beat.to)}.`
    : beat.kind === 'visit' ? `${name(beat.guest)} visited ${name(beat.host)}.`
    : 'Everyone goes to bed. Almost everyone.'
  const place = (id: number) => (element: HTMLElement | null) => {
    if (element) windows.current.set(id, element)
    else windows.current.delete(id)
  }
  const flat = (number: string) => {
    const person = building.characters.find((c) => c.flat === number)
    const word = person && heard.get(person.id)
    return (
      <div>
        <div ref={place(number === '2B' ? 0 : (person?.id ?? -1))}>
          <Pane curtain={person?.curtain ?? (number === '2B' ? 'you' : undefined)} lit={word !== undefined || number === '2B'} className="aspect-[16/9]">
            {word !== undefined && (
              <span className="absolute inset-0 flex items-end justify-center pb-[4%] [container-type:inline-size]">
                <span className="word line-clamp-2 px-[0.4em]! text-center [overflow-wrap:anywhere]" style={{ fontSize: fit(word) }}>{word}</span>
              </span>
            )}
          </Pane>
        </div>
        <span className="mt-1 block font-sign text-lg leading-tight font-bold">
          <span className="font-medium">{number}</span> {person ? firstName(person.name) : number === '2B' ? 'You' : 'Empty flat'}
          {person && person.id === first && <span className="block whitespace-nowrap sm:ml-2 sm:inline-block"><mark className="font-read text-base">Told first</mark></span>}
        </span>
      </div>
    )
  }
  return (
    // The list beside this says the same in words, so a screen reader can skip the picture.
    <div ref={stage} aria-hidden className="relative px-2">
      <Front
        name={
          <div className="min-h-[5.6rem]">
            <Sign>{night && beat ? `Night ${night}` : building.name}</Sign>
            <span className="mt-2 block text-lg">{caption}</span>
          </div>
        }
        attic={building.characters.some((c) => c.flat === '4A') && flat('4A')}
        flat={flat}
      />
      {(beat?.kind === 'telling' || beat?.kind === 'you-told') && (
        <span ref={flying} key={at} className="word absolute top-0 left-0 z-10 w-max max-w-[min(16rem,58vw)] text-center">
          {beat.kind === 'telling' && beat.changed && <s>{beat.before}</s>}
          {beat.kind === 'telling' && beat.changed ? <mark>{beat.word}</mark> : beat.word}
        </span>
      )}
    </div>
  )
}

/** The same story in words. */
function List({ reveal, seen, building, name }: { reveal: Reveal; seen: Beat[]; building: Building; name: (id: number) => string }) {
  const curtain = (id: number) => building.characters.find((c) => c.id === id)?.curtain ?? 'you'
  const nights = reveal.nights.filter(({ night }) => seen.some((b) => b.kind === 'night' && b.night === night))
  return (
    <div className="space-y-6">
      {reveal.told.length > 0 && <section>
        <h2>You told</h2>
        <ul className="mt-2 space-y-2">
          {reveal.told.filter((t) => seen.some((b) => b.kind === 'you-told' && b.to === t.character_id)).map((t) => (
            <li key={t.character_id} className="flex items-center gap-3">
              <Swatch curtain={curtain(t.character_id)} />
              <span><b>{name(t.character_id)}</b>: “<Version now={reveal} version={t.version} />”</span>
            </li>
          ))}
        </ul>
      </section>}
      <ol className="space-y-6">
        {nights.map(({ night, visits }) => (
          <li key={night}>
            <h2>Night {night}</h2>
            <ul className="mt-2 space-y-3">
              {seen.filter((b) => (b.kind === 'visit' || b.kind === 'telling') && b.night === night).map((b) => {
                if (b.kind !== 'visit' && b.kind !== 'telling') return null
                const lines = visits.find((v) => v.guest_id === b.guest && v.host_id === b.host)?.lines ?? []
                return (
                  <li key={b.guest} className="flex items-start gap-3">
                    <Swatch curtain={curtain(b.guest)} className="mt-0.5 h-8 w-8" />
                    <div className="min-w-0 flex-1">
                      <p>
                        {name(b.guest)} visited {name(b.host)}.{' '}
                        {b.kind === 'visit' ? 'The secret stayed quiet.' : (
                          <>
                            <b>{name(b.from)} told {name(b.to)}: “{b.changed ? <mark>{b.word}</mark> : b.word}”.</b>
                            {b.changed && <> It was “{b.before}” before.</>}
                          </>
                        )}
                      </p>
                      <details>
                        <summary className="quiet">Read what they said</summary>
                        <div className="sheet mt-2 space-y-4 p-4">
                          {lines.map((line, i) => <Line key={i} who={name(line.character_id)} curtain={curtain(line.character_id)}>{line.text}</Line>)}
                        </div>
                      </details>
                    </div>
                  </li>
                )
              })}
            </ul>
          </li>
        ))}
      </ol>
    </div>
  )
}
