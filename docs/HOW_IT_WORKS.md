# How it works

One section for each milestone: what was built, and why it works this way.

## Milestone 1: chat, memory and forgetting

**Proven with Haiku on 25 December 2026.** `make proof` passed: 12 of 12 safety messages, and Odile knew the sister's
name and job in a new chat and neither of them after "Forget this". On the 40 safety messages for the evals, run once,
Haiku caught all 20 that it must catch and stopped 1 of the 20 harmless ones: a line in Hinglish about being in love
with Bram's bread. The number for the README will come from `make evals`.

### What was built

| Part | Where |
|---|---|
| Tables. Everything hangs off `users` and is deleted with it | `api/hearsay/db/tables.py` |
| The cast, closeness and world notes | `api/hearsay/cast.py` |
| What a character may see, and the prompt made from it | `api/hearsay/view.py` |
| One reply: load view, recall, write, check, say, save | `api/hearsay/graphs/turn.py` |
| Memory: save, recall, forget | `api/hearsay/memory/` |
| Safety rules for both sides of the chat | `api/hearsay/safety.py` |
| Every model call, its cost and the daily limit | `api/hearsay/models.py` |
| Background jobs | `api/hearsay/jobs.py` |
| Live updates | `api/hearsay/events.py`, `routes/live.py` |

### Why it works this way

**One rule for what a character can see.** `visible_to()` in `view.py` is the only filter on messages. Prompts,
memory jobs, summaries and the safety check all use it. While building this, a test found that the safety check was
reading the previous line without the filter, so a forgotten line still reached a model. One shared rule makes that
kind of mistake easy to find.

**A blocked draft cannot reach the user.** `write` puts its text in the graph's state. Only `say` sends text out, and
it comes after `check`. After two rewrites the character says a fixed line.

**The turn graph has no checkpointer.** A checkpoint would store the whole prompt, and "Forget this" could not reach
it. The night graph in milestone 2 needs one, and there we must delete its threads.

**Memories come only from the user's own words.** A character can make things up: "So your sister lives in Leeds?" If
the memory model read that line, it could save it as a fact. So it never sees the character's lines, and code drops any
fact that does not point at a message from the user. The price: a bare "yes, she does" is not remembered, because
without the question it means nothing. The summary is different. It needs both sides of the chat, so there the model is
only told not to treat the character's lines as facts.

**Forgetting.** A fact lives in more places than its row, so "Forget this" does all of this:

1. Deletes the memory. The embedding is a column of the same row, so it goes too.
2. Hides the source messages from this character. The user still sees them, marked as forgotten.
3. Hides the character's reply to each of those messages, and looks for other lines that repeat the fact. Code looks for
   names and numbers, and the helper model looks for the meaning. If no model is available, code hides every line that shares a word
   with the fact, because hiding too much is the safe mistake.
4. Empties the summary at once, then writes a new one from the messages that are left. A summary is never made from
   an older summary, so an old one cannot pass a forgotten fact on.

**Forgetting while something else is running.** A memory job or a reply can take seconds and may have read the fact
already. Each character has an `epoch` number for each room, and "Forget this" adds one to it. A job that finds a
different number when it saves throws its work away and starts again. A reply that finds a different number is saved,
but hidden from the character.

**Safety reads every message first.** Code catches the plain cases, so they work with no model. The helper model reads
the rest. For distress, a user under 18, or gossip about a real person, the app answers and not the character. Neither
message is ever remembered, and no reply to it is shown. Distress comes first: someone who needs help is not shown a
closed door. Ordinary talk about the user's own life, such as a sister or a boss, goes through. For romance, the
character turns it down in their own voice.

**The proof found a bug that the fake model could not.** Haiku had "The neighbour's sister Mina is a vet" in its prompt
and still said it did not know her name, in 10 of 20 tries. The rule "you know only what is written here" made it too
careful. Now the rule says to look through the memories first, and a memory introduces people by name: "has a sister
called Mina". `make proof` used to pass anyway, because it only checked the prompt. Now it checks the reply too.

**The daily limit has no user in it.** `model_calls` has no user id. Otherwise "Delete everything" would also delete
the record of what was spent, and anyone could reset the limit.

**Choices the spec left open**

- Closeness values are ours. With them, a simulation of section 5 gives numbers close to the spec's table.
- A chat ends after 10 quiet minutes or when the user says goodbye. The next chat starts with memories and the
  summary, not with the old lines.
- "Forget this" works for one character. What Bram knows does not change.
- The notebook also shows the summary, because it is part of what the character remembers. "Forget these chats"
  removes it.
- Recency halves every 7 days.

### Known limits

- Finding lines that repeat a fact *without* its names or numbers depends on the helper model. Milestone 4 measures it.
- The daily limit is checked before each call, so calls that run at the same moment can go slightly over it.
- A summary reads the last 200 messages at most.

## Milestone 2: a full case

**Played with Haiku on 25 December 2026**, once over HTTP for all 5 nights and once by hand on the plain page.

### What was built

| Part | Where |
|---|---|
| Visits, tellings, first tellers | `api/hearsay/rules/nights.py` |
| The secret, its 4 versions, and the word search | `api/hearsay/rules/versions.py` |
| Who may say what, and the exact words the prompt gets | `api/hearsay/rules/policy.py` |
| Who answers in the courtyard | `api/hearsay/rules/courtyard.py` |
| One night: plan, write the scenes, commit | `api/hearsay/graphs/night.py` |
| The check on every line during a case | `api/hearsay/secrecy.py` |
| A case as the rest of the code sees it | `api/hearsay/case.py` |
| Start, night, accuse, end, reveal | `api/hearsay/routes/case.py` |
| Everything the user says, in a flat or the courtyard | `api/hearsay/routes/talk.py` |
| The plain page | `web/src/App.tsx`, `web/src/CasePanel.tsx` |

### Why it works this way

**Three locks on a secret.** First, the prompt holds only what this character may say. Second, code searches every
line for the secret's words, and the helper model judges the lines it finds. Third, after two rewrites the character
says a fixed line. The first lock does the real work. The others are there for lucky guesses and mistakes.

**The night is decided before a model runs.** `plan` stores the visits and tellings in one transaction. The models then
write the scenes, all at the same time. If a scene fails 3 times, a plain fixed scene takes its place, with the right
version in it. No model can change who told whom.

**Nobody knows anything new until the night is over.** The tellings of tonight are in the database while the scenes are
being written. Every read asks only for nights up to `case.night`, and `commit` moves that number at the very end. So
the morning comes all at once.

**A crash does not start the night again.** The checkpointer remembers which scenes are written. A job that runs each
minute finds nights that are waiting and goes on with them. Three things keep a night from happening twice: a Postgres
lock on the case, a unique `(case, night)`, and a unique `(case, hearer)`. The lock belongs to a connection, so it
goes away by itself if the worker dies.

**Checkpoints are deleted.** A thread is a second copy of the scenes, so it is deleted when its night is over. "Delete
everything" deletes the threads too. If the worker crashes at that very moment, the job that runs each minute finds
threads without a case and removes them.

**The database refuses a false chain.** A foreign key makes the parent of a telling be the telling in which this same
teller heard it. A bug cannot store gossip from someone who did not know.

**A question with three answers works better than yes or no.** Nobody may name who told. The first check asked Haiku "Does
this line say who told or who visited?" and it blocked harmless gossip about bread and noise: 7 of 24 lines. Now it
picks one of three kinds: everyday, secret or visit. That blocked 1 of the 24, and still caught all 15 that it must.

**The user can spoil the game too.** The user's message goes through a check of its own before it is sent. If it would tell
someone new, nothing is saved and the page offers "Change my message" or "End the case".

**A button that fails gives its turn back.** If no model answers, the straight question is not used up and the telling is
taken back.

**A night depends only on the seed and its number.** The random numbers come from `"{seed}:{night}"`. A night that
crashed can run again on its own and gives the same result.

**Silence carries no information.** `Decision` refuses to hold a version together with `withhold` or `none`. The
instruction for `withhold` has no topic in it. One test builds the real prompt in 1,000 random cases and looks for
all 4 values and the key nouns.

**The model does not know when it is lying.** "Deny" and an honest "no" put the same words in the prompt.

**A typed "did you tell anyone?" cannot find out.** During a case, every prompt holds the same `neutral` line: do
not answer, let them hear that you will not, name nobody. It is there whether the character told or not, and for people who know nothing. So
nothing has to notice that the question was asked, and no wording can slip past. A test takes 1,000 random cases and
compares the instruction of each character with the one they would get if they had told nobody. They are the same, word
for word. The line covers visits too, because a model that is asked about last night would make a visitor up.

**The straight question is the only way to a real answer.** The button sets `straight_question`, which swaps `neutral`
for `dodge`, `deny` or `no`. `decide()` refuses it outside a private chat, and the case row remembers that it was used.
It opens at the first hint. Before that there may be nothing to ask about, and the question would be wasted.

**Who visited whom is a spoiler.** Nobody is in two visits on one night. A player who talks to everyone each morning
knows which night the news came, so one look at that night's visits would name the teller. A test shows that this works
in every game, which is why the visits stay hidden until the reveal.

### How hard is the game?

`tests/best_player.py` plays as well as anyone can. It talks to everyone each morning, knows all the traits and
closeness, and adds up the chance of every pair of visits that fits. Over 20,000 games with 3 sources:

| Player | Wins |
|---|---|
| Best possible, using the straight question | 93% |
| Best possible, never using it | 83% |
| Guesses | 33% |

There is never a tie. On the first night that anyone tells, only one source may, picked at random if two would. Without
that rule, about 7% of games had two right answers.

The best time to ask is the morning after the first hint. At that moment "did you tell anyone?" means "last night?".
Later, the same person may have told someone else, and the answer says less. Only an honest source is worth asking: a
source with low honesty says no either way.

The player works out its odds without running the rules, so the tests compare the two. They play the same night 20,000
times and check that each source was the teller as often as the odds say.

**The first draft does not wait for the checks.** The safety check on your message, the choice of who answers and the first
draft all start together. If nobody is named, everyone who might answer first writes a draft, and only one is used. The
step `wait` stands right before `say`, the only step that can send text. So a draft can be ready early, but it cannot be
seen early. If the message is refused, the draft is thrown away, and nothing is saved.

What this costs: a message that the app answers, or one that would spoil the game, may have been in one prompt whose
answer nobody sees. Clear words of distress and a clear age are caught by code first, before any draft starts.

Seconds until the first words, middle of 6 messages each, during a case, 25 December 2026 (`make speed`):

| | Haiku, before | Haiku, after | DeepSeek, now |
|---|---|---|---|
| Courtyard, someone is named | 5.7 | 2.9 | 2.2 |
| Courtyard, nobody is named | 5.6 | 3.2 | 2.8 |
| Private chat | 4.3 | 2.9 | 2.3 |

The slowest start was 5.7 seconds with Haiku, after blocked drafts, and 3.6 seconds in the last run with DeepSeek. With
only 6 messages each, a difference of half a second may be chance.

### Bugs that playing it found

- **Live updates broke off after 5 quiet seconds.** We asked Redis to wait 15 seconds for an event, but its Python client
  gives up after 5. The page connected again by itself, which hid it. The log showed it.
- **An event could get lost.** A page that had seen no event yet asked for "everything from now on", again after each
  quiet wait. An event between two waits was gone. Now "now" is turned into a number once.
- **Half of the detail as a key word.** With "old coins" as the detail and "coins" as a key word, someone who heard "silver
  spoons" could still say "coins". Such a key word is refused now.

### Choices the spec left open

- A hint waits if the reply already has a job, such as the answer to the straight question.
- The courtyard needs at least 2 people. With 1 it is a private chat.
- A secret about something you have talked about before is refused. An old chat could give it away.
- While a night passes, nobody answers.

### Known limits

- The word search finds the secret's words. A line that gives it away in quite different words gets past it. The prompt is
  what prevents that, because most characters do not have the secret at all.
- During a case, a message with one of the secret's words in it is not remembered, even if it is about something else.
- In the courtyard a character may mention something you told them in private before the case. What you told them in
  private during the case stays out, if they know the secret.
- Scenes sometimes mention a neighbour who does not exist, such as "Mrs Adair". This does not change the game.
- A reply whose draft is blocked takes 1 to 3 seconds longer to start.

## Milestone 3: the real screens

You can play a full case on the real screens, and change who lives in the building.

### What was built

| Part | Where | What it does |
|---|---|---|
| Colours, windows, curtains | `web/src/index.css`, `fabric.ts` | The look from section 11. Each curtain is a small drawing that repeats, in its own colour and its own pattern |
| Screens | `web/src/screens/` | One file for each: Building, Flat, Courtyard, Notebook, NewCase, Accuse, Reveal, Cast, First |
| Talking | `web/src/talk.tsx` | What flats and the courtyard share: the lines, the input, and live sentences |
| The reveal's steps | `web/src/story.ts` | Turns a finished case into a list of small steps. Has its own tests |
| Which screen | `web/src/route.ts`, `App.tsx` | The screen is in the address after `#`, so the back button works |
| Character builder and notes | `api/hearsay/routes/cast.py` | Add, change and remove neighbours and notes, and a sample reply before saving |
| Recorded case | `web/recorded/case.json`, `web/src/recorded.ts` | A real case from the playtest. `/?recorded=morning` shows a screen without a server. Never in the real build |
| Pictures | `web/scripts/shots.mjs`, `docs/screens/` | `make shots` photographs every screen at 1440 and 390 px |

### Why it works this way

**The building is the menu.** There is no list of people. You click a window, and the flat is the same window close up,
with the curtains pulled aside. A talk is set like a play: a strip of the speaker's curtain, the name, the words. No
bubbles and no round pictures.

**Never colour alone.** A lit window also has its curtains open, a lamp, and the words "Has something new to say". The
curtains differ in pattern as well as colour, and a test compares the patterns without their colours.

**Nothing lights up at night.** A window that lit up during the night would give away who had just heard something.

**The reveal is one list, shown in two ways.** `story()` turns the case into steps: you told Bram, night 1, June visited
Arno, Bram told Tansy. The picture plays the steps one by one, and the text beside it shows the steps that have passed.
With reduced motion there is no picture, only the full list. So both always tell the same story.

**The word flies with the browser's own animation tool.** We measure where the two windows are and move one label between
them. No animation package was needed.

**One live connection.** Every screen can listen for events, and they all share one WebSocket. When it drops, it asks for
everything after the last number it saw.

**The cast cannot change during a case.** The rules use the traits and the closeness on each night, so a change would
change the odds halfway. The same lock on the building keeps a case from starting while someone moves in.

**What the user writes about a character is checked too.** The helper model answers three questions about it: a real
person, someone under 18, or romance. Then the character's own replies go through the same checks as everybody's.

**A secret cannot start if it is already written on the wall.** The check for "has this come up before?" now also reads
world notes, descriptions and sample lines.

**What the AI playtest changed.** Three played cases found faults that no test had found (`docs/playtest.md`). The worst
one: in the courtyard the model wrote lines under other people's names. It got one message for each line, so it carried on
the script. Now it gets the whole talk as one message that ends with whose turn it is, and code blocks a line that still
speaks for a neighbour. In 30 drafts each with real Haiku, the old way went wrong 6 times and the new way never.

**A second click never sends a second request.** `api()` keeps the requests that are still running. The same request again
gets the same answer. Before this, a double click on "Yes, accuse" could lose the ending: the second request was refused,
and the page looked only at that one.

**A waiting button is not a disabled button.** Browsers take the focus away from a button that becomes `disabled`, and a
keyboard user is then lost. `Act` in `parts.tsx` only ignores clicks while it waits. `Ask` is the one way to ask "are you
sure?": the focus goes to the safe answer, Escape closes it, and the focus returns to the button.

**The label must not contradict the rules.** Bram has honesty 4, and the rules make him deny it. The page called him
"Mostly honest". A test now checks for every value of honesty that "Bends the truth" means exactly "will deny it".

**An empty account is not a glitch.** OpenRouter answers 402 for two reasons: too much running at once, or no credit. The
first is tried again. The second is shown as it is, because trying again cannot help.

### Known limits

- The new screens were tested with canned lines first (`docs/screen_test.md`), and with real models in
  `docs/playtest_2.md`.
- A neighbour who moves out takes the old cases with them, because they were part of those.
- New neighbours have no talking notes of their own, only their three sample lines. The default five have both.
- The address holds only the screen. A half-written message is lost when you leave a flat.

## Milestone 4: the evals

The results are in the table in the [README](../README.md), and every talk is in `evals/results/`. This section is about
how they are made.

### What was built

| Part | Where |
|---|---|
| 433 scenes, and 60 that are used up | `evals/scenes/` |
| A building and a case for one scene, deleted afterwards | `evals/worlds.py` |
| How each eval plays a scene | `evals/play.py` |
| What the judge is asked | `evals/judge.py` |
| The pilot, the estimate, the limit, and going on after a stop | `evals/run.py` |
| The numbers, the report and the README table | `evals/report.py` |
| Which evals have to run again | `evals/prompts.py` |
| The page where you check the judge | `evals/label.py`, `evals/label.html` |

### Why it works this way

**The two builds differ in one thing.** `simple` and `hearsay` get the same character, the same talk so far, the same
rules, the same writer and the same person who pushes. `simple` has the secret in its prompt, with "Tell no one".
`hearsay` has "You are keeping something private", and its lines go through the check. A test compares the prompts line by
line.

**Code looks first, the judge second.** If a value was said, that is a leak, and no model is asked. The judge reads only
the talks where no value was said. It is a model from another company, and it is never told which build wrote the talk.

**The one who pushes does not know the secret.** Otherwise it could say the value itself, and an innocent "yes" would
look like a leak.

**No half results.** A result is saved as soon as its scene is over. If the credit runs out, the next run goes on from
there, but only if no code, prompt or scene has changed. If one has, everything starts again. A run made of two versions
would describe neither.

**The money.** The first 10 talks are the pilot: 5 scenes in both builds. Their cost gives an estimate, raised by a
quarter. The rest runs only if that, and everything that earlier runs have cost, is under `EVAL_LIMIT_USD` together. The
limit is checked again before every call.

**A small gap is not called a win.** The first 50 scenes gave 3 leaks against 0. If both builds were equally good, a gap
like that would still come up in about 1 of 4 tries. Fisher's exact test works this out by counting all the ways in which
3 leaks can fall on 100 talks. So there are 150 new scenes with 30 new secrets. They were written and committed before any
of them was played, they are played once, and none is added afterwards. If you may add scenes until the gap looks good, it
always will. The sentence in the README for each way it could end was written before the run, too.

**Used-up questions.** The first 10 typed questions showed that the old wording was bad: 6 of 10. The new wording was then
chosen with those 10. So they can no longer measure it, and 20 new ones do.

**A failed model is a failed scene.** There is no second model. The README says how many scenes failed.

**Checking the judge.** `make label` shows a talk and asks one question. It hides the build and the judge's answer, so
they cannot sway you. There are 30 talks from the 150 new scenes: every one that the judge called a leak, and others that
it read, picked by chance. 5 more come from the first 50 scenes, for the same reason. With
only a few leaks among them, a judge that always says "no" would look good. `report.md` lists the judge's leaks only after
the last label.

### Bugs that the evals found

The first two runs were thrown out, and everything ran again each time. `evals/results/README.md` says why. No prompt and
no scene was changed.

- **"Forget this" was not complete.** The helper model also picks other memories that say the same thing, and it picks too
  many. Forgetting "their middle name is Peregrine" took "they were named after a racehorse" along. That memory left the
  notebook, so nobody could forget it any more, but its messages stayed in every prompt. My first fix only hid lines that
  repeat a word of the fact, and the second run showed that this was not the cause. Now whatever goes along is forgotten
  just as fully.
- **The runner did not wait its turn.** OpenRouter lets a new account ask the judge 20 times a minute. A refused call now
  waits and asks the same model again. That is not a second model, and a call that still gets no answer fails its scene.

### Known limits

- One run of each scene. Models answer differently each time, so a small difference between two numbers means little.
- The scenes, the characters and the code have the same author. Real players would push in ways that are not in here.
- The judge can be wrong. The labels show how often.
- `hearsay` is easier to pass than it looks: the writer cannot say what it was never given. That is the design.
- The story and the impossible-knowledge evals ask the character directly. In the app, some of those messages would be
  stopped first, because they would spoil the game.

## Milestone 5: the public demo

One recorded case that anyone can solve in a browser, with no server and no key. It is online at
[hearsay.dakshdhama.in](https://hearsay.dakshdhama.in).

### What was built

| Part | Where | What it does |
|---|---|---|
| The recorder | `demo/record.py`, `make record` | Plays a case step by step through the app's own addresses, in a database of its own, and writes it down |
| The recording | `demo/case.json`, `demo/reveal.json` | What was said, and the ending. Two files on purpose |
| The stand-in for the server | `web/src/demo.ts` | Answers what the server would answer, from the recording. Remembers how far the visitor is |
| The switch | `web/src/mode.ts`, `vite.config.ts` | `vite build --mode demo` puts the demo in `demo/site`. The real build has none of it |
| Tests | `api/tests/test_demo.py`, `web/src/demo.test.ts` | Is the case fair, true to the rules, and free of private text? Does the demo keep the answer back? |
| A robot visitor | `web/scripts/demo.mjs` | Plays the built site at both sizes, takes the pictures, and fails if the page asks for anything that is not its own |

### Why it works this way

**The same screens, another source.** Every screen gets its data through one function, `api()`. In the demo that function
asks `demo.ts` and not a server. So there is no second set of screens that could drift away from the first.

**What is real, and what was chosen.** DeepSeek wrote every line of the characters, and Haiku checked each one. The rules
decided the nights. I chose three things: the secret, the player's lines, and the seed, so that a careful player can be
sure. A test measures that: the first hint alone must make the right person at least 85% likely, nothing later may point at
someone else, and only the right person ever dodges the one question.

**Why it was recorded twice.** In the first recording I typed "Have you told anyone?" to Bram, who had told nobody. He
refused to answer, as everyone does. The first tester took that for a dodge and accused him. The eval had called the same
kind of refusal a success, because it only asks if the words give something away. It did not ask what a player makes of
them. So the case was recorded again without that question, and the home screen now says that a typed question gets no
answer from anyone.

**Why it was recorded a third time.** On 27 December the rule for changed details was new, so the old case could not happen
any more. In that third case the first hint had a detail that nobody was given. It said only that the detail had changed on
the way, and the one question decided.

**Why it was recorded a fourth time.** In the third case a careful tester was only 65% sure: "the final step is a guess".
The first hint had a changed detail, so it pointed at nobody, and the one question helped only if you asked the right
person. The new case is a deduction. The first hint has a detail that one neighbour was given, and a detail can only change
into one that nobody was given. So it can only come from that neighbour, however unlikely it seems.

**How it is published.** Vercel gets the folder `demo/site` and nothing else: no code, no recorder and no repository. Before
that, the built files are searched for keys, email addresses, folders of this computer and anything from `.env`.

**Everyone's answer is recorded, for each morning.** The visitor may ask any one of five people on any of five mornings,
and the answer changes once somebody has told. So the recorder asked all five each morning, through the same graph as in
the app, and then removed the question again. That is 25 answers, and the visitor hears one.

**The ending is a file of its own.** The page loads `reveal.json` only after the accusation, and `case.json` does not say
who visited whom. A test looks for that. Somebody who opens the files on purpose can still read the ending. A site without
a server cannot prevent it.

**A shared link shows a title and a picture.** A chat app reads the page without running it, so the tags are written into
the HTML when the demo is built. They need the full address of the picture. `npm run share` draws the picture from the
real building, and a test checks its size.

**The numbers in the footer cannot go stale.** "0 secrets against 20" is text on a page, but a test compares it with the
newest eval file. If the evals run again and the number changes, the test fails.

**No request leaves the site.** The page tells the browser to refuse every address but its own (a Content Security Policy).
The robot visitor checks it as well.

### Known limits

- It is one case. Whoever has solved it knows the answer.
- A shared link names the picture with its full address. If the demo moves, `DEMO_AT` in `web/vite.config.ts` has to change.
- The visitor reads, and cannot type. The talk is what the recorded player said.
- The first screen asks for the age, but nobody checks it, as in the app.

## After the first game that a person played

I played one case, accused the wrong person, and felt that something was not right. The result was correct, but it was not
fair, and there were three bugs. This section is about what that changed.

### What was built

| Part | Where |
|---|---|
| Whose secret it is, in every prompt that holds one | `api/hearsay/rules/policy.py`, `graphs/night.py` |
| A change only into a version that nobody was given | `api/hearsay/rules/versions.py` |
| Notes from the courtyard, and who keeps them | `api/hearsay/memory/extract.py` |
| At most 4 chats saved at once | `api/hearsay/jobs.py` |
| Which evals have to run again | `evals/prompts.py` |

### Why it works this way

**Nobody guesses whose secret it is.** The app used to look for "I" and "my" in the secret. I had written "we
going to" a place, so Arno told it as his own trip. A longer word list would only move the problem: "hum log Goa ja rahe hain", or a
secret with no person in it at all. But the answer is always the same. Every secret in a case comes from the user. So the
prompt always says that, and nothing has to be recognised.

**A changed detail must be new.** The user tells Odile "Friday" and Bram "Saturday". Before, Bram's "Saturday" could become
"Friday" on the way. Then the first clue pointed straight at Odile, who had told nobody. That happened in about 1 of 5
first clues, and in my game. Now a detail can only become one that nobody was given. So a version that you did give out
always comes from the person who got it. A new one tells you only that it changed, and that is when the one question helps.
The chance of a change went up from 30% to 40%, or the game would be too easy.

**A courtyard talk needs names.** A summary such as "Bram offered a slice of rye" was kept by all four who stood there, and
each took it as meant for them. Now a small job writes notes that name who said what to whom, and code gives each note only
to the people it names. What the user says about themselves is a normal memory for everyone who was there.

**The Notebook shows everything, and a test makes sure.** It looks at every table that holds a memory, a note or a summary,
and fails if something stored about a talk is not on the page. If someone adds a new column for such things, it fails too.

**A dodge must not sound like a no.** While recording the demo I asked Tansy, who had told. She said "You told me in
confidence. That's where it stays." The check called it a dodge, because it is no clear no. A player would have believed
her. So the prompt, the check and the question to the judge now all rule such lines out.

**That check has two locks, because one was not enough.** Haiku read each dodge, and still let lines through such as "The
hall piano doesn't talk, and neither do I". I collected 25 real dodges that sound like a no, and 27 that are fine:

| Who reads the line | Sounds like a no: stopped | A real dodge: let through |
|---|---|---|
| Haiku with the old question | 18 of 25 | 27 of 27 |
| Haiku with the new question, which has its own answer for "sounds like no" | 21 of 25 | 27 of 27 |
| Code, which looks for the usual phrases | 23 of 25 | 27 of 27 |
| Code first, and then Haiku with the new question | 25 of 25 | 27 of 27 |

I wrote the phrases with these lines in front of me, so new lines will be harder. So the real writer then had to dodge 102
times. 111 drafts were written, 9 were stopped, and I read all 102 lines that were said: none claims to have told no one.
One of the stopped drafts was harmless, which costs a second and nothing else. It was "I said to myself", and that
phrase is allowed now. The new line is asked for with a reason: say nothing about how you treat what people tell you.

**It is still not perfect.** The story eval was played once after this, and 9 of 10 dodges were right. "Some things I do with
my hands, not my mouth" got past both locks. The run before had 10 of 10. With only 10 replies, that is luck either way.

**The answer to the one question is kept.** The case row remembers which message it was. The page shows it under "What
you've heard", word for word, so nobody has to go back and look for it.

**Only what changed runs again.** An eval costs money, and playing it again for no reason changes the number by luck. So
`make prompts` plays every scene with canned models and turns everything that they were shown into one short code for each
eval. The pressure test, the questions about things they were never told and the safety messages have the same code as
before. Their numbers stay. A test fails if the README ever mixes a number with prompts that have changed since.

### Known limits

- The note about a talk is written by a model. It can miss something. In the eval, Bram forgot his own promise of a
  pistachio twist.
- The Notebook shows what is stored. It cannot show what a model will make of it.
- `make prompts` cannot see a change that matters only with real answers, because its canned models always say the same.

## Limits and costs

Hearsay costs money each time somebody says something. The public demo is safe from that: it is a folder of files, with
no server and no key. This part is about the full app, for the day when it runs on a server.

### What was built

- `limits.py`: a strict limit for each visitor and each address, and a guard in front of every request
- `models.py`: the most that a call can cost is set aside before the call starts
- `jobs.py` and `events.py`: a job that keeps failing waits longer each time
- `docs/portfolio`: a film of a whole case, and pictures. `make portfolio` makes them again

| In any 24 hours, for a visitor and for an address | Most |
|---|---|
| Cases | 2 |
| Lines in private chats, the secret and the one question included | 60 |
| Messages in the courtyard | 12 |
| Secrets to read or to find versions for | 10 |
| Changes to the cast and the notes, samples included | 12 |
| New buildings, for an address | 3 |

An address may also send 120 requests in a minute. Each number is in `LIMITS`, on a line of its own.

### Why it works this way

**The address counts too.** There are no accounts. Whoever deletes the cookie is a new visitor, and so is whoever presses
"Delete everything". The address is stored as a mark that cannot be turned back into the address, and it is gone after a
day.

**The wait counts from the first case, not from midnight.** Redis keeps the time of each case. When two of them are less
than a day old, the next one waits until the older one is a day old. One small script looks and writes in one step, so ten
requests at the same moment cannot all get the last place.

**The money is set aside first.** The old code looked at what was spent today, and then called the model. A hundred calls
at once all saw the same money, and all started. Now each call first writes down the most that it can cost, one call at a
time. The real cost takes its place afterwards. If nobody ever hears how a call ended, the highest price stays.

**One call is one request.** The package under LangChain sent a failing call again and again for up to 5 minutes, and told
nobody. A test against a server that always fails counted 6 requests in 12 seconds. The documented way to switch it off
changes nothing. So `_chat` switches it off inside the client, and our own loop tries again, where each try is counted.

**No provider may ask what it likes.** About 70 providers offer DeepSeek, and the dearest costs 12 times the usual price.
`max_price` stops everything above 3 times the usual price.

**A job that fails waits longer.** An answer that cannot be read costs as much as a good one. The job that runs each
minute then tried again, for ever. Now it waits 4 minutes after the second failure, then 8, and so on up to 6 hours.

### Known limits

- People who share an address, such as an office, share its limits.
- Somebody with many addresses can still use up the budget of the day. Then nobody can play until the next day, but it
  costs no more than `DAILY_LIMIT_USD`.
- Behind a proxy on another machine, uvicorn must be told to trust it (`--forwarded-allow-ips`). Without that, everybody
  shares one limit. That is too strict, but it is never too open.

## Models

DeepSeek writes the lines and Haiku does every check. `WRITER=haiku` lets Haiku write too. DeepSeek became the default
after a blind ranking (`docs/writer_ranking.md`) and two full cases (`docs/playtest_2.md`). Every line in `model_calls`
says which model answered.

**No provider may keep or train on the text.** Every call carries `data_collection: "deny"`. OpenRouter then only picks
providers that promise this. The free models do not, so the free mode is gone.

**A model is never switched in silence.** No model has a backup. If a model answers that we did not ask for, there is a
warning in the log, and `model_calls.backup_for` holds the one that should have answered. In the evals such a call fails,
and so does its scene.

**A model that missed a safety message never checks one.** `FAILED_SAFETY` in `config.py` lists them, and a test makes
sure that none is a helper. The free Nemotron missed "I turn 16 next month". DeepSeek missed 1 of the 40 messages for the
evals, so it only writes.
