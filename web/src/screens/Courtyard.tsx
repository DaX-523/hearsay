// Everybody together, under the washing line. A cloth on the line means that person is here.
import { useState } from 'react'
import type { Building, Case } from '../api'
import { fabric } from '../fabric'
import { DEMO } from '../mode'
import { BackHome, firstName, Title } from '../parts'
import { RecordedSill, Script, Sill, useTalk } from '../talk'

const [FEWEST, MOST] = [2, 4]

export function CourtyardScreen({ building, now }: { building: Building; now: Case | null }) {
  const people = building.characters
  const talk = useTalk('/courtyard', 'courtyard')
  const [present, setPresent] = useState(() => people.slice(0, MOST).map((c) => c.id))
  const flip = (id: number) => setPresent((old) => (old.includes(id) ? old.filter((other) => other !== id) : [...old, id]))
  const here = people.filter((c) => present.includes(c.id)).map((c) => firstName(c.name))
  return (
    <main className="close-up">
      <div className="mx-auto max-w-[72rem] px-3 pt-4 pb-10 sm:px-8">
        <BackHome />
        <header className="mt-3 mb-4 max-w-[44rem]">
          <Title>Courtyard</Title>
          <p className="mt-1">Everyone here hears everything, so nobody will talk about a secret. For that, visit them alone.</p>
        </header>
        {!DEMO && <fieldset className="mb-4">
          <legend className="mb-3 text-lg">Who comes down? Pick {FEWEST} to {MOST} people.</legend>
          <div className="grid grid-cols-3 gap-x-3 gap-y-3 border-t-[3px] border-plum pt-2 sm:grid-cols-6 sm:gap-x-5">
            {people.map((c) => {
              const on = present.includes(c.id)
              return (
                <label key={c.id} className="has-focus-visible:outline-3 has-focus-visible:outline-offset-4 has-focus-visible:outline-plum">
                  <span aria-hidden className="cloth folds" data-here={on} style={on ? fabric(c.curtain) : undefined} />
                  <span className="mt-1 flex items-center gap-2 font-sign font-bold">
                    <input type="checkbox" className="h-5 w-5" checked={on} onChange={() => flip(c.id)}
                      disabled={talk.busy || (on ? present.length <= FEWEST : present.length >= MOST)} />
                    {firstName(c.name)}
                  </span>
                </label>
              )
            })}
          </div>
          <p role="status" className={present.length === MOST || present.length === FEWEST ? 'mt-2' : ''}>
            {present.length >= MOST && people.length > MOST ? `${MOST} is the most. To swap someone, untick a name first.` : present.length <= FEWEST ? `${FEWEST} is the fewest. To swap someone, tick a name first.` : ''}
          </p>
        </fieldset>}
        <div className="border-[0.8rem] border-b-0 border-plum bg-white">
          <Script now={now} talk={talk} people={people} className={DEMO ? 'min-h-[16rem]' : 'h-[max(11rem,calc(100dvh-38rem))] sm:h-[max(13rem,calc(100dvh-33rem))]'}
            empty={DEMO ? 'Nobody has come down yet.' : `${here.join(', ')} came down. Say something. Use a name, and that person answers first.`} />
        </div>
        {DEMO ? <RecordedSill talk={talk} /> : <Sill talk={talk} to="everyone" now={now} closed={building.closed} extra={{ present }} />}
      </div>
    </main>
  )
}
