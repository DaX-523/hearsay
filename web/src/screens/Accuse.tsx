// One accusation: who told first? Only the people you told can be the answer.
import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import type { Building, Case } from '../api'
import { useCaseAction, Version } from '../case'
import { Act, BackHome, firstName, Pane, Problem, Title } from '../parts'
import { go } from '../route'

export function AccuseScreen({ building, now }: { building: Building; now: Case | null }) {
  const accuse = useCaseAction('/accuse')
  const [picked, setPicked] = useState<number>()
  const [sure, setSure] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  const close = () => {
    flushSync(() => setSure(false))
    opener.current?.focus()
  }
  const suspects = now ? building.characters.filter((c) => now.told.some((t) => t.character_id === c.id)) : []
  const person = suspects.find((c) => c.id === picked)
  return (
    <main className="close-up">
      <div className="mx-auto max-w-[60rem] px-4 pt-4 pb-12 sm:px-8">
        <BackHome />
        <Title className="mt-3">Who told first?</Title>
        {!now?.can_accuse ? (
          <>
            <p className="my-3">{!now ? 'There is no case to solve. Make up a secret first.' : now.state === 'closed' ? 'This case is over.' : 'You cannot accuse anyone yet. Wait until a neighbour hints that they heard something.'}</p>
            {now?.state === 'closed' && <button className="act act-main" onClick={() => go('/reveal')}>See what really happened</button>}
          </>
        ) : (
          <>
            <p className="mt-1 mb-5 max-w-[40rem]">One of these neighbours was the first to pass your secret on. You get one try.</p>
            <fieldset>
              <legend className="sr-only">Pick one neighbour</legend>
              <div className="grid gap-6 sm:grid-cols-3">
                {suspects.map((c) => (
                  <label key={c.id} className="has-focus-visible:outline-3 has-focus-visible:outline-offset-6 has-focus-visible:outline-plum">
                    <Pane curtain={c.curtain} lit={picked === c.id} className="aspect-[16/10]" />
                    <span className="mt-2 flex items-center gap-2 font-sign text-xl font-bold">
                      <input type="radio" name="who" className="h-5 w-5" checked={picked === c.id} onChange={() => { setPicked(c.id); setSure(false) }} />
                      {firstName(c.name)}, {c.flat}
                    </span>
                    <span>You said: “<Version now={now} version={now.told.find((t) => t.character_id === c.id)!.version} />”</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="mt-7">
              {!sure ? (
                <button ref={opener} className="act act-main text-lg" disabled={!person} onClick={() => setSure(true)}>{person ? `Accuse ${firstName(person.name)}` : 'Pick someone to accuse'}</button>
              ) : person && (
                <div className="sheet max-w-[36rem] p-4" onKeyDown={(event) => event.key === 'Escape' && close()}>
                  <h2>Accuse {firstName(person.name)}?</h2>
                  <p className="mt-1">This ends the case, and you will see what really happened.</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button autoFocus className="act" onClick={close}>Not yet</button>
                    <Act className="act act-main" waiting={accuse.isPending} onClick={() => accuse.mutate({ character_id: person.id }, { onSuccess: () => go('/reveal') })}>
                      Yes, accuse {firstName(person.name)}
                    </Act>
                  </div>
                </div>
              )}
              <Problem error={accuse.error} />
            </div>
          </>
        )}
      </div>
    </main>
  )
}
