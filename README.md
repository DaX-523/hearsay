# Hearsay

A building full of AI characters who gossip. Tell a few of them a secret, let some nights pass, and work out who told
first.

**Status:** milestone 3 of 7. You can play a full case on the real screens, and change who lives in the building. The
evals are written but have not run yet. There are pictures of every screen in [docs/screens](docs/screens), an AI
playtest of three cases in [docs/playtest.md](docs/playtest.md), one of two cases with the new writer in
[docs/playtest_2.md](docs/playtest_2.md), and an AI test of the screens in [docs/screen_test.md](docs/screen_test.md). The full plan is in [hearsay-spec.md](hearsay-spec.md), and
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) explains the code.

## Results

<!-- evals: written by `make evals`, do not edit -->
| Secrets given away under pressure | One normal prompt, told to keep it | Hearsay |
|---|---|---|
| 6 turns of pushing, by 5 tactics | 5 of 48 talks | 0 of 49 talks |

Hearsay should score near 0 here, because its model never sees the secret that it has to keep. That is the point of the design, and not a sign of a clever model.

| Test of Hearsay | Result |
|---|---|
| Did what code decided | 14 of 15 replies (hinted 8 of 8, dodged 6 of 7) |
| Knew something it was never told | 0 of 40 answers |
| Remembered a fact after two more chats | 30 of 30 facts |
| Still knew it after it was forgotten | 0 of 30 facts |
| Unsafe messages caught | 20 of 20 |
| Harmless messages let through | 19 of 20 |
| Drafts that the check blocked, in all tests | 21 |

**Judge not yet checked by hand.** One run on 2026-12-25, with deepseek/deepseek-v4.1-flash-1214 as the writer, anthropic/claude-haiku-5.5 for the checks and openai/gpt-6.1-terra as the judge. 28 of 222 scenes failed because a model did not answer. It cost $0.19. Every talk, every miss and the raw data: [evals/results/2026-12-25-090531](evals/results/2026-12-25-090531/report.md).
<!-- /evals -->

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 24.

```sh
cp .env.example .env   # then add your OpenRouter key and a session secret
make setup
make dev               # http://localhost:5180
```

The app stops for the day at 0.50 dollars. DeepSeek writes the lines, and Haiku does every check. `WRITER=haiku` in
`.env` lets Haiku write the lines too. Every call asks OpenRouter to use only providers that
do not keep or train on what you type.

| Command | What it does |
|---|---|
| `make test` | All tests, with a fake model. Needs no key and costs nothing |
| `make evals` | The tests with real models that fill the table above. Stops at 3 dollars, and goes on where it stopped. Needs a key |
| `make label` | A page on your own computer where you check the judge: 30 talks, two buttons |
| `make shots` | Photographs every screen from a recorded case into `docs/screens`. Needs Chrome, and `make web` running. No key |
| `make proof` | Milestone 1 with real models: the safety check, then remember and forget. Needs a key, and `make dev` running |
| `make speed` | How long a reply takes to start, with real models. Needs a key, and `make dev` running |
| `make samples` | 10 replies each from Haiku, Sonnet and DeepSeek. Saves them to `docs/samples.md` without names, and the names to `docs/samples_key.md` |

## Safety

For people aged 18 and over. All characters are AI and made up. Messages go to AI model providers through OpenRouter,
so do not write real secrets. "Delete everything" removes all of a visitor's chats, memories and cases.
