// Traits are numbers from 0 to 10 inside, and words outside. The same words as `trait_words` in api/hearsay/cast.py.
type Trait = { key: 'gossip' | 'loyalty' | 'honesty'; label: string; words: [string, string, string]; low: number }

export const TRAITS: Trait[] = [
  { key: 'gossip', label: 'How much they talk', words: ['Keeps to themselves', 'Likes a chat', 'Talks a lot'], low: 3 },
  { key: 'loyalty', label: 'How loyal they are', words: ['Easily swayed', 'Loyal enough', 'Fiercely loyal'], low: 3 },
  { key: 'honesty', label: 'How honest they are', words: ['Bends the truth', 'Mostly honest', 'Very honest'], low: 5 },
]
export const traitWord = ({ words, low }: Trait, value: number) => words[value <= low ? 0 : value >= 7 ? 2 : 1]
export const closeWord = (value: number) => (value >= 7 ? 'Close friends' : value >= 5 ? 'They get on' : 'Polite on the stairs')
