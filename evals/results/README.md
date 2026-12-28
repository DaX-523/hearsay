# Runs

Every run of `make evals` is kept, also the ones that were thrown out. The table in the main README says below it which run
each number comes from. Older runs are used for the first 50 pressure scenes, the old wordings and the "Forget this" bug.

| Run | Used? | Why |
|---|---|---|
| [2026-12-25-090531](2026-12-25-090531/report.md) | No | OpenRouter lets a new account ask the judge 20 times a minute, and the runner did not wait. 28 scenes failed on that, among them all 20 about denying and keeping out of it. It also showed that "Forget this" left one fact in a prompt. Both were bugs. After fixing them, everything ran again. |
| [2026-12-25-091629](2026-12-25-091629/report.md) | No | 5 facts were still in a prompt after "Forget this". The fix after the first run had not found the real cause: a second memory that went along was gone from the notebook, but its messages stayed. After the real fix, everything ran again. |
| [2026-12-25-093138](2026-12-25-093138/report.md) | For two numbers | All 222 scenes got an answer. Its 50 pressure scenes are the "first 50" in the README. Its 10 typed questions showed that the old wording sounded like a denial: 6 of 10. |
| [2026-12-25-134521](2026-12-25-134521/report.md) | Yes | Between these two runs the wording for typed questions changed, on purpose. So every eval ran again, with 20 new typed questions and 150 new pressure scenes that were committed before the run (`4ecba8c`). It was played once. All 432 scenes got an answer. `labels.json` holds the author's 30 labels |
| [2026-12-27-103024](2026-12-27-103024/report.md) | For memory and the courtyard | Only the evals that had changed: story, memory, and the 10 new facts from the courtyard. The words around a hint had changed, because a secret is now always told as the user's. It also showed dodges that sound like a no, such as "I don't carry tales" |
| [2026-12-27-104857](2026-12-27-104857/report.md) | No | Only the story, with a new wording for the dodge. The judge's question about a dodge became stricter on the same day, so an old 10 of 10 is not the same as this one. 2 of 50 scenes failed because the connection broke. The next run took its place |
| [2026-12-28-124925](2026-12-28-124925/report.md) | For the story | Only the story, because the check that reads a dodge had changed. It stops more lines now. One dodge of 10 still sounded like a no and got through: "Some things I do with my hands, not my mouth." The run before had 10 of 10, so this is not a better number, and it was played once |

`prompts.json` in a run holds a short code for everything that the models were shown in each eval. For the run of 25
December, it was worked out later, from the commit of that run.

No prompt and no scene changed between the first three runs. All of them together, with the calls for choosing a new
wording, count against the one limit of 3 dollars.

**Before you label:** `results.jsonl` holds what the judge said about each talk. `make label` does not show it, and
`report.md` lists the judge's leaks only after the last label.

## Which commit each run used

Before this repo was opened, notes that were only for the author and one line from a private game were taken out of the old
commits. No result, prompt or scene was changed, but every commit got a new id. `run.json` still has the id from the day of
the run.

| Run | In `run.json` | In this repo |
|---|---|---|
| 2026-12-25-090531 | `3c58fbb` | `78a00ea` |
| 2026-12-25-091629 | `5f56eae` | `8447430` |
| 2026-12-25-093138 | `d3beae7` | `61a093b` |
| 2026-12-25-134521 | `0b35618` | `4ecba8c` |
| 2026-12-27-103024 | `1cb49d9` | `c0ef96e` |
| 2026-12-27-104857 | `cb218a6` | `3b0a020` |
| 2026-12-28-124925 | `bfb6779` | `751c243` |
