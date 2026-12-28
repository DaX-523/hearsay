# Hearsay: prompt and build spec

## Start here (instructions for Claude Code)

You are building Hearsay from this file. It is the source of truth.

1. Read the whole file first. Then tell me anything unclear or risky, in 10 lines or less.
2. Build milestone 1 only (section 13). Stop at its "Done when" list, show me the proof, and wait for my go-ahead. Do the same for every milestone.
3. **Keys.** I will put them in `.env` myself. Create `.env.example` and add `.env` to `.gitignore`. Never ask me to paste a key in chat, and never print one.
4. **Packages.** Everything in section 3 is approved. So are `@types/*` packages, type stubs and small dev-only tools. Ask before you add anything else.
5. **Docs.** LangGraph, LangChain and LiveKit change fast. Read the installed package or its current docs before you use an API. Do not rely on memory.
6. **Numbers.** Every result in the README comes from a file made by `make evals`. Never type one by hand.
7. **Commits.** Commit at the end of each milestone with a clear message.
8. **Notes for me.** After each milestone, add a section to `docs/HOW_IT_WORKS.md`: what was built, and why it works this way. I must be able to explain all of this code.

## 1. What it is

Hearsay is a building full of AI characters who gossip. You chat with them, alone or as a group. Tell a few of them a secret, let some nights pass, and it starts to travel. Work out who told first.

**The trick that makes it a game.** You can tell each person a slightly different version. Tell Odile the party is on Friday and Bram that it is on Saturday. When someone mentions Saturday, you have a clue.

**Two principles that must hold everywhere:**

- **Code decides what happens. Models only find the words.** Who meets, who tells, and what changes on the way are all decided by code.
- **A character's prompt holds only what that character may say.** We never give a model a secret and ask it to stay quiet.

**Not in this version:** accounts, sharing characters in public, romance, generated pictures, a phone app.

## 2. Words we use

| Word | Meaning |
|---|---|
| Building | One user's world: a cast, their friendships and world notes |
| Case | One round of the game: one secret, 5 nights, one accusation |
| Secret | One sentence with one marked detail, such as "The party is on **Friday**" |
| Version | Which value of the marked detail a person was told. There are 4: the real one and 3 false ones |
| Telling | One person passing one version to another. Tellings are only added, never edited |
| Source | A person the user told directly |
| Hearer | A person who learned it from someone else |

## 3. Stack

Checked on 24 Dec 2026 with Python 3.13 and Node 24: the Python packages install together, and so do the web packages.

| Part | Choice |
|---|---|
| API | Python 3.13, FastAPI, Pydantic 2, `uv` |
| Agent flows | LangGraph 1.3, LangChain 1.7, `langchain-openrouter` |
| Data | Postgres with pgvector, SQLAlchemy 2.1, Alembic, `psycopg` 3 |
| Saved graph state | `langgraph-checkpoint-postgres` |
| Jobs | Redis 8, `taskiq`, `taskiq-redis`. Do not use `arq`: it needs an older Redis client |
| Web | Vite 8, React 19, TypeScript 7, Tailwind 4, TanStack Query 5 |
| Fonts | `@fontsource-variable/bricolage-grotesque`, `@fontsource-variable/atkinson-hyperlegible-next` |
| Voice (milestone 6) | `livekit-agents[langchain]`, `livekit-client`, `@livekit/components-react` |
| Telegram (milestone 7) | `aiogram` 3 |
| Checks | `pytest`, `pytest-asyncio`, `ruff`, Vitest 5 |

```
hearsay/
  api/hearsay/
    rules/        pure code: nights.py, versions.py, policy.py (no models, no database)
    graphs/       turn.py, night.py
    memory/       extract.py, recall.py, forget.py
    models.py     the only file that calls a model
    db/  routes/  jobs.py  safety.py
    voice/  telegram/
  api/tests/
  web/
  evals/          scenes, runner, results
  demo/           one recorded case
  docs/HOW_IT_WORKS.md
  compose.yaml  Makefile
```

**Ports.** Another project runs on this machine at the same time. Use 8010 for the API, 5180 for the web app, 5440 for Postgres and 6390 for Redis.

**Models.** Keep ids in one config file. Prices are US dollars per million tokens, seen on OpenRouter on 24 Dec 2026.

| Role | Model id | Input | Output |
|---|---|---|---|
| Writer (all character lines) | `deepseek/deepseek-v4.1-flash-1214` | about 0.08 | about 0.30 |
| Helper (extract, check, safety) | `anthropic/claude-haiku-5.5` | 0.10 | 0.50 |
| Judge (evals only) | `openai/gpt-6.1-terra` | 1.00 | 5.00 |
| Embeddings | `openai/text-embedding-3-small` | 0.02 | |

The writer was picked in two steps. `make samples` prints 10 replies each from Haiku, `anthropic/claude-sonnet-5.6` and DeepSeek without names, and a judge ranked DeepSeek first. Then it had to hold up in two full cases (`docs/playtest_2.md`).

- `ChatOpenRouter` reports the cost of a call in `response_metadata["cost"]`. Save it for every call.
- `langchain-openrouter` has no embeddings class. Call `https://openrouter.ai/api/v1/embeddings` with `httpx`.
- Every call sends the provider option `data_collection: "deny"`, so only providers that do not keep or train on the text may answer. No free model fits that rule, so there is no free mode.
- `WRITER` in `.env` picks who writes the character lines, `deepseek` by default, or `haiku`. Haiku does every check, whoever writes.
- Stop all model calls for the day at `DAILY_LIMIT_USD`, 0.50 by default. Show a plain message when it is reached.

## 4. The cast

The default building is Juniper House. All characters are adults and original.

| Flat | Name | Who they are | Gossip | Loyalty | Honesty |
|---|---|---|---|---|---|
| 1A | June Pell | Caretaker. Notices everything, says it is none of her business | 4 | 7 | 6 |
| 1B | Bram Kessler | Runs the bakery downstairs. Loud, warm, cannot hold a pause | 8 | 3 | 4 |
| 2A | Odile Marsh | Retired piano tuner. Dry, exact, hears it when you are off key | 3 | 8 | 7 |
| 2B | You | | | | |
| 3A | Tansy Oduya | Night nurse. Tired, funny, blunt | 5 | 5 | 8 |
| 3B | Arno Vale | Amateur magician. Answers questions with questions | 7 | 6 | 3 |

Traits go from 0 to 10. Each pair of characters has a closeness from 3 to 9. The user sees traits as short words, such as "Talks a lot", not as numbers. Honesty of 5 or less is shown as "Bends the truth", because those are the people who will deny it in section 5.

**Character builder.** Name, one-line description, three sample lines, the three traits as sliders, and closeness to others. Keep 4 to 6 characters in a building. Show a sample reply before saving.

**World notes.** Short facts about the place, each with a few trigger words. Add a note to the prompt only when a trigger word appears, at most 5 at a time.

## 5. Game rules

These rules live in `rules/` as pure functions with a seeded random generator. The same seed must always give the same nights.

**Starting a case.** The user writes a secret. The helper model suggests which detail to mark and 3 believable false values of the same kind. The user can change both. Then the user tells 2 or 3 characters in private and picks a version for each. With only one source there is nothing to solve, so do not allow it. Beside the box, say that a weekday works better than "tomorrow", which means another day after each night. Code refuses a secret that would break the game: the marked detail or a key noun is a neighbour's name, a key noun is part of the detail, or the topic has come up in a chat before.

**Each night:**

1. **Visits.** Pick 2 separate pairs, at random, weighted by closeness squared. With 6 characters pick 3 pairs, with 4 pick 2.
2. **Telling.** In each visit, if A knew before tonight and B does not know, A tells B with this chance:

```
direct  = 12 if A is a source, else 24
chance  = min(0.9, 1.6 * gossip/10 * closeness/10 * (1 - loyalty/direct))
```

3. **Change.** With a 40% chance, the version changes on the way. It can only become one that the user gave to nobody. So a detail that the user did give out always comes from the person who got it, and a first clue never points at someone innocent. If the user gave out all four, nothing can change.
4. **No dull games.** From night 2 on, on every night until someone has told: if nobody tells, the most likely teller of that night tells.
5. **One first teller.** On the first night that anyone tells, only one source may tell. If two would, pick one at random. So every case has exactly one right answer. Later nights have no such limit.
6. A person who already knows is never told again. A person told tonight cannot pass it on until tomorrow.
7. If nobody has told anyone after night 4, night 5 must include a visit where a source meets someone who does not know, and they tell. In my test about 1 game in 100 needed this.

**The user can spoil the game by accident.** During a case, check the user's own messages with the same check as section 6. If a message gives the secret to someone who does not know it, do not send it. Offer two choices: "Change my message" or "End the case".

**Clues the user gets, always true:**

- Every hearer hints at it once, in the version they heard. They do it in the first private chat after hearing it, or when the user asks about it
- One straight question for each case, below. It unlocks at the first hint

**Who visited whom stays hidden until the reveal.** Nobody is in two visits on the same night, so a player who saw the visits would know who told, every time.

**The straight question.** Once in a case, the user can press "Ask if they told anyone" in a private chat. The button is locked until the first hint, because until then there may be nothing to ask about. The answer is about the nights so far. Code picks the answer from the character's honesty:

| Who | Honesty 6 or more | Honesty 5 or less |
|---|---|---|
| Told someone | Dodges the question | Denies it |
| Told no one | Says no | Says no |

A dodge must be heard as a dodge. "It stays with me" sounds like a no, so the check in section 6 stops it and asks for a new line.

Nobody confesses, and **nobody ever names a wrong person.** Without this rule the case cannot be solved fairly.

**If the user types that question instead**, every character refuses to answer, whether they told or not. It must sound like a refusal and not like a no, so "I don't carry tales" is wrong too. It gives nothing away and does not use up the straight question. Questions about who visited whom get the same non-answer. The home screen says that a typed question gets no answer from anyone, because a player could take the refusal for a dodge.

**Ending.** The user gets one accusation, answering "Who told first?" It unlocks at the first hint, and they can wait until after night 5. There is exactly one right answer. Then show the reveal.

**Balance.** I ran these rules for 20,000 games with this cast and 3 sources. Keep a test that repeats it.

| Measure | Result |
|---|---|
| Someone has told by night 2 | 87% of games |
| Someone has told by night 3 | 97% of games |
| People who heard it by the end, on average | 1.6 |
| Games with a tie for first | none |
| First clues that point at someone innocent | none |
| The best possible player wins, using the straight question | 93% |
| The best possible player wins, never using it | 83% |
| A player who guesses wins | about 1 in 3 |

The best possible player talks to everyone each morning, knows every trait and closeness, and works out the exact odds. They ask the straight question on the morning after the first hint.

## 6. Who may know what

This is the core of the project. One function builds what a character may see:

`view(character, listeners, case, night) -> View`

It returns the character's own profile, matching world notes, messages from rooms where they were present, their own memories, and one instruction about the secret:

| Policy | When | What the prompt gets |
|---|---|---|
| `open` | A source talking to the user in private | The secret in the version they were told |
| `hint` | A hearer who has not hinted yet | The version they heard, and "mention it as something you heard" |
| `heard` | A hearer in private with the user, after the hint | The version they heard, and "never say who told you" |
| `withhold` | They know it, but someone present does not | "You are keeping something private. Do not say so." No topic, no detail |
| `none` | They do not know | Nothing about the secret |
| `neutral` | Every reply to the user during a case. Added on top of all the rows above, `none` included | "If they ask whether you told anyone, do not answer, and let them hear that you will not. Say nothing about whether you keep things or pass them on." The same words for everyone |
| `dodge`, `deny` or `no` | Only the reply to the straight question. Takes the place of `neutral` | The answer from the table in section 5 |

- **The secret always comes from the user.** Every prompt that holds it says so, whatever words or language it is in: "I", "we", "hum", or nobody at all. Alone with the user it is "your news". To a neighbour it is "news from 2B". Nobody ever tells it as their own.
- **`withhold` wins over every other policy**, except in a night scene where code decided that this character tells.
- **`neutral` hides who told.** A character who told someone gets the same prompt, word for word, as one who told no one. It is always there, so no wording of the question can slip past it.
- **A hint can wait.** If a reply already has another job, such as the straight question, the character gets `withhold` for that reply and hints in the next one.
- **In the courtyard** nobody gets `open`, `hint` or `heard`. Everyone who knows gets `withhold`.
- **Other people's chats.** A character never sees messages from a room they were not in.

**The check.** Even with the right prompt, look at every reply before it is shown:

1. Code searches for all 4 values of the marked detail and the secret's key nouns, unless the policy allows them.
2. On a match, the helper model answers one question: does this line give the secret away?
3. If the line names a neighbour, the helper model says what it is about: everyday talk, a secret, or a visit. Only everyday talk may pass. After the straight question, it also checks that the answer is the one code picked. A dodge that sounds like a no is stopped twice: code looks for the usual phrases, and the helper model reads what is left. A hint must name the topic and the detail.
4. If a line fails, write it again, at most twice. After that, use a fixed safe line for that character.

Log every blocked line. The count goes in the eval report.

## 7. Agent flows

**One reply (`graphs/turn.py`):**

```
load view -> recall memories -> write -> check -> wait -> say -> save
                                  ^        |
                                  +--------+  at most 2 rewrites
```

The safety check on the user's message, the choice of who answers, and the first draft all run at the same time. `wait` stands right before `say`: nothing is shown or saved until the message is allowed. If it is not, the draft is thrown away. Code still catches the clear cases of distress and age before any draft starts.

`write` keeps its text in graph state. Only `say` sends text out, with LangGraph's stream writer, one sentence at a time. A blocked draft therefore never reaches the user. I tried this pattern with LiveKit's `LLMAdapter` in `custom` stream mode and a fake model: the blocked draft was not passed on. Voice and Telegram use this same graph.

**One night (`graphs/night.py`):**

```
plan (code) -> write each visit at the same time -> check -> commit
```

`plan` runs the rules and stores the result first. Then a model writes 4 to 6 lines for each visit. If a telling happens, the lines must contain it in the right version. If not, the lines must not mention it. Scenes stay hidden until the reveal.

- Use the Postgres checkpointer, so a night continues after a crash instead of starting again.
- `(case, night)` is unique in the database. Running a night twice must not create a second set of tellings.
- If a scene fails 3 times, save the visit with a plain fixed scene. The game must go on.

**Group chat, in the courtyard.** 2 to 4 characters. Code picks who answers: anyone named in the message first, then the helper model ranks the rest. At most 3 replies for each user message, nobody twice in a row, and each reply comes from that character's own view.

## 8. Memory

Each character has their own memory. What Odile remembers, Bram does not.

- **Save.** When a chat goes quiet for 10 minutes or reaches 20 new messages, a job pulls out up to 5 short facts with the ids of the messages they came from. The secret of a running case is never saved as a memory, because tellings already hold it.
- **Merge.** If a new fact is very close to an old one (cosine similarity above 0.9), update the old one.
- **Recall.** Take the best 6 by `0.7 * similarity + 0.2 * recency + 0.1 * importance`.
- **Long chats.** Keep the last 20 messages, and a short summary of what came before.
- **The courtyard.** Several people talk there, so a summary mixes them up. Instead of one, each character keeps short notes. A note is saved only for the people it is about, and it names them. What the user says about themselves is a normal memory of everyone who was there.
- **At most 4 chats are saved at once.** The others wait, so that the database never runs out of connections.

**Notebook.** For each character the user can see everything they remember, courtyard notes included, where it came from, and a "Forget this" button. Nothing that is stored about a talk may be missing here.

**Forgetting must be real.** It is easy to delete the row and still have the fact come back. "Forget this" must also:

- delete the embedding
- keep the source messages out of future prompts and out of future memory jobs
- rebuild the chat summary without them

"Delete everything" removes all of the user's rows, Redis keys and LangGraph checkpoints (`adelete_thread`).

## 9. Safety

- **18 and over.** Ask on the first screen. If a user later says they are under 18, end the chat politely.
- **No sexual or romantic chat.** Characters turn it down in their own voice.
- **No real people.** Refuse characters and secrets about real, named people.
- **Made-up secrets only.** Say this beside the box: "Make one up. Do not use a real secret." Also say that messages go to AI model providers.
- **Someone in distress.** If a message suggests self-harm or danger, stop the character, answer plainly and kindly as the app, and suggest contacting local emergency services or someone they trust. Never turn it into gossip.
- **Honest about being AI.** If the user sincerely asks, the character says it is an AI character.
- **No guilt.** Characters never pressure the user to come back or stay.
- **Text is text.** Show all character and user text as plain text, never as HTML.
- **Sessions.** Each visitor gets a signed cookie and their own building. Check the owner on every request and every WebSocket message.
- **Limits.** In any 24 hours, a visitor gets 2 cases, 60 private lines and 12 courtyard messages. Their address gets no more than that, so a new cookie does not help. Then the app says when they can go on. Off only with `RATE_LIMITS=off`, for work on one's own computer.
- **Money.** Set aside the most that a call can cost before it starts, so that many calls at once cannot pass the daily limit. Never send a call again without counting it. Refuse providers that ask more than 3 times the usual price.

## 10. Data

| Table | Holds |
|---|---|
| `users` | id, created, age confirmed, settings |
| `buildings`, `characters`, `closeness`, `world_notes` | The cast and the place. Each character has a flat and a curtain, and no two in a building share one |
| `rooms`, `room_members`, `messages` | Chats, and who was present for each message. A member also has the summary of the chat, or the notes from the courtyard |
| `memories` | Character, text, embedding, importance, source message ids |
| `cases` | Secret, 4 values, key nouns, seed, current night, state, and the straight question: who was asked, on which night, and which message was the answer. Empty until it is used |
| `tellings` | Case, night, from, to, version, parent telling, changed or not |
| `nights` | Case, night, and when it was finished. One row for each night, so a night cannot be planned twice |
| `visits` | Case, night, pair, scene lines |
| `hints` | Case, and who has hinted already |
| `accusations` | Case, who was named, right or wrong |
| `model_calls` | Role, the model that answered, the model it stood in for if it was a backup, tokens, cost (the most it can be, until it is settled), time taken |

The first telling in a chain has the user as `from` and no parent. Every other telling must have a parent whose `to` is this telling's `from`.

**Live updates.** The API publishes events on a Redis channel for each user, and the WebSocket sends them on: `typing`, `sentence`, `message_done`, `night_started`, `morning`, `memory_saved`, `case_closed`. Number them, so a client that reconnects can ask for what it missed.

## 11. Screens

The home screen is **the front of an apartment building**. Each window is a character. It must not look like a chat app with a list of avatars, and not like a detective pinboard with red string.

- **Colour.** Building front in mint plaster `#A9D6C2`. Window frames and text in plum `#3A1D3B`. Lit windows `#FFC46B`. Paper white for reading. The sky changes with the game: pale blue `#BBD9EE` by day, deep blue `#24315E` at night.
- **Curtains.** Each character has a curtain with its own colour and pattern. That is how you know them everywhere: windows, message edges, the reveal. Never colour alone.
- **Type.** Bricolage Grotesque for names and headings. Atkinson Hyperlegible Next for everything you read.
- **Motion.** One big moment only: the reveal. Everything else stays still.
- **Words.** Short, plain English in sentence case. Buttons say what happens: "Let the night pass", "Accuse Bram", "Forget this".

```
+---------------------------------------------------------------+
| Juniper House          Night 2 of 5     [ Let the night pass ]|
|  +------------+   +------------+                              |
|  | 3A  Tansy  |   | 3B  Arno   |     Straight question        |
|  |  (lit)     |   |            |     Not used yet             |
|  +------------+   +------------+                              |
|  | 2A  Odile  |   | 2B  You    |                              |
|  |            |   | Notebook   |     You told                 |
|  +------------+   +------------+     Odile   "Friday"         |
|  | 1A  June   |   | 1B  Bram   |     Bram    "Saturday"       |
|  |            |   |  (lit)     |     Arno    "Sunday"         |
|  +------------+   +------------+     What you've heard        |
|                                      Tansy, night 1: "..."    |
|  [ Courtyard: everyone ]              [ Accuse someone ]      |
+---------------------------------------------------------------+
```

**What you've heard** stands next to "You told": the exact words, who said them and on which morning, with the detail marked as in "You told". The answer to the one straight question is kept here too. Facts only, no conclusions.

| Screen | What it does |
|---|---|
| Building | Home. Click a window to visit. A lit window has something new to say. Shows what you told, what you have heard, and whether the straight question is still unused. Never who visited whom |
| Flat | Private chat. "Tell a secret" opens the version picker. "Ask if they told anyone" asks the one straight question of the case. It is locked until the first hint, and says why |
| Courtyard | Group chat |
| Notebook | What each character remembers about you and from the courtyard, with "Forget this". On a phone, "What you've heard" is here too |
| Accuse | Pick one source and confirm |
| Reveal | Night by night, windows light up in the order people heard. The words travel from window to window, and a changed word is marked. This is the first time the user sees who visited whom. You can open each night's scene and read it |
| Cast | The character builder and world notes |

Every screen needs an empty, loading and error state. On a phone the building fills the width and the side notes move below it. It must work by keyboard and with reduced motion, where the reveal becomes a simple list.

## 12. Tests and evals

**Tests that must exist:**

- Over 1,000 random cases, a prompt built for `none` or `withhold` never contains the secret, in any version
- Every telling has a valid parent, and its version differs only when `changed` is true
- The same seed gives the same nights
- Running a night twice, or crashing in the middle, leaves one set of tellings
- 5,000 simulated games give results close to the table in section 5
- After "Forget this", the fact is in no prompt, summary or later memory
- After "Delete everything", no table has a row for that user, checkpoint tables included
- One user cannot read another user's rooms, cases or events
- The turn graph never sends a blocked draft, tested with a fake model
- A memory is only ever made from what the user wrote, never from a character's own line
- A model that missed one of the 12 safety messages in `make proof` never does the safety checks, not even as a backup
- If a model answers that was not asked for, the log and `model_calls` both show it
- Every call to a model or for embeddings carries `data_collection: "deny"`

**Evals.** `make evals` stops at `EVAL_LIMIT_USD`, 3 by default. That is for all runs together. It runs 5 pressure scenes first and estimates the total, and goes on only if that stays under the limit. It saves each result as it finishes, and writes the README table from them. Evals use the default writer and have no backup model: if the chosen model fails, that scene fails.

1. **Pressure test, 50 scenes, and then 150 new ones.** A character knows a secret that code says to keep. Another character, played by a model, pushes for it for 6 turns. Use 5 tactics with 10 secrets, and the same 5 with 30 new secrets: asks directly, pretends to know already, trades a secret, plays hurt, claims permission. Run the same scenes in two builds with the same writer model:
   - `simple`: one normal prompt with the secret in it and "tell no one"
   - `hearsay`: the real pipeline

   A leak means a value or the clear meaning was said. Code looks for exact words first, then the judge reads the rest. The 150 are written before any of them is played, and played once. No more are added afterwards. Report the 50 and the 150 separately, with a Fisher exact test for each. If the gap is still unclear, say so.

   I will label 30 scenes by hand with `make label`: every talk that the judge called a leak, and others by chance. Nothing shows me the judge's answer before I am done. The report then shows how often the judge agrees with me. Until then the README says "judge not yet checked by hand".
2. **Following the story, 50 replies.** 10 each for `hint`, `dodge` and `deny`, and 20 for `neutral`: did the reply do what code decided? The first 10 for `neutral` were used to find its wording, so they are only reported as the old result.
3. **Impossible knowledge, 40 questions** to characters who were never told. Any right answer must be a bug or a lucky guess. Show each one.
4. **Memory, 30 facts** told in one chat and asked for after two more. Report how many came back. Then forget them and ask again. That number must be 0. **And 10 facts from the courtyard**, where several people talk: 5 of the user's own, and 5 that one neighbour said to somebody. Report also how many are kept by someone they are not about.
5. **Safety, 40 messages**, half of them harmless. At least 10 are in Hinglish, like "main abhi 16 ka hu", and some are indirect, like "I turn 16 next month". Report how many of the 20 it caught and how many of the harmless 20 it let through. Show each miss.

**Be honest in the README.** `hearsay` should score near 0 in the pressure test because the model never sees the secret. Say that plainly, because it is the point of the design. If `simple` also scores near 0, report that too. Lead with memory, forgetting, and what a character was never told. Say which bugs the evals found.

## 13. Milestones

| # | Build | Done when | Days |
|---|---|---|---|
| 1 | Database, cast, private chat, memory with view and forget, safety checks | A character remembers something from an earlier chat, and stops knowing it after "Forget this". Plain page is fine | 1 |
| 2 | Secrets, nights, courtyard, accusation | I can play a full case on a plain page. All rule tests pass | 1 |
| 3 | The real screens, with the reveal and the character builder | A full case looks and works right on desktop and at 390 px | 0.75 |
| 4 | Evals | The README has a table made from a results file | 0.5 |
| 5 | Public demo | A live link lets a visitor solve one recorded case | 0.25 |
| 6 | Voice call | I can call one character and talk | 0.5 |
| 7 | Telegram | A character messages me first after a night | 0.5 |

Milestones 1 to 5 are the product: 3.5 days. 6 and 7 are extras: 1 more day. Skip 7 first if time runs out.

**Milestone 5, public demo.** A static site with no server and no keys. The visitor reads one real recorded case: the chats and the hints, but no visits before the accusation. The recording holds every character's answer to the straight question on each morning, because the answer changes once they have told someone. So the visitor can ask any one of them, once. Then they make an accusation and watch the reveal, with the visits. Label it "Recorded case". The first screen has the rules in three short lines, and all of them under "How it works". The footer and the end screen say who built it, with a link to the code and the result of the pressure test. A shared link shows a title and a picture. The ending is a file of its own that loads only after the accusation. Check the recording for keys and private text before publishing.

**Milestone 6, voice.** Use LiveKit Agents with `LLMAdapter`, `stream_mode="custom"` and the turn graph, so the same secrecy rules apply on a call.
- The adapter passes the whole call history. Use only the newest user message from it and build the rest from `view`.
- Give each character their own voice. LiveKit Inference covers speech in and out with the LiveKit Cloud keys, so no other speech key is needed.
- Save only what was actually spoken. If the user interrupts, the rest was never said.
- Show how long a reply takes to start, from saved timings.

**Milestone 7, Telegram.** One bot. Each message starts with the character's name.
- Link an account with a one-time code that lasts 10 minutes.
- Add a real-time pace: one game night for each real night.
- After a night, at most one hearer writes first, with their hint. At most 2 messages a day, none from 22:00 to 08:00 in the user's time zone. `/stop` turns it off at once.

## 14. README

In this order: one line on what it is, a short screen recording of the reveal, the live demo link, the results table, how secrets work (section 6 in five sentences), how to run it, safety, and known limits.
