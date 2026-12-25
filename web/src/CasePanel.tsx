// The game on the plain page: the secret, the nights, the accusation and what really happened.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { api, type Case, type Character, type Idea, type Reveal } from './api'

function useCaseAction<T = Case>(path: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body?: object) => api<T>('POST', `/case${path}`, body),
    onSettled: () => client.invalidateQueries({ queryKey: ['case'] }),
  })
}

export function CasePanel({ now, characters }: { now: Case | null; characters: Character[] }) {
  const [another, setAnother] = useState(false)
  if (!now || (now.state === 'closed' && another)) return <NewCase onStarted={() => setAnother(false)} />
  if (now.state === 'closed') {
    return (
      <section aria-label="The case">
        <WhatHappened now={now} characters={characters} />
        <button onClick={() => setAnother(true)}>Start another case</button>
      </section>
    )
  }
  return <Running now={now} characters={characters} />
}

function NewCase({ onStarted }: { onStarted: () => void }) {
  const [sentence, setSentence] = useState('')
  const [values, setValues] = useState(['', '', '', ''])
  const [nouns, setNouns] = useState('')
  const suggest = useMutation({
    mutationFn: () => api<Idea>('POST', '/case/suggest', { sentence }),
    onSuccess: (idea) => {
      setValues(idea.values)
      setNouns(idea.key_nouns.join(', '))
    },
  })
  const start = useCaseAction('')
  const submit = (event: FormEvent) => {
    event.preventDefault()
    const key_nouns = nouns.split(',').map((n) => n.trim()).filter(Boolean)
    start.mutate({ sentence, values, key_nouns }, { onSuccess: onStarted })
  }
  const error = start.error ?? suggest.error
  return (
    <section aria-label="Start a case">
      <h2>Start a case</h2>
      <p>Write a secret in one sentence. Tell it to 2 or 3 people, let the nights pass, and work out who told first.</p>
      <p><b>Make one up. Do not use a real secret.</b> What you write goes to AI model providers.</p>
      <form onSubmit={submit}>
        <label>
          The secret{' '}
          <input value={sentence} onChange={(e) => setSentence(e.target.value)} maxLength={160} placeholder="The party is on Friday" />
        </label>
        <button type="button" onClick={() => suggest.mutate()} disabled={suggest.isPending || sentence.trim().length < 5}>
          {suggest.isPending ? 'Thinking…' : 'Suggest the rest'}
        </button>
        {values.map((value, i) => (
          <label key={i}>
            {i === 0 ? 'The detail that can change' : `False version ${i}`}{' '}
            <input value={value} maxLength={40} onChange={(e) => setValues(values.map((old, n) => (n === i ? e.target.value : old)))} />
          </label>
        ))}
        <label>
          What it is about, in one or two words{' '}
          <input value={nouns} onChange={(e) => setNouns(e.target.value)} placeholder="party" />
        </label>
        <button disabled={start.isPending || !sentence.trim() || values.some((v) => !v.trim()) || !nouns.trim()}>Start the case</button>
      </form>
      {error && <p role="alert">{error.message}</p>}
    </section>
  )
}

function Running({ now, characters }: { now: Case; characters: Character[] }) {
  const night = useCaseAction<{ ok: boolean }>('/night')
  const accuse = useCaseAction('/accuse')
  const [accused, setAccused] = useState<number>()
  const name = (id: number) => characters.find((c) => c.id === id)?.name ?? 'Someone'
  const waiting = now.state === 'night' || night.isPending
  const last = now.night >= now.last_night
  return (
    <section aria-label="The case">
      <h2>{now.night === 0 ? 'Before the first night' : `Night ${now.night} of ${now.last_night} has passed`}</h2>
      <p>The secret: {now.sentence}</p>
      <h3>You told</h3>
      {now.told.length === 0 && <p>Nobody yet. Visit 2 or 3 people and press “Tell the secret”.</p>}
      <ul>{now.told.map((t) => <li key={t.character_id}>{name(t.character_id)}: “{now.values[t.version]}”</li>)}</ul>
      <p>
        Straight question: {now.asked ? `used on ${name(now.asked.character_id)}, after night ${now.asked.night}` : 'not used yet'}
      </p>
      <p>
        {!last && (
          <button onClick={() => night.mutate(undefined)} disabled={waiting || now.told.length < 2}>
            {waiting ? 'The night is passing…' : 'Let the night pass'}
          </button>
        )}{' '}
        <EndCase />
      </p>
      {last && <p>All {now.last_night} nights have passed. Visit anyone who has something new to say, then accuse someone.</p>}
      {night.error && <p role="alert">{night.error.message}</p>}
      <h3>Who told first?</h3>
      {!now.can_accuse && <p>You can accuse someone after the first hint.</p>}
      {now.can_accuse && !accused && now.told.map((t) => (
        <button key={t.character_id} onClick={() => setAccused(t.character_id)}>Accuse {name(t.character_id)}</button>
      ))}
      {now.can_accuse && accused && (
        <p>
          You get one try. Is it {name(accused)}?{' '}
          <button onClick={() => accuse.mutate({ character_id: accused })} disabled={accuse.isPending}>Yes, accuse {name(accused)}</button>{' '}
          <button onClick={() => setAccused(undefined)}>Not yet</button>
        </p>
      )}
      {accuse.error && <p role="alert">{accuse.error.message}</p>}
    </section>
  )
}

export function EndCase({ onEnded }: { onEnded?: () => void }) {
  const end = useCaseAction('/end')
  const [asking, setAsking] = useState(false)
  if (!asking) return <button onClick={() => setAsking(true)}>End the case</button>
  return (
    <span>
      End it and see what happened?{' '}
      <button onClick={() => end.mutate(undefined, { onSuccess: onEnded })} disabled={end.isPending}>Yes, end the case</button>{' '}
      <button onClick={() => setAsking(false)}>Keep playing</button>
      {end.error && <span role="alert"> {end.error.message}</span>}
    </span>
  )
}

function WhatHappened({ now, characters }: { now: Case; characters: Character[] }) {
  const reveal = useQuery({ queryKey: ['reveal', now.id], queryFn: () => api<Reveal>('GET', '/case/reveal') })
  const name = (id: number) => characters.find((c) => c.id === id)?.name ?? 'Someone'
  if (reveal.isPending) return <p>Loading…</p>
  if (reveal.error) return <p role="alert">{reveal.error.message}</p>
  const { first, nights, accusation, sentence, told, values } = reveal.data
  return (
    <>
      <h2>What really happened</h2>
      {accusation && (
        <p>
          <b>{accusation.correct ? 'You were right.' : 'You were wrong.'}</b> You accused {name(accusation.character_id)}.
        </p>
      )}
      <p>{first.length ? `${first.map(name).join(' and ')} told first.` : 'Nobody told anyone.'}</p>
      <p>The secret: {sentence}</p>
      <ul>{told.map((t) => <li key={t.character_id}>You told {name(t.character_id)}: “{values[t.version]}”</li>)}</ul>
      <ol>
        {nights.map(({ night, visits }) => (
          <li key={night}>
            Night {night}
            <ul>
              {visits.map((v) => (
                <li key={v.guest_id}>
                  {name(v.guest_id)} visited {name(v.host_id)}.{' '}
                  {v.telling && (
                    <b>
                      {name(v.telling.from)} told {name(v.telling.to)}: “{v.telling.value}”{v.telling.changed && ' (changed on the way)'}.
                    </b>
                  )}
                  <details>
                    <summary>Read the scene</summary>
                    {v.lines.map((line, i) => <p key={i}><b>{name(line.character_id)}</b> {line.text}</p>)}
                  </details>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </>
  )
}
