# Runs

Every run of `make evals` is kept, also the ones that were thrown out. The table in the main README comes from the last
one. No prompt and no scene was changed between the runs.

| Run | Used? | Why |
|---|---|---|
| [2026-12-25-090531](2026-12-25-090531/report.md) | No | OpenRouter lets a new account ask the judge 20 times a minute, and the runner did not wait. 28 scenes failed on that, among them all 20 about denying and keeping out of it. It also showed that "Forget this" left one fact in a prompt. Both were bugs. After fixing them, everything ran again. |
| [2026-12-25-091629](2026-12-25-091629/report.md) | No | 5 facts were still in a prompt after "Forget this". The fix after the first run had not found the real cause: a second memory that went along was gone from the notebook, but its messages stayed. After the real fix, everything ran again. |
| [2026-12-25-093138](2026-12-25-093138/report.md) | Yes | All 222 scenes got an answer |
