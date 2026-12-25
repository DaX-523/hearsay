// Which screen to show, and the live updates that every screen needs.
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { ApiError, api, type Building, type Case, listen } from './api'
import { DEMO } from './mode'
import { go, useRoute } from './route'
import { AccuseScreen } from './screens/Accuse'
import { BuildingScreen } from './screens/Building'
import { CastScreen } from './screens/Cast'
import { CourtyardScreen } from './screens/Courtyard'
import { FirstScreen, LoadingBuilding, NoBuilding } from './screens/First'
import { FlatScreen } from './screens/Flat'
import { NewCaseScreen } from './screens/NewCase'
import { NotebookScreen } from './screens/Notebook'
import { RevealScreen } from './screens/Reveal'

export function App() {
  if (!DEMO) return <Screens />
  return (
    <>
      <p className="recorded-label">Recorded case</p>
      <Screens />
    </>
  )
}

function Screens() {
  const building = useQuery({ queryKey: ['building'], queryFn: () => api<Building>('GET', '/building') })
  const theCase = useQuery({ queryKey: ['case'], queryFn: () => api<Case | null>('GET', '/case'), enabled: building.isSuccess })
  const [screen, id] = useRoute()
  useCaseEvents(building.isSuccess)
  const known = building.data?.characters.some((c) => String(c.id) === id)
  const lost = building.isSuccess && screen === 'flat' && !known
  useEffect(() => {
    if (lost) go('/')
  }, [lost])

  if (building.isPending) return <LoadingBuilding />
  if (building.error instanceof ApiError && building.error.status === 401) return <FirstScreen />
  if (building.error) return <NoBuilding error={building.error} retry={() => building.refetch()} />
  if (theCase.isPending) return <LoadingBuilding />
  if (theCase.error) return <NoBuilding error={theCase.error} retry={() => theCase.refetch()} />

  const props = { building: building.data, now: theCase.data }
  const person = building.data.characters.find((c) => String(c.id) === id)
  // The keys make a screen start fresh, with the focus on its heading.
  if (screen === 'flat' && person) return <FlatScreen key={person.id} character={person} {...props} />
  if (screen === 'courtyard') return <CourtyardScreen {...props} />
  if (screen === 'notebook') return <NotebookScreen {...props} open={person} />
  if (!DEMO && screen === 'new') return <NewCaseScreen />
  if (screen === 'accuse') return <AccuseScreen {...props} />
  if (screen === 'reveal') return <RevealScreen {...props} seen={id === 'end'} />
  if (!DEMO && screen === 'cast') return <CastScreen key={id ?? 'all'} who={id} />
  return <BuildingScreen {...props} />
}

/** Nights pass in a worker, so the page hears about them as live events. */
function useCaseEvents(on: boolean) {
  const client = useQueryClient()
  useEffect(() => {
    if (!on) return
    return listen((event) => {
      if (['night_started', 'morning', 'case_closed'].includes(event.kind)) client.invalidateQueries({ queryKey: ['case'] })
    })
  }, [client, on])
}
