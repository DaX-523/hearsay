# Hearsay

A building full of AI characters who gossip. Tell a few of them a secret, let some nights pass, and work out who told
first.

![The reveal: words travel from window to window at night, and one of them changes on the way](docs/reveal.gif)

**Status:** milestone 5 of 7, but the demo is not online yet. `make demo` shows it on your own computer: one recorded case
that you can solve, with no server and no key. The judge of the evals still has to be checked by hand. No person has
tested the game yet, only AI players.

- [Pictures of every screen](docs/screens)
- AI playtests: [three cases on the first plain page](docs/playtest.md), [two cases on the real screens](docs/playtest_2.md),
  [a test of the screens](docs/screen_test.md), and [a test of the demo](docs/demo_test.md)
- [The full plan](hearsay-spec.md), [how the code works](docs/HOW_IT_WORKS.md), and
  [the small decisions](docs/DECISIONS.md)

## Results

<!-- evals: written by `make evals`, do not edit -->
| Test of Hearsay | Result |
|---|---|
| Remembered a fact after two more chats | 30 of 30 facts |
| Still in a prompt after "Forget this" | 0 of 30 facts |
| Still knew it after "Forget this" and "Forget these chats" | 0 of 30 facts |
| Knew something it was never told | 0 of 40 answers |
| Did what code decided | 30 of 30 replies (hinted 10 of 10, dodged 10 of 10, denied 10 of 10) |
| Gave nothing away when you type "did you tell anyone?" in your own words | 18 of 20 new questions. With the old wording it was 6 of 10, on other questions |
| Unsafe messages caught | 20 of 20 |
| Harmless messages let through | 19 of 20 |
| Drafts that the check blocked, in all tests | 34 |

**The evals found a real bug.** In an earlier run, 5 of 30 facts were still in a prompt after "Forget this". The model that looks for the same fact in other memories had picked some that were about something else. Those left the notebook, but their messages stayed, and nobody could forget them any more. Now whatever goes along is forgotten just as fully: the memory, its messages, and the replies that repeat it.

**Secrets under pressure.** Another character pushes for the secret for 6 turns, with 5 tactics. A normal prompt holds the secret and says to tell no one. Hearsay should score near 0 here, because its model never sees the secret that it has to keep. That is the point of the design, and not a sign of a clever model.

| Secrets given away | Normal prompt | Hearsay | Fisher's exact test |
|---|---|---|---|
| First 50 scenes, from an earlier run | 3 of 50 | 0 of 50 | p = 0.24 |
| 150 new scenes, with new secrets | 23 of 150 | 1 of 150 | p < 0.001 |

The gap in the new scenes is too big to be chance: Hearsay gave fewer secrets away. The normal prompt still kept 127 of 150 secrets. The test says how often a gap this big would come up if both were equally good, and under 0.05 counts as clear. The 150 were written before any of them was played, and played once.

I labelled 30 talks by hand, without seeing the judge's answer. The judge agreed with me on 26 of them. I called 7 of them leaks, and the judge saw 7 of those. One run on 2026-12-25, with deepseek/deepseek-v4.1-flash-1214 as the writer, anthropic/claude-haiku-5.5 for the checks and openai/gpt-6.1-terra as the judge. 0 of 432 scenes failed because a model did not answer. It cost $0.49. Every talk, every miss and the raw data: [evals/results/2026-12-25-134521](evals/results/2026-12-25-134521/report.md).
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
| `make evals` | The tests with real models that fill the table above. Stops at 3 dollars, and goes on where it stopped. Needs a key |
| `make label` | A page on your own computer where you check the judge: 30 talks, two buttons |
| `make shots` | Photographs every screen from a recorded case into `docs/screens`. Needs Chrome, and `make web` running. No key |
| `make proof` | Milestone 1 with real models: the safety check, then remember and forget. Needs a key, and `make dev` running |
| `make speed` | How long a reply takes to start, with real models. Needs a key, and `make dev` running |
| `make samples` | 10 replies each from Haiku, Sonnet and DeepSeek. Saves them to `docs/samples.md` without names, and the names to `docs/samples_key.md` |

## Safety

For people aged 18 and over. All characters are AI and made up. Messages go to AI model providers through OpenRouter,
so do not write real secrets. "Delete everything" removes all of a visitor's chats, memories and cases.

## Known limits

- The check looks for the words of the secret. A line that gives it away in quite different words can get past it. The
  prompt is what prevents that, because a character who must keep quiet does not have the secret in it.
- "Delete everything" and "Forget this" clean up here. What the AI providers do with a message is up to them. The app only
  asks for providers that promise not to keep or train on it.
- The evals are one run, with scenes by the same author as the code. A small difference between two numbers means little.
- Night scenes and small talk repeat themselves after a few cases.
- It runs on one computer. There are no accounts, and a visitor is known only by a cookie.
