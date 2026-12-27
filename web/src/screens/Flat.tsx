// One flat: the same window as on the front of the building, close up, with the curtains pulled aside.
import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import type { Building, Case, Character } from '../api'
import { Version } from '../case'
import { fabric } from '../fabric'
import { DEMO } from '../mode'
import { BackHome, firstName, sentence, Title } from '../parts'
import { versionOf } from '../story'
import { RecordedSill, Script, Sill, useTalk } from '../talk'

export function FlatScreen({ character, building, now }: { character: Character; building: Building; now: Case | null }) {
  const talk = useTalk(`/characters/${character.id}`, 'private', character)
  const name = firstName(character.name)
  const night = now?.state === 'night'
  const canTell = now?.state === 'telling' && now.told.length < 3 && !now.told.some((t) => t.character_id === character.id)
  const canAsk = now?.can_ask
  const locked = now?.state === 'day' && !now.asked && !canAsk // nobody has hinted yet
  const news = now?.state === 'day' && now.news.includes(character.id)
  const told = now?.told.some((t) => t.character_id === character.id)
  const [open, setOpen] = useState(false) // the panel of the one button that is there: tell a secret, or ask
  const opener = useRef<HTMLButtonElement>(null)
  const close = () => {
    flushSync(() => setOpen(false))
    opener.current?.focus()
  }
  const say = (to: string, words: string, body?: object) => {
    setOpen(false)
    document.getElementById('said')?.focus() // the panel goes away, and the focus should not go with it
    talk.say.mutate({ to, body, words })
  }
  const ask = canAsk ? <button type="button" className="act" ref={opener} aria-expanded={open} onClick={() => setOpen(!open)}>Ask if they told anyone</button>
    : locked && <button type="button" className="act" aria-disabled aria-describedby="locked">Ask if they told anyone</button>
  const why = locked && <p id="locked" className="mt-2">You can ask if they told anyone once a neighbour has hinted at the secret. Before that, there may be nothing to tell.</p>
  return (
    <main className="close-up" data-time={night ? 'night' : 'day'}>
      <div className="mx-auto max-w-[72rem] px-3 pt-4 pb-10 sm:px-8">
        <BackHome />
        <header className="mt-3 mb-5 max-w-[44rem]">
          <Title>{character.name}, {character.flat}</Title>
          <p className="mt-1">{character.about}</p>
          <p>{sentence(character.traits)} {!DEMO && <a href={`#/notebook/${character.id}`} className="quiet">What {name} remembers about you</a>}</p>
        </header>
        <div className="big-window">
          <span aria-hidden className="folds" style={fabric(character.curtain)} />
          <Script now={now} talk={talk} people={[character]} empty={`${name} has opened the window. Say hello.`} className={DEMO ? 'min-h-[16rem]' : undefined}
            news={news && !DEMO ? `${name} has something new to say. Say good morning, and you will hear it.` : undefined} />
          <span aria-hidden className="folds" style={fabric(character.curtain)} />
        </div>
        {DEMO ? <RecordedSill talk={talk}>{ask}</RecordedSill> : (
          <Sill talk={talk} to={name} now={now} closed={building.closed}>
            {canTell && <button type="button" className="act" ref={opener} aria-expanded={open} onClick={() => setOpen(!open)}>Tell a secret</button>}
            {ask}
          </Sill>
        )}
        {why}
        {canTell && open && <Picker name={name} now={now} busy={talk.busy} onClose={close}
          onTell={(version) => say('/tell', `Between you and me: ${versionOf(now.sentence, now.values, version).join('')}`, { version })} />}
        {canAsk && open && (
          <div className="sheet mt-4 max-w-[40rem] p-4" onKeyDown={(event) => event.key === 'Escape' && close()}>
            <h2>Ask {name} if they told anyone?</h2>
            <p className="mt-1">You can ask this once in a case, and only one person. It is about the nights so far. If they did tell, they will not admit it: they may dodge the question, or lie.{!told && ` You have not told ${name} anything yourself.`}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button autoFocus className="act" onClick={close}>Not now</button>
              <button className="act act-main" disabled={talk.busy} onClick={() => say('/straight-question', 'Did you tell anyone?')}>Ask {name}</button>
            </div>
          </div>
        )}
      </div>
    </main>
  )
}

function Picker({ name, now, busy, onTell, onClose }: { name: string; now: Case; busy: boolean; onTell: (version: number) => void; onClose: () => void }) {
  const used = new Set(now.told.map((t) => t.version))
  const [version, setVersion] = useState(() => now.values.findIndex((_, i) => !used.has(i)))
  return (
    <fieldset className="sheet mt-4 max-w-[40rem] p-4" onKeyDown={(event) => event.key === 'Escape' && onClose()}>
      <legend className="sr-only">Which version do you tell {name}?</legend>
      <h2>Which version do you tell {name}?</h2>
      <p className="mt-1">Tell each neighbour a different one. The version that comes back to you then shows who told. A detail can change on its way, but only into a version that you gave to nobody.</p>
      <div className="my-3 space-y-1">
        {now.values.map((value, i) => (
          <label key={value} className="flex items-baseline gap-3 py-2">
            <input type="radio" name="version" autoFocus={version === i} checked={version === i} onChange={() => setVersion(i)} />
            <span>
              “<Version now={now} version={i} />”{i === 0 && ', the real one'}
              {used.has(i) && <i> (you told this to someone already)</i>}
            </span>
          </label>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <button className="act act-main" disabled={busy} onClick={() => onTell(version)}>Tell {name}</button>
        <button className="act" onClick={onClose}>Not now</button>
      </div>
    </fieldset>
  )
}
