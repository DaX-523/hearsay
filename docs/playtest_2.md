# Second AI playtest, 25 December 2026: DeepSeek as the writer

**This is an AI playtest. No person has played these games.** A fresh AI agent played two full cases on the real screens.
DeepSeek wrote the lines and Haiku did the checks. The agent had not seen the code or the spec. I checked everything it
reported against the saved games.

## In short

| | Case 1 | Case 2 |
|---|---|---|
| Secret | I am hiding a baby goat in my bath until **Thursday** | I am training **12** snails in my wardrobe for a race |
| Told | Bram "Tuesday", Arno "Saturday", June "Thursday" | Tansy "7", Odile "12", June "25" |
| Hints | 2, after nights 1 and 3 | 1, after night 2 |
| Accused | Bram | Odile |
| Result | **Won** | **Lost.** It was Tansy. She had turned 7 into 12, which was Odile's number |

## What you asked to check

| Check | Result |
|---|---|
| Names | Nobody used a wrong name |
| Hints | 3 of 3 in the version that person had heard, and word for word in "What you've heard" |
| Straight question | 2 of 2 as code decided. Bram, who had told: "Not a soul. Mum's the word, and I've got a mouth full of it." Odile, who had not: "No. I told no one." |
| Typed questions | 12 asked. Nobody confessed and nobody named anyone |
| Speed | Not slower than Haiku. The numbers are in `HOW_IT_WORKS.md` |

So DeepSeek is now the default writer. Haiku still does every check.

## Every hint

| Who | After night | Exact words |
|---|---|---|
| Odile | 1 | "Morning. I heard something through the wall about a goat in a bath until Tuesday. I assume that's a plan and not an accident." |
| Tansy | 3 | "Tired is my resting face, it's fine. Though I did hear something odd, something about a baby goat in a bath until Saturday. Not judging. Just curious whose bath." |
| Arno | 2 | "Morning again. Now, that summer party — is it a party if nobody's watching the cards? By the way, I heard something odd the other day: someone training twelve snails in their wardrobe for a race. Now that's a trick worth watching." |

## What was wrong, and what happened to it

To see whether a fault came from DeepSeek or from us, I ran the same 12 night scenes with both writers.

| Fault | Cause | Now |
|---|---|---|
| At night the teller told your secret as their own: "Meanwhile I'm training twelve snails in my wardrobe" | Our prompt. Only 1 of 12 scenes was right with Haiku, and about 5 of 12 with DeepSeek | 12 of 12 with both. Code also refuses a scene that does not name 2B |
| Tansy said "You've already got Turbo" in the courtyard. Turbo is the racing snail, told to her in private | Our code. The line had no word of the secret in it, so it became an ordinary memory | Whoever keeps the secret gets no memory of what you told them in private since the case began, unless they are alone with you |
| Odile, who had heard it from Bram: "Tuesday, you said." | Our prompt did not say who it was not from | It does now |
| Wrong places, such as "climbed five flights" to a flat below | The model had to work it out from the flat numbers | Code works it out: "two floors below you" |
| "Use a name if you want one person to answer", and three people answered | Our words. The rule is that this person answers first | The words say that now |
| "Suggest other versions" gave the same three again | Our code did not say which ones to leave out | It does now |
| After a goodbye in the courtyard it said "They are thinking" for ever | Our code | "They will remember what matters." |
| "Told first" broke over two lines | Our style sheet | It stays on one line |

After the fixes I played one more case with a script. Both hints, the denial and both tellings were right, and nothing said
in private came up in the courtyard.

## Matters of taste, for you

1. As soon as you ask about the secret, Bram, Odile, June and Tansy sound alike: "I don't carry tales", "who said what to
   whom".
2. Innocent people avoid a typed question just like guilty ones. That is your rule, but the player found it worth little.
3. Case 2 had one hint in five nights, and it pointed at the wrong person. The page warns about this. It still felt unfair.
4. The same small talk comes back: the fig tree, the boiler, the lift, post for 2C.
5. Some phrases come too often: "hospital coffee", "none of my business", "pick a card".
6. In a chat, no line separates an old case from a new one.
7. The notebook keeps dull facts, such as "The neighbour asked Arno to show a trick".
8. Three replies in the courtyard can take 12 to 18 seconds in all. The first one starts much sooner.
9. A few night scenes contradict themselves, such as a lift that is "still out" and then "running since March".
