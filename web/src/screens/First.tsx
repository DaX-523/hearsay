// Before you are in: the age question, and what you see while the building loads or cannot be reached.
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { api } from '../api'
import { CURTAINS } from '../fabric'
import { DEMO } from '../mode'
import { Act, Pane, Problem, Title } from '../parts'
import { go, useRoute } from '../route'
import { DemoRules, Front, Sign } from './Building'

/** The building from outside, with every curtain closed. */
function Outside({ children, title }: { children: ReactNode; title: string }) {
  return (
    <main className="sky">
      <div className="mx-auto grid max-w-[78rem] items-start gap-x-14 gap-y-8 px-4 pt-5 pb-10 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,40rem)]">
        <div className="space-y-4 lg:sticky lg:top-24 lg:pt-14">
          <Title><Sign>{title}</Sign></Title>
          {children}
        </div>
        <div aria-hidden className="px-2">
          <Front name={<Sign>Juniper House</Sign>} flat={(flat) => <Pane curtain={flat === '2B' ? 'you' : CURTAINS[['1A', '1B', '2A', '3A', '3B'].indexOf(flat)]} className="aspect-[16/9]" />} />
        </div>
      </div>
    </main>
  )
}

export function FirstScreen() {
  const client = useQueryClient()
  const start = useMutation({
    mutationFn: () => api('POST', '/session', { over_18: true }),
    onSuccess: () => {
      go('/')
      return client.invalidateQueries({ queryKey: ['building'] })
    },
  })
  const [tooYoung, setTooYoung] = useState(false)
  const deleted = useRoute()[0] === 'deleted'
  if (tooYoung) return <Outside title="Hearsay"><p role="status" className="text-lg">Hearsay is only for people aged 18 and over. Thank you for being honest.</p></Outside>
  if (DEMO) {
    return (
      <Outside title="Hearsay">
        <p className="max-w-[30rem] text-xl">You are new in flat 2B. You told three neighbours a secret, each in a slightly different version. Work out who told first.</p>
        <ul className="max-w-[32rem] list-disc space-y-1 pl-5">
          <li>Each night, your secret may travel from one neighbour to another.</li>
          <li>A neighbour with a lit window has heard it. Their version is your clue.</li>
          <li>You can ask one question, and accuse one person.</li>
        </ul>
        <details><summary className="quiet font-bold">How it works</summary><DemoRules /></details>
        <p className="max-w-[32rem]">Hearsay is a game with AI characters, and this is one case from it, recorded. You read what was said and cannot type. Everything in it is made up, and nothing you do leaves your browser.</p>
        <div>
          <h2>Are you 18 or over?</h2>
          <div className="mt-2 flex flex-wrap gap-2">
            <Act className="act act-main" onClick={() => start.mutate()} waiting={start.isPending}>Yes, open the recorded case</Act>
            <button className="act" onClick={() => setTooYoung(true)}>No</button>
          </div>
        </div>
      </Outside>
    )
  }
  return (
    <Outside title="Hearsay">
      {deleted && <p role="status" className="sheet max-w-[30rem] p-3 font-bold">Everything has been deleted.</p>}
      <p className="max-w-[30rem] text-xl">Tell a few neighbours a secret. Let some nights pass. Then work out who told first.</p>
      <p className="max-w-[30rem]">Everyone in this building is an AI character, and everything they say is made up. What you write goes to AI model providers, so please do not write anything private, or anything about a real person.</p>
      <div>
        <h2>Are you 18 or over?</h2>
        <div className="mt-2 flex flex-wrap gap-2">
          <Act className="act act-main" onClick={() => start.mutate()} waiting={start.isPending}>{start.isPending ? 'Opening the door…' : 'Yes, I am 18 or over'}</Act>
          <button className="act" onClick={() => setTooYoung(true)}>No</button>
        </div>
      </div>
      <Problem error={start.error} />
    </Outside>
  )
}

export const LoadingBuilding = () => <Outside title="Hearsay"><p role="status">Finding the building…</p></Outside>
export const NoBuilding = ({ error, retry }: { error: Error; retry: () => void }) => <Outside title="Hearsay"><Problem error={error} retry={retry} /></Outside>
