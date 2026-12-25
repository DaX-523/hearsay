// The case, as every screen needs it.
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type Case } from './api'
import { Ask } from './parts'
import { versionOf } from './story'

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

/** The secret with one version of its detail, and that detail marked. */
export function Version({ now, version }: { now: Pick<Case, 'sentence' | 'values'>; version: number }) {
  const [before, detail, after] = versionOf(now.sentence, now.values, version)
  return <>{before}{detail && <mark>{detail}</mark>}{after}</>
}
