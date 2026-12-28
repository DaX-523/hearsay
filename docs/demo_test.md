# AI tests of the demo, 25 and 27 December 2026

**AIs did these tests, not people.** Each time a fresh agent, which had not seen the code or the spec, got only the page: at
1440 px with a mouse and with the keyboard only, at 390 px by touch, and with reduced motion.

## First test: it lost, and it was our fault

The first agent read everything, reasoned with care, and accused Bram. June had told first. Its reason was a line that I had
recorded: I had typed "Have you told anyone?" to Bram, and he said "that's not something I'll be getting into". Everyone
refuses a typed question, whether they told or not. The agent could not know that, and the game says that a dodge is what
a teller does.

So the case was recorded again without a typed question, and the app now says on the home screen that a typed question
gets no answer from anyone.

| What else it found | What changed |
|---|---|
| "Nobody has anything new to say" stood beside windows with "New lines to read" | It now says that nobody has a new hint, and that there is more to read |
| Two quick presses on "Skip to the end" started the film again | The second half of a double press is ignored. The button is now called "Watch the nights again" |
| The last picture said "Night 5" and "June told first". It was night 2 | "June told first, on night 2." In the app too |
| "Start this case again" in the middle threw the game away at once | It asks first |
| "How it works" came only after the end, and described another game | The rules are on the first screen, and on the home screen all the time |
| No way back at the bottom of a long talk | There is one now |
| The focus ring of the talk was almost invisible | It is drawn inside the frame. In the app too |
| Back in a flat while the night passed: the new lines were missing | They come with the morning |
| "Thinking…" before a recorded answer | The answer is there at once |
| "This case is over" did not say how it ended | It says whom you accused, and if you were right |

## Second test, with the new recording: solved

Another fresh agent played it blind on the phone first. It accused June after night 3, 92% sure, and was right. Its reasons:
Tansy had said "tap dancer", which only June was told, and June dodged the one question. It called the case fair, and a
little too easy. Then it lost a game on purpose, and finished one with the keyboard only.

| What it found | What changed |
|---|---|
| After you read a hint, the page said that nobody had one | "You have heard Tansy. Nobody else has anything new to say about the secret this morning." In the app too |
| Nothing said that the first teller must be one of the three you told, until the accusation | It is beside the "Accuse someone" button now. In the app too |

## Third test, 27 December: a new case under the new rule, solved

On 27 December the rule for changed details changed: a detail now changes only into a version that you gave to nobody. The
old recording could not happen any more, so there is a new case. Another fresh agent played it blind, on the phone first.

It accused Tansy after night 5 and was right, but it was only about 65% sure (Arno 25%, Odile 10%). Its reasons:

- Bram's hint said "yodeller", a version given to nobody. So it pointed at no one, which is what the new rule is for.
- June's hint after night 4 said "sword swallower", which only Tansy was told. So Tansy had told someone by then. It does
  not prove that she was the first.
- It spent the one question on Arno. He said no, and he may lie.

It called the case "mostly fair, but the final step is a guess". Asking Tansy settles the case at once, because she dodges.
Asking anyone else tells you little. In later games it also lost on purpose, and played with the keyboard only and with
reduced motion. Nothing crashed or got lost.

| What it found | What changed |
|---|---|
| The rules did not say if more than one neighbour can tell. "The whole deduction depends on it" | They do now: more than one may tell, but on the first night that it happens only one does. In the app too |
| The rules did not say how many nights there are | "There are 5 nights" |
| The rules did not say that one person can pass on two versions | They do now |
| "It unlocks at the first hint" really means after you have read it | "It unlocks when you have heard the first hint." In the app too |
| No reason on the other flats why you cannot ask yet | It had missed it: the locked button is there, with the reason under it. Checked at both sizes |
| With the keyboard, it took 10 presses to reach "Let the night pass", and the page had scrolled away from the news | It is the first thing you reach now, and the page stays at the top. In the app too |

Tansy's five recorded answers were asked again before this test, because the first ones sounded like a no. The wording of
that instruction was changed in the app first, and then the recording.

## Fourth test, 27 December: another case, 98% sure

"The final step is a guess" was not good enough for the first thing that people see. So there is another case, where the
first hint alone is enough for a careful player.

A fresh agent accused Odile on the morning after night 2. It was 98% sure, and right.

| Moment | Odile | Bram | Arno | Its reason |
|---|---|---|---|---|
| Before any hint | 12% | 55% | 33% | Bram "talks a lot" |
| After June's hint | 96% | 2% | 2% | "Accordion" was told only to Odile, and a detail changes "only into a version that you gave to nobody" |
| After asking Odile | 98% | 1% | 1% | She did not answer the question |

It called this a deduction, "fair for a first visit, but easy if you read the rules". The neighbours' descriptions point
away from Odile, and it liked that. On the phone it found nothing cut off and no errors.

**Not fully blind:** it had seen that the goal was 85%, and that an earlier ending was called a guess. It did not know the
answer or any clue.

**What was asked again:** 25 answers to the one question are in the recording. Three of them were unclear, two of Odile's
and one of Arno's, and were asked again after the last night. One more of Odile's was asked again twice after night 3. "The
hall piano doesn't talk, and neither do I" sounds like a no, and she is the one who told. The opening was also recorded
twice, because Tansy had put flat 2B below Odile's and not beside it. No line was changed by hand.

## Changed after the fourth test

No agent has played the demo since these changes. A script has, at both sizes.

- **The answer to your one question** is now kept under "What you've heard", and on a phone in the notebook. The fourth
  agent had put this first.
- **The changed word** is marked under "What you've heard" too, as it is under "You told".
- **The first screen** has three short lines. All six rules are under "How it works", there and on the home screen.
- **The footer and the end screen** say who built it and how it works.

## Left as it is

- **If you accuse early, the ending stops at that night,** and nothing says that the recording has more.
- **You can spend the question on somebody you told nothing.** The box says that you told them nothing, but not that it is a
  waste.
- **Slips of the model in this case:** June talks to Bram in the courtyard when he is not there. Odile says that 2B told
  her "as though the whole building should know", and you had asked her to keep it quiet. She counts four floors in a house
  with three. A recording is not corrected by hand.
- **On a phone the film of the reveal** has no pause, only "Skip to the end".
- **"Are you 18 or over?"** surprised both. "No" is a dead end, but a reload asks again. The app does the same.
- **A lie sounds like the truth.** Only a dodge helps, so asking Bram tells you little. That is the rule.
- **The ending is short.** It does not explain which clue you missed.
- **Keyboard:** "Back to the building" starts at the top of the page, not at the window you came from.
- **Phone:** the curtains make the talk narrow, and the accusation needs some scrolling.
