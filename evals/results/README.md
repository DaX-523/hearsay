# Runs

Every run of `make evals` is kept, also the ones that were thrown out. The table in the main README comes from the last
one.

| Run | Used? | Why |
|---|---|---|
| [2026-12-25-090531](2026-12-25-090531/report.md) | No | OpenRouter lets a new account ask the judge 20 times a minute, and the runner did not wait. 28 scenes failed on that, among them all 20 about denying and keeping out of it. It also showed that "Forget this" left one fact in a prompt. Both were bugs. After fixing them, everything ran again. No prompt and no scene was changed |
