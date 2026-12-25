# Hearsay

A building full of AI characters who gossip. Tell a few of them a secret, let some nights pass, and work out who told
first.

**Status:** milestone 2 of 7. You can play a full case on a plain page: tell a secret, let 5 nights pass, talk to people
alone or in the courtyard, accuse someone, and read what really happened. The real screens come next.
The full plan is in [hearsay-spec.md](hearsay-spec.md), and [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) explains the
code.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 24.

```sh
cp .env.example .env   # then add your OpenRouter key and a session secret
make setup
make dev               # http://localhost:5180
```

The app uses the models from the spec and stops for the day at 0.50 dollars. `MODEL_SET=free` in `.env` lets a free
model write the lines, only for trying things out. Haiku still does every check. No number in this file ever comes from
that mode. The free provider may keep and train on what you type, so write made-up text only.

| Command | What it does |
|---|---|
| `make test` | All tests, with a fake model. Needs no key and costs nothing |
| `make proof` | Milestone 1 with real models: the safety check, then remember and forget. Needs a key, and `make dev` running |
| `make speed` | How long a reply takes to start, with real models. Needs a key, and `make dev` running |
| `make samples` | 10 replies each from Haiku, Sonnet and DeepSeek. Saves them to `docs/samples.md` without names, and the names to `docs/samples_key.md` |

## Safety

For people aged 18 and over. All characters are AI and made up. Messages go to AI model providers through OpenRouter,
so do not write real secrets. "Delete everything" removes all of a visitor's chats, memories and cases.
