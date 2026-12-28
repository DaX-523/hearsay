// The case, as every screen needs it.
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type Case, type Character } from './api'
import { Ask, firstName, Swatch } from './parts'
import { go } from './route'
import { cutAt, versionOf } from './story'

export function useCaseAction<T = Case>(path: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body?: object) => api<T>('POST', `/case${path}`, body),
    onSettled: () => client.invalidateQueries({ queryKey: ['case'] }),
  })
}

export function EndCase({ onEnded }: { onEnded?: () => void }) {
  const end = useCaseAction('/end')
  return (
    <Ask label="End the case" question="End it now, without accusing anyone? You will see what really happened." yes="Yes, end the case" no="Keep playing"
      waiting={end.isPending} error={end.error} onYes={() => end.mutate(undefined, { onSuccess: onEnded })} />
  )
}

/** Only in the demo: back to the first screen, with nothing read and nothing asked. In the middle of a case it asks first. */
export function Again({ look = 'act', sure = false }: { look?: string; sure?: boolean }) {
  const client = useQueryClient()
  const again = useMutation({ mutationFn: () => api('POST', '/restart'), onSuccess: () => { go('/'); client.resetQueries() } })
  if (!sure) return <button type="button" className={look} onClick={() => again.mutate()}>Start this case again</button>
  return (
    <Ask label="Start this case again" look={look} question="Start again from the first screen? What you have read and asked will be gone." yes="Yes, start again" no="Go on with this one"
      waiting={again.isPending} onYes={() => again.mutate()} />
  )
}

/** The secret with one version of its detail, and that detail marked. */
export function Version({ now, version }: { now: Pick<Case, 'sentence' | 'values'>; version: number }) {
  const [before, detail, after] = versionOf(now.sentence, now.values, version)
  return <>{before}{detail && <mark>{detail}</mark>}{after}</>
}

/** Someone's exact words, with the detail marked if it is in them. */
const Marked = ({ text, values }: { text: string; values: string[] }) => cutAt(text, values).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))

/** Every hint so far, and the answer to the one question: the exact words, who said them and on which morning. It draws no
 * conclusions: that is the game. */
export function Heard({ now, characters }: { now: Case | null; characters: Character[] }) {
  if (!now?.heard.length) return <p>Nothing yet. When a neighbour hints at the secret, their words are kept here.</p>
  const said = (id: number, when: string, text: string) => {
    const who = characters.find((c) => c.id === id)
    return (
      <li key={when + id} className="flex items-start gap-3">
        <Swatch curtain={who?.curtain ?? 'you'} className="h-8 w-8 shrink-0" />
        <span><b>{firstName(who?.name ?? 'Someone')}</b>, {when}: “<Marked text={text} values={now.values} />”</span>
      </li>
    )
  }
  return (
    <ul className="space-y-3">
      {now.heard.map(({ character_id, night, text }) => said(character_id, `on the morning after night ${night}`, text))}
      {now.asked?.answer && said(now.asked.character_id, `when you asked if they told anyone, after night ${now.asked.night}`, now.asked.answer)}
    </ul>
  )
}
