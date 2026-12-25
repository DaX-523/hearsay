/** True only in the public demo: `vite build --mode demo`. The builds drop whatever the other one needs. */
export const DEMO = import.meta.env.MODE === 'demo'
