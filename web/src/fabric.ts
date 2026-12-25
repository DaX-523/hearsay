// Curtains. Each neighbour has a colour and a pattern of their own, and that is how you know them everywhere.
// The patterns also differ in black and white, so colour is never the only sign.
import type { CSSProperties } from 'react'

type Cloth = { name: string; ground: string; size: [number, number]; art: string }

const CLOTHS: Record<string, Cloth> = {
  checks: {
    name: 'Red checks',
    ground: '#fbeeec',
    size: [28, 28],
    art: '<path d="M0 0h14v28H0z" fill="#c23a36" opacity=".55"/><path d="M0 0h28v14H0z" fill="#c23a36" opacity=".55"/>',
  },
  stripes: {
    name: 'Orange stripes',
    ground: '#fff6ea',
    size: [30, 10],
    art: '<path d="M0 0h15v10H0z" fill="#e06a1f"/>',
  },
  staves: {
    name: 'Navy music lines',
    ground: '#dfe8f5',
    size: [52, 46],
    art:
      '<path d="M0 8h52M0 14h52M0 20h52M0 26h52M0 32h52" stroke="#22386b" stroke-width="1.7"/>' +
      '<ellipse cx="15" cy="23" rx="4.6" ry="3.5" fill="#22386b"/><path d="M19 22V5" stroke="#22386b" stroke-width="2"/>' +
      '<ellipse cx="39" cy="17" rx="4.6" ry="3.5" fill="#22386b"/><path d="M35 18v17" stroke="#22386b" stroke-width="2"/>',
  },
  dots: {
    name: 'Teal with white dots',
    ground: '#14606a',
    size: [26, 26],
    art: '<g fill="#fff"><circle cx="6.5" cy="6.5" r="4.4"/><circle cx="19.5" cy="19.5" r="4.4"/></g>',
  },
  diamonds: {
    name: 'Purple diamonds',
    ground: '#f3d3e5',
    size: [28, 44],
    art: '<path d="M14 0l14 22-14 22L0 22z" fill="#86276a"/>',
  },
  zigzag: {
    name: 'Green zigzag',
    ground: '#e6f2d8',
    size: [28, 20],
    art: '<path d="M-2 17l9-12 7 9 7-9 9 12" fill="none" stroke="#38762f" stroke-width="5"/>',
  },
  waves: {
    name: 'Blue scales',
    ground: '#2a50b8',
    size: [32, 28],
    art:
      '<g fill="none" stroke="#dfe8ff" stroke-width="2.6"><path d="M0 0a16 14 0 0 0 32 0"/>' +
      '<path d="M-16 14a16 14 0 0 0 32 0M16 14a16 14 0 0 0 32 0"/></g>',
  },
  crosses: {
    name: 'Grey crosses',
    ground: '#ececf0',
    size: [26, 26],
    art: '<path d="M7 2v10M2 7h10M20 15v10M15 20h10" stroke="#45434f" stroke-width="3.2"/>',
  },
  // Flat 2B has a plain blind with slats.
  you: { name: 'Your blind', ground: '#fff', size: [12, 12], art: '<path d="M0 11h12" stroke="#3a1d3b" stroke-width="1.6"/>' },
}

export const CURTAINS = Object.keys(CLOTHS).filter((key) => key !== 'you')
export const clothName = (curtain: string) => (CLOTHS[curtain] ?? CLOTHS.you!).name

/** The style for anything made of this cloth. `scale` makes the pattern smaller for thin strips. */
export function fabric(curtain: string, scale = 1): CSSProperties {
  const { ground, size, art } = CLOTHS[curtain] ?? CLOTHS.you!
  const [w, h] = size
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${art}</svg>`
  return {
    backgroundColor: ground,
    backgroundImage: `url("data:image/svg+xml,${encodeURIComponent(svg)}")`,
    backgroundSize: `${w * scale}px ${h * scale}px`,
  }
}
