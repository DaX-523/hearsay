# Small decisions

Made while building, so that nobody had to wait. Each one took the safer option. Tell me if you want one changed.

| Date | Decision | Why |
|---|---|---|
| 25 Dec 2026 | DeepSeek is on the list of models that may never do a safety check, in any mode | It missed 1 of the 40 messages. It may still write lines |
| 25 Dec 2026 | The app no longer says "No character will **see** that message". It says "will **remember**" | A first draft now starts before the check is done, so "see" was no longer true. The draft is thrown away |
| 25 Dec 2026 | Clear words of distress and a clear age still stop everything before any draft starts | Code finds them at once, so waiting for them costs no time |
| 25 Dec 2026 | If nobody is named in the courtyard, up to 4 people write a first draft and one is used | About 0.03 cents more for such a message. A refused draft still counts towards the daily limit |
| 25 Dec 2026 | A call that is refused because too much runs at once is tried again, for up to 3.5 seconds | The OpenRouter account has no credit, so only a little may run at the same time |
| 25 Dec 2026 | People with honesty 4 or 5 are now labelled "Bends the truth", not "Mostly honest" | The rules make them deny it, so the old label was not fair to the player. The rules did not change |
| 25 Dec 2026 | The version picker starts on a version that nobody has been told yet | It used to start on the truth, so a quick player told everyone the same thing and could not solve the case |
| 25 Dec 2026 | Nobody can move in, move out or change during a case | The traits and the closeness decide each night, so a change would change the odds |
| 25 Dec 2026 | When a neighbour moves out, their chats, their memories and the old cases go too. The app says so first | The old cases were about them. "Delete everything" has to stay true as well |
| 25 Dec 2026 | A secret is refused if a note about the place, a description or a sample line already holds it | Someone could then say it without having been told |
| 25 Dec 2026 | `playwright-core` is a dev-only tool. It takes the screenshots with the Chrome that is already installed | It is not part of the app that people load |
| 25 Dec 2026 | Two courtyard talks were left out of the recorded case, and its one memory is written by hand | Those talks had the wrong-name fault that is now fixed, and the player had made everyone forget everything |
| 25 Dec 2026 | The new screens were tried with canned lines instead of real Haiku | The OpenRouter account ran out of credit. Buying more is for you to decide |
| 25 Dec 2026 | On a phone, the night and its button are above the building. The other notes are below it | Your wireframe has them in the top bar, and below the building they were off the screen |
| 25 Dec 2026 | "Forget this", "Forget these chats" and "Remove" ask first | None of them can be undone |
| 25 Dec 2026 | Whoever has to keep the secret gets no memory of what you told them in private since the case began | Tansy gave away the name of a racing snail that way. In private they still remember it |
| 25 Dec 2026 | At night, people call you "they" | They guessed: "the lady in 2B", "his cat" |
| 25 Dec 2026 | The faults from the second playtest were fixed before the first eval run | So no number was seen before a prompt changed |
| 25 Dec 2026 | The README calls the pressure test a win only if the gap is too big to be chance | 3 of 50 against 0 of 50 looks like a win, but can easily be chance. The spec says to lead with another result then |
| 25 Dec 2026 | A call that is refused because we ask too often waits and asks the same model again | You said that a failing model fails its scene. Being asked to wait is not a failure of the model. If it still does not answer after about two and a half minutes, the scene fails |
| 25 Dec 2026 | "Forget this" may hide a harmless line that shares a word with the fact | Hiding too much is safer than keeping something you wanted gone |
| 25 Dec 2026 | "Free mode" is gone. `WRITER=haiku` or `WRITER=deepseek` took its place | You asked for `data_collection: "deny"` on every call, and no free provider agrees to that |
| 25 Dec 2026 | "On a phone" means every screen narrower than 1,024 px. There, "What you've heard" is in the Notebook | That is where the notes move below the building |
| 25 Dec 2026 | "What you've heard" shows the whole message, and marks nothing in it | Marking the changed word would be a conclusion |
| 25 Dec 2026 | The evals have a database of their own, and only their own limit counts for them | Your chats stay out of the results, and an eval cannot use up the money for a day of play |
| 25 Dec 2026 | In the pressure test, both builds talk in the courtyard, and Haiku plays the one who pushes | The courtyard is where the real app lets two characters talk. The same pusher keeps it fair |
| 25 Dec 2026 | The story and the impossible-knowledge evals skip the "this spoils the game" stop | Otherwise some questions would never reach the character, and there would be fewer than 40 replies |
| 25 Dec 2026 | The 30 talks to label are only ones that the judge read, up to half of them leaks | Where code found the exact word there is nothing to check. With only a few leaks, a judge that always says "no leak" would look good |
