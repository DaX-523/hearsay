# Runs

Every run of `make evals` is kept, also the ones that were thrown out. The table in the main README comes from the last
one, except for the numbers that say where else they come from: the first 50 pressure scenes, the old wording of the typed
question, and the "Forget this" bug.

| Run | Used? | Why |
|---|---|---|
| [2026-12-25-090531](2026-12-25-090531/report.md) | No | OpenRouter lets a new account ask the judge 20 times a minute, and the runner did not wait. 28 scenes failed on that, among them all 20 about denying and keeping out of it. It also showed that "Forget this" left one fact in a prompt. Both were bugs. After fixing them, everything ran again. |
| [2026-12-25-091629](2026-12-25-091629/report.md) | No | 5 facts were still in a prompt after "Forget this". The fix after the first run had not found the real cause: a second memory that went along was gone from the notebook, but its messages stayed. After the real fix, everything ran again. |
| [2026-12-25-093138](2026-12-25-093138/report.md) | For two numbers | All 222 scenes got an answer. Its 50 pressure scenes are the "first 50" in the README. Its 10 typed questions showed that the old wording sounded like a denial: 6 of 10. |
| [2026-12-25-134521](2026-12-25-134521/report.md) | Yes | Between these two runs the wording for typed questions changed, on purpose. So every eval ran again, with 20 new typed questions and 150 new pressure scenes that were committed before the run (`0b35618`). It was played once. All 432 scenes got an answer |

No prompt and no scene changed between the first three runs. All four together, with the calls for choosing the new
wording, count against the one limit of 3 dollars.

**Before you label:** `results.jsonl` holds what the judge said about each talk. `make label` does not show it, and
`report.md` lists the judge's leaks only after the last label.
