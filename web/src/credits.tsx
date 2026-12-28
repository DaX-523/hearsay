// Only in the demo: who built it, and how it works in two lines. api/tests/test_demo.py checks the numbers against the evals.
export const BuiltBy = ({ className = '' }: { className?: string }) => (
  <section aria-label="About Hearsay" className={`max-w-[36rem] ${className}`}>
    <p className="flex flex-wrap items-center gap-x-6">
      <b>Built by Daksh Dhama</b>
      <a className="quiet alone" href="https://dakshdhama.in">dakshdhama.in</a>
      <a className="quiet alone" href="https://github.com/DaX-523/hearsay">The code on GitHub</a>
    </p>
    <p>Code decides what each character may know. The AI only finds the words.</p>
    <p className="mt-1">In 150 pressure tests, Hearsay gave away 0 secrets and a normal prompt gave away 20, after my hand check.</p>
  </section>
)
