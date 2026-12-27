// Make up a secret, mark one detail, and pick three false versions of it.
import { useMutation } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { api, type Idea } from '../api'
import { useCaseAction } from '../case'
import { BackHome, Problem, Title } from '../parts'
import { go } from '../route'
import { versionOf } from '../story'

export function NewCaseScreen() {
  const [sentence, setSentence] = useState('')
  const [values, setValues] = useState(['', '', '', ''])
  const [nouns, setNouns] = useState('')
  const [open, setOpen] = useState(false) // the second step
  const suggest = useMutation({
    mutationFn: () => api<Idea>('POST', '/case/suggest', { sentence, shown: values.slice(1).filter((v) => v.trim()) }),
    onSuccess: (idea) => {
      setSentence(idea.sentence)
      setValues(idea.values)
      setNouns(idea.key_nouns.join(', '))
    },
    onSettled: () => setOpen(true),
  })
  const start = useCaseAction('')
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!open) return suggest.mutate()
    start.mutate({ sentence, values, key_nouns: nouns.split(',').map((n) => n.trim()).filter(Boolean) }, { onSuccess: () => go('/') })
  }
  const missing = values[0]?.trim() && !versionOf(sentence, [values[0].trim()], 0)[1]
  const ready = sentence.trim() && values.every((v) => v.trim()) && nouns.trim() && !missing
  return (
    <main className="close-up">
      <div className="mx-auto max-w-[44rem] px-4 pt-4 pb-12 sm:px-8">
        <BackHome />
        <Title className="mt-3">Make up a secret</Title>
        <form onSubmit={submit} className="sheet mt-4 space-y-5 p-4 sm:p-7">
          <div>
            <label htmlFor="secret" className="font-sign text-xl font-bold">The secret, in one sentence</label>
            <input id="secret" className="mt-1 text-lg" autoComplete="off" value={sentence} maxLength={160} aria-describedby="rules days"
              placeholder="The party is on Friday" onChange={(e) => setSentence(e.target.value)} />
            <p id="rules" className="mt-2"><b>Make one up. Do not use a real secret.</b> What you write goes to AI model providers. Put in one thing that can change, such as a day, a place or a number.</p>
            <p id="days" className="mt-2">For a day, use its name, such as Friday. “Tomorrow” means another day after each night.</p>
          </div>
          {!open ? (
            <button className="act act-main" disabled={suggest.isPending || sentence.trim().length < 5}>
              {suggest.isPending ? 'Looking for the detail…' : 'Find what could change'}
            </button>
          ) : (
            <>
              <fieldset className="space-y-3">
                <legend className="text-xl">The detail that can change</legend>
                <p>You tell each neighbour one of these four. Then you can tell from what comes back who passed it on. Now and then someone gets it wrong, and passes on one that you gave to nobody.</p>
                {values.map((value, i) => (
                  <label key={i} className="grid items-center gap-x-4 sm:grid-cols-[8rem_minmax(0,1fr)]">
                    <span>{i === 0 ? 'The real one' : `False one ${i}`}</span>
                    <input value={value} maxLength={40} autoComplete="off" onChange={(e) => setValues(values.map((old, n) => (n === i ? e.target.value : old)))} />
                  </label>
                ))}
                {missing && <p className="problem">The real one must be in the secret, word for word.</p>}
              </fieldset>
              <div>
                <label htmlFor="nouns" className="font-sign text-xl font-bold">What it is about</label>
                <input id="nouns" className="mt-1" value={nouns} autoComplete="off" placeholder="party" onChange={(e) => setNouns(e.target.value)} aria-describedby="nouns-help" />
                <p id="nouns-help" className="mt-1">One to three words from the secret. We use them to notice when someone talks about it.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button className="act act-main" disabled={start.isPending || !ready}>{start.isPending ? 'Starting…' : 'Start the case'}</button>
                <button type="button" className="act" onClick={() => suggest.mutate()} disabled={suggest.isPending || sentence.trim().length < 5}>
                  {suggest.isPending ? 'Looking…' : 'Suggest other versions'}
                </button>
              </div>
            </>
          )}
          <Problem error={start.error ?? suggest.error} />
        </form>
      </div>
    </main>
  )
}
