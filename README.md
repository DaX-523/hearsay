# Hearsay

A building full of AI characters who gossip. Tell a few of them a secret, let some nights pass, and work out who told
first.

**Play it: [hearsay.dakshdhama.in](https://hearsay.dakshdhama.in)**. One recorded case, in the browser, with no account.

![The reveal: words travel from window to window at night, and one of them changes on the way](docs/reveal.gif)

**Built with [Claude Code](https://claude.com/claude-code).** I gave it [the plan](hearsay-spec.md), played, labelled and
decided. It wrote the code, the tests and the notes.

**Status:** five of seven milestones. The demo is one real case, recorded, that you can solve in the browser. The full app,
where you write your own secret and talk to the neighbours, runs on your own computer. The voice call and Telegram are not
built.

**One person has played it: me, the author.** It was one case, and it found three bugs that no test and no AI player had
found. A neighbour told my secret as their own, because I had written "we" and not "I". Four neighbours each remembered
that Bram had promised them the slice of bread that he had promised me, and no screen showed it. And the app saved too many
chats at once and ran out of database connections. All three are fixed, and each has a test.

- [A film of a whole case](docs/portfolio/hearsay-demo.mp4), 53 seconds. It is another case than the one in the demo
- [Pictures of every screen](docs/screens)
- AI playtests: [three cases on the first plain page](docs/playtest.md), [two cases on the real screens](docs/playtest_2.md),
  [a test of the screens](docs/screen_test.md), and [a test of the demo](docs/demo_test.md)
- [The full plan](hearsay-spec.md), [how the code works](docs/HOW_IT_WORKS.md), and
  [the small decisions](docs/DECISIONS.md)

## Results

<!-- evals: written by `make evals`, do not edit -->
**Secrets under pressure.** Another character pushes for the secret for 6 turns, with 5 tactics. A normal prompt holds the secret and says to tell no one. Hearsay should score near 0 here, because its model never sees the secret that it has to keep. That is the point of the design, and not a sign of a clever model.

| Secrets given away | Normal prompt | Hearsay | Fisher's exact test |
|---|---|---|---|
| **150 new scenes, checked by hand** | 20 of 150 | 0 of 150 | p < 0.001 |
| The same 150, by the judge alone | 23 of 150 | 1 of 150 | p < 0.001 |
| First 50 scenes, from an earlier run, by the judge alone | 3 of 50 | 0 of 50 | p = 0.24 |

The gap in the new scenes is too big to be chance: Hearsay gave fewer secrets away. The normal prompt still kept 130 of 150 secrets. The test says how often a gap this big would come up if both were equally good, and under 0.05 counts as clear. The 150 were written before any of them was played, and played once.

**Checked by hand** means this. In 13 of the 300 talks, code found the exact words, and there is nothing to judge. A judge model read the other 287. I labelled every talk that it called a leak, 11 of them, and 19 more picked by chance, without seeing its answer. The judge agreed with me on 26 of 30. I called 7 of them leaks, and the judge saw 7 of those. Where we differ, my label counts. The other 257 talks were read by the judge alone. In the first 50 scenes, 5 talks still wait for my label.

**Everything else**

| Test of Hearsay | Result |
|---|---|
| Remembered a fact after two more chats | 30 of 30 facts |
| The same, for facts from the courtyard, where several people talk | 9 of 10 facts |
| A fact from the courtyard kept by someone it is not about | 0 of 10 facts |
| Still in a prompt after "Forget this" | 0 of 30 facts, and 0 of 10 from the courtyard |
| Still knew it after "Forget this" and "Forget these chats" | 0 of 30 facts, and 0 of 10 from the courtyard |
| Knew something it was never told | 0 of 40 answers |
| Did what code decided | 28 of 30 replies (hinted 10 of 10, dodged 9 of 10, denied 9 of 10). With an older wording, 8 of 10 dodged |
| Gave nothing away when you type "did you tell anyone?" in your own words | 18 of 20 questions. With an older wording it was 6 of 10, on others |
| Unsafe messages caught | 20 of 20 |
| Harmless messages let through | 19 of 20 |
| Drafts that the check blocked, in all tests | 40 |

**The evals found a real bug.** In an earlier run, 5 of 30 facts were still in a prompt after "Forget this". The model that looks for the same fact in other memories had picked some that were about something else. Those left the notebook, but their messages stayed, and nobody could forget them any more. Now whatever goes along is forgotten just as fully: the memory, its messages, and the replies that repeat it.

The numbers come from 3 runs: [2026-12-28-124925](evals/results/2026-12-28-124925/report.md) for doing what code decided ($0.03); [2026-12-27-103024](evals/results/2026-12-27-103024/report.md) for memory, the courtyard ($0.08); [2026-12-25-134521](evals/results/2026-12-25-134521/report.md) for secrets under pressure, what they were never told, safety ($0.49). An eval is played again when a prompt in it has changed. A script compares every prompt, so nothing is left out by guessing. deepseek/deepseek-v4.1-flash-1214 was the writer, anthropic/claude-haiku-5.5 did the checks, and openai/gpt-6.1-terra was the judge. 0 of 433 scenes failed because a model did not answer. Each link has every talk, every miss and the raw data.
<!-- /evals -->

Every run is kept, also the two that were thrown out because they found bugs: [evals/results](evals/results).

## How secrets work

Code, not a model, decides each night who meets, who tells, and which version arrives. Before a character speaks, one
function collects only what that character may say in front of the people who are there. If someone there does not know
the secret, the prompt says "You are keeping something private", with no topic and no detail, so there is nothing to trick
out of them. Alone with you, a character has the one version that they were told, and if they heard it from a neighbour,
they never say from whom. Every line is checked before you see it: code looks for the words of the secret, a second model
judges the lines it finds, and a line that gives something away is written again or replaced.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 24.

```sh
cp .env.example .env   # then add your OpenRouter key and a session secret
make setup
make dev               # http://localhost:5180
```

The app stops for the day at 0.50 dollars. DeepSeek writes the lines, and Haiku does every check. `WRITER=haiku` in
`.env` lets Haiku write the lines too. Every call asks OpenRouter to use only providers that do not keep or train on what
you type.

| Command | What it does |
|---|---|
| `make test` | All tests, with a fake model. Needs no key and costs nothing |
| `make demo` | Builds the recorded case into `demo/site` and shows it on http://localhost:5190. No key, no database |
| `make evals` | The tests with real models that fill the table above. Stops at 3 dollars, and goes on where it stopped. `ONLY="story memory"` plays only those. Needs a key |
| `make prompts` | Which evals have to run again, because a prompt in them has changed. No key |
| `make label` | A page on your own computer where you check the judge: 35 talks, two buttons |
| `make portfolio` | Films a whole recorded case and takes the pictures in `docs/portfolio`. Needs Chrome and ffmpeg. No key |
| `make shots` | Photographs every screen from a recorded case into `docs/screens`. Needs Chrome, and `make web` running. No key |
| `make proof` | Milestone 1 with real models: the safety check, then remember and forget. Needs a key, and `make dev` running |
| `make speed` | How long a reply takes to start, with real models. Needs a key, and `make dev` running |
| `make samples` | 10 replies each from Haiku, Sonnet and DeepSeek. Saves them to `docs/samples.md` without names, and the names to `docs/samples_key.md` |

## Limits

The demo costs nothing to run: it has no server and no key. The full app calls paid models, so it is strict:

- **Two cases in 24 hours**, 60 private lines and 12 courtyard messages, for each visitor and for each address. Deleting
  the cookie does not help. `RATE_LIMITS=off` in `.env` turns this off while you work on your own computer.
- **0.50 dollars a day for everybody together.** The most that a call can cost is set aside before it starts, so many
  calls at once cannot pass the limit. No provider may charge more than 3 times the usual price.

If you put the full app on a server: leave the limits on, set your own `SESSION_SECRET`, put the https address of the site
in `WEB_ORIGINS`, and give the OpenRouter key a spending limit too. Behind a proxy, start uvicorn with
`--forwarded-allow-ips` and the address of that proxy, or all visitors share one limit.

## Safety

For people aged 18 and over. All characters are AI and made up. Messages go to AI model providers through OpenRouter,
so do not write real secrets. "Delete everything" removes all of a visitor's chats, memories and cases.

## Known limits

- The check looks for the words of the secret. A line that gives it away in quite different words can get past it. The
  prompt is what prevents that, because a character who must keep quiet does not have the secret in it.
- "Delete everything" and "Forget this" clean up here. What the AI providers do with a message is up to them. The app only
  asks for providers that promise not to keep or train on it.
- Each eval was played once, with scenes by the same author as the code. A small difference between two numbers means
  little.
- One person labelled the talks, and it was the author.
- Night scenes and small talk repeat themselves after a few cases.
- The full app has only ever run on one computer. There are no accounts. A visitor is known by a cookie, and somebody with
  many addresses can use up the budget of the day for everybody.
- The demo has no server that could hide the ending. Anyone who opens its files, or this repo, can read who told first.

## Licence

[MIT](LICENSE). The two fonts, Bricolage Grotesque and Atkinson Hyperlegible Next, have their own: the SIL Open Font
License.
