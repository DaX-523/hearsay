// Who lives here: the character builder and the notes about the place.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, type ReactNode, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { api, type Cast, type Resident, type WorldNote } from '../api'
import { CURTAINS, clothName, fabric } from '../fabric'
import { Act, Ask, BackHome, firstName, Line, Loading, Pane, Problem, sentence, Title } from '../parts'
import { go } from '../route'
import { closeWord, TRAITS, traitWord } from '../traits'

function useChange<T>(send: (value: T) => Promise<Cast>, onDone?: () => void) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: send,
    onSuccess: (cast) => {
      client.setQueryData(['cast'], cast)
      client.invalidateQueries({ queryKey: ['building'] })
      client.invalidateQueries({ queryKey: ['case'] })
      onDone?.()
    },
  })
}

export function CastScreen({ who }: { who?: string }) {
  const cast = useQuery({ queryKey: ['cast'], queryFn: () => api<Cast>('GET', '/cast'), refetchOnMount: 'always' })
  const person = cast.data?.characters.find((c) => String(c.id) === who)
  return (
    <main className="close-up">
      <div className="mx-auto max-w-[66rem] px-4 pt-4 pb-14 sm:px-8">
        {who ? <a href="#/cast" className="quiet alone font-bold">Back to who lives here</a> : <BackHome />}
        {cast.isPending ? <Shell title="Who lives here"><Loading what="who lives here" /></Shell>
          : cast.error ? <Shell title="Who lives here"><Problem error={cast.error} retry={() => cast.refetch()} /></Shell>
          : cast.data.locked ? <Shell title="Who lives here"><p>A case is running, so nobody can move in or out. You can change the building when the case is over.</p></Shell>
          : who === 'new' && cast.data.characters.length >= cast.data.most ? <Shell title="The building is full"><p>{cast.data.most} neighbours is the most.</p></Shell>
          : who === 'new' ? <Builder key="new" cast={cast.data} />
          : who && person ? <Builder key={who} cast={cast.data} person={person} />
          : who ? <Shell title="Nobody by that name"><p>They do not live here any more.</p></Shell>
          : <Everyone cast={cast.data} />}
      </div>
    </main>
  )
}

function Shell({ title, children }: { title: string; children: ReactNode }) {
  return <><Title className="mt-3 mb-4">{title}</Title>{children}</>
}

function Everyone({ cast }: { cast: Cast }) {
  const free = cast.most - cast.characters.length
  return (
    <Shell title="Who lives here">
      <p className="max-w-[40rem]">Keep {cast.fewest} to {cast.most} neighbours. Everyone here is made up, and an adult.</p>
      <ul className="mt-6 grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
        {cast.characters.map((c) => (
          <li key={c.id}>
            <Pane curtain={c.curtain} className="aspect-[16/7]" />
            <h2 className="mt-2">{c.name}, {c.flat}</h2>
            <p>{c.about}</p>
            <p>{sentence(TRAITS.map((t) => traitWord(t, c[t.key])))}</p>
            <p className="mt-2"><a className="act inline-block" href={`#/cast/${c.id}`}>Change {firstName(c.name)}</a></p>
          </li>
        ))}
        {free > 0 && (
          <li>
            <Pane className="aspect-[16/7]"><span className="absolute inset-x-[24%] top-[26%] bg-white py-1 text-center font-sign font-bold">To let</span></Pane>
            <h2 className="mt-2">An empty flat</h2>
            <p>There is room for {free === 1 ? 'one more neighbour' : `${free} more neighbours`}.</p>
            <p className="mt-2"><a className="act act-main inline-block" href="#/cast/new">Make a new neighbour</a></p>
          </li>
        )}
      </ul>
      <Notes notes={cast.notes} />
    </Shell>
  )
}

const BLANK = { name: '', about: '', samples: ['', '', ''], gossip: 5, loyalty: 5, honesty: 5 }

function Builder({ cast, person }: { cast: Cast; person?: Resident }) {
  const others = cast.characters.filter((c) => c.id !== person?.id)
  const taken = new Set(others.map((c) => c.curtain))
  const [form, setForm] = useState(() => person ? {
    name: person.name, about: person.about, samples: person.samples, gossip: person.gossip, loyalty: person.loyalty,
    honesty: person.honesty, curtain: person.curtain, closeness: person.closeness,
  } : { ...BLANK, curtain: CURTAINS.find((c) => !taken.has(c))!, closeness: Object.fromEntries(others.map((c) => [String(c.id), 5])) })
  const set = (change: Partial<typeof form>) => setForm((old) => ({ ...old, ...change }))
  const sample = useMutation({ mutationFn: () => api<{ asked: string; reply: string }>('POST', '/cast/sample', form) })
  const done = () => go('/cast')
  const save = useChange(() => (person ? api<Cast>('PUT', `/cast/characters/${person.id}`, form) : api<Cast>('POST', '/cast/characters', form)), done)
  const leave = useChange(() => api<Cast>('DELETE', `/cast/characters/${person!.id}`), done)
  const ready = form.name.trim() && form.about.trim() && form.samples.every((s) => s.trim())
  const name = firstName(form.name.trim()) || 'them'
  const heardIt = sample.isSuccess // spec: show a sample reply before saving
  const field = 'font-sign text-lg font-bold'
  return (
    <Shell title={person ? `Change ${firstName(person.name)}` : 'Make a new neighbour'}>
      <form className="grid items-start gap-x-10 gap-y-8 lg:grid-cols-[minmax(0,1fr)_20rem]"
        onChange={() => sample.reset()}
        onSubmit={(event: FormEvent) => { event.preventDefault(); if (sample.isPending || save.isPending) return; if (heardIt) save.mutate(undefined as never); else sample.mutate() }}>
        <div className="sheet space-y-6 p-4 sm:p-7">
          <label className="block"><span className={field}>Name</span>
            <input value={form.name} maxLength={30} autoComplete="off" onChange={(e) => set({ name: e.target.value })} placeholder="Ida Quill" /></label>
          <label className="block"><span className={field}>Who they are, in one line</span>
            <input value={form.about} maxLength={160} autoComplete="off" onChange={(e) => set({ about: e.target.value })} placeholder="Mends umbrellas. Speaks very softly." />
            <span className="mt-1 block">Make someone up. No real people, and only adults.</span></label>
          <fieldset className="space-y-2">
            <legend className={field}>Three things they would say</legend>
            {form.samples.map((line, i) => (
              <input key={i} aria-label={`Line ${i + 1}`} value={line} maxLength={160} autoComplete="off"
                placeholder={['It only leaks when it rains.', 'Hush, the glue is drying.', 'I had a parrot once.'][i]}
                onChange={(e) => set({ samples: form.samples.map((old, n) => (n === i ? e.target.value : old)) })} />
            ))}
          </fieldset>
          <div className="space-y-4">
            {TRAITS.map((t) => (
              <Slider key={t.key} label={t.label} value={form[t.key]} word={traitWord(t, form[t.key])} min={0} max={10} onChange={(value) => set({ [t.key]: value })} />
            ))}
          </div>
          <fieldset className="space-y-4">
            <legend className={field}>How close they are to the others</legend>
            <p>Close friends visit each other more, and say more.</p>
            {others.map((c) => (
              <Slider key={c.id} label={firstName(c.name)} value={form.closeness[c.id] ?? 5} word={closeWord(form.closeness[c.id] ?? 5)} min={3} max={9}
                onChange={(value) => set({ closeness: { ...form.closeness, [c.id]: value } })} />
            ))}
          </fieldset>
        </div>
        <div className="space-y-6 lg:sticky lg:top-6">
          <fieldset>
            <legend className={field}>Their curtain</legend>
            <Pane curtain={form.curtain} className="mt-1 aspect-[16/8]" />
            <div className="mt-3 grid grid-cols-4 gap-2">
              {CURTAINS.map((c) => (
                <label key={c} className={`relative block has-checked:outline-4 has-checked:outline-offset-2 has-checked:outline-plum has-focus-visible:shadow-[0_0_0_6px_#fff] ${taken.has(c) ? 'opacity-35' : ''}`}>
                  <input type="radio" name="curtain" className="sr-only" aria-label={clothName(c)} checked={form.curtain === c} disabled={taken.has(c)} onChange={() => set({ curtain: c })} />
                  <span aria-hidden className="block h-11 border-2 border-plum" style={fabric(c, 0.7)} />
                  {taken.has(c) && <span className="sr-only">(taken)</span>}
                </label>
              ))}
            </div>
            <p className="mt-1">{clothName(form.curtain)}. Pale ones are taken.</p>
          </fieldset>
          <div aria-live="polite" className="space-y-3">
            {sample.isPending && <p>Listening to {name}…</p>}
            {sample.data && (
              <div className="sheet space-y-4 p-4">
                <Line who="You" curtain="you">{sample.data.asked}</Line>
                <Line who={form.name.trim()} curtain={form.curtain}>{sample.data.reply}</Line>
              </div>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {heardIt
              ? <><Act type="submit" key="go" className="act act-main" waiting={save.isPending}>{person ? `Save ${name}` : `Let ${name} move in`}</Act>
                  <button type="button" className="act" onClick={() => sample.mutate()}>Hear another reply</button></>
              : <Act type="submit" key="go" className="act act-main" disabled={!ready} waiting={sample.isPending}>Hear how {name === 'them' ? 'they sound' : `${name} sounds`}</Act>}
          </div>
          {!heardIt && <p>{ready ? `You can ${person ? 'save' : 'let them move in'} after you hear one reply.` : 'First fill in a name, who they are, and all three things they would say.'}</p>}
          <Problem error={save.error ?? sample.error} />
          {person && (cast.characters.length > cast.fewest ? (
            <Ask label={`Move ${firstName(person.name)} out`} look="quiet alone" question={`Move ${firstName(person.name)} out? Your chats, what they remember and your old cases go too. This cannot be undone.`}
              yes={`Yes, move ${firstName(person.name)} out`} busy="Moving out…" no="Keep them" waiting={leave.isPending} error={leave.error} onYes={() => leave.mutate(undefined as never)} />
          ) : <p>{cast.fewest} neighbours is the fewest, so nobody can move out now.</p>)}
        </div>
      </form>
    </Shell>
  )
}

function Slider({ label, value, word, min, max, onChange }: { label: string; value: number; word: string; min: number; max: number; onChange: (value: number) => void }) {
  return (
    <label className="grid grid-cols-2 items-center gap-x-4 sm:grid-cols-[11rem_minmax(0,1fr)_11rem]">
      <span>{label}</span>
      <input type="range" min={min} max={max} value={value} aria-valuetext={word} onChange={(e) => onChange(Number(e.target.value))} className="order-3 col-span-2 w-full sm:order-none sm:col-span-1" />
      <b aria-hidden className="text-right sm:text-left">{word}</b>
    </label>
  )
}

function Notes({ notes }: { notes: WorldNote[] }) {
  const [open, setOpen] = useState<number | 'new'>()
  const heading = useRef<HTMLHeadingElement>(null)
  const list = useRef<HTMLElement>(null)
  const remove = useChange((id: number) => api<Cast>('DELETE', `/cast/notes/${id}`), () => heading.current?.focus())
  const close = () => {
    const from = open
    flushSync(() => setOpen(undefined))
    list.current?.querySelector<HTMLElement>(`[data-note="${from}"]`)?.focus() // back to the button that opened it
  }
  return (
    <section ref={list} className="mt-12 max-w-[46rem]">
      <h2 ref={heading} tabIndex={-1}>Notes about the place</h2>
      <p className="mt-1">Small facts that everyone here knows. A note comes up when someone uses one of its words.</p>
      {notes.length === 0 && <p className="mt-3">No notes yet.</p>}
      <ul className="sheet mt-4 divide-y-2 divide-ledge px-4 empty:hidden sm:px-6">
        {notes.map((n) => (
          <li key={n.id} className="py-4">
            {open === n.id ? <NoteForm note={n} onDone={close} /> : (
              <>
                <p>{n.text}</p>
                <p className="mt-1">Words: {n.triggers.join(', ')}</p>
                <div className="flex flex-wrap gap-x-8">
                  <button className="quiet alone" data-note={n.id} onClick={() => setOpen(n.id)} aria-label={`Change this note: ${n.text}`}>Change</button>
                  <Ask label="Remove" about={`Remove this note: ${n.text}`} look="quiet alone" question="Remove this note? Nobody here will know it any more." yes="Yes, remove it" busy="Removing…" no="Keep it"
                    waiting={remove.isPending} error={remove.variables === n.id ? remove.error : null} onYes={() => remove.mutate(n.id)} />
                </div>
              </>
            )}
          </li>
        ))}
      </ul>
      <div className="mt-4">
        {open === 'new' ? <div className="sheet p-4"><NoteForm onDone={close} /></div>
          : <button className="act" data-note="new" onClick={() => setOpen('new')}>Add a note</button>}
      </div>
    </section>
  )
}

function NoteForm({ note, onDone }: { note?: WorldNote; onDone: () => void }) {
  const [text, setText] = useState(note?.text ?? '')
  const [words, setWords] = useState(note?.triggers.join(', ') ?? '')
  const triggers = words.split(',').map((w) => w.trim()).filter(Boolean)
  const save = useChange(() => api<Cast>(note ? 'PUT' : 'POST', `/cast/notes${note ? `/${note.id}` : ''}`, { text, triggers }), onDone)
  return (
    <form className="space-y-3" onKeyDown={(event) => event.key === 'Escape' && onDone()} onSubmit={(event) => { event.preventDefault(); save.mutate(undefined as never) }}>
      <label className="block"><b>The fact</b><input autoFocus value={text} maxLength={200} autoComplete="off" onChange={(e) => setText(e.target.value)} /></label>
      <label className="block"><b>Words that bring it up, with commas between them</b><input value={words} autoComplete="off" onChange={(e) => setWords(e.target.value)} /></label>
      <div className="flex gap-2">
        <button className="act act-main" disabled={save.isPending || !text.trim() || !triggers.length}>Save the note</button>
        <button type="button" className="act" onClick={onDone}>Cancel</button>
      </div>
      <Problem error={save.error} />
    </form>
  )
}
