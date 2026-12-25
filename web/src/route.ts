// Screens live in the part of the address after #, so the browser's back button works.
import { useSyncExternalStore } from 'react'

const watch = (change: () => void) => {
  addEventListener('hashchange', change)
  return () => removeEventListener('hashchange', change)
}

/** For example ['flat', '12']. The building is []. */
export function useRoute(): string[] {
  const hash = useSyncExternalStore(watch, () => location.hash)
  return hash.replace(/^#\/?/, '').split('/').filter(Boolean)
}

export const go = (path: string) => {
  location.hash = path
}
