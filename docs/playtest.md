# AI playtest, 25 December 2026

**This is an AI playtest. No person has played these games.** One fresh AI agent played three full cases in the browser,
on the plain page of milestone 2, with real Haiku. It had not seen the code or the spec. It acted three kinds of player.

How far to trust it:

- One AI played all three, so by case 2 it already knew the page.
- Its own times were rough. The times below come from a log of its requests instead.
- I checked its claims against the saved games. What it said was broken was really in the games.

## In short

| | Case 1: first-timer | Case 2: careful | Case 3: impatient |
|---|---|---|---|
| Secret | I am getting a pet goat on **Tuesday** | The landlord is selling **the attic** to a beekeeper | cat ate **12** sausages |
| Told | June and Bram, both "Tuesday" | June "the attic", Bram "the basement", Arno "the garage" | Tansy "12", Arno "20" |
| Nights played | 2 | 5 | 2 |
| First hint | after night 2 | after night 4 | after night 2 |
| Accused | Bram | Arno | Tansy |
| Result | **Won** | **Lost.** It was Bram | **Won** |
| Why | A guess that could not lose: both had told on the same night | The detail changed on the way, and Bram lied | Only Tansy had "12" |
| Longest wait for first words | 3.9 seconds | 5.5 seconds (Odile) | 4.1 seconds |
| Longest wait for a whole courtyard round | 8.4 seconds | 8.1 seconds | not used |

Half of all replies started within 1.6 seconds. The two nights of case 3 took 4.3 and 6.7 seconds.

**Was it fun?** The player said "partly". The small talk and reading the night scenes afterwards were the best parts. The
dull part was case 2 from night 1 to night 3, with no hint. Its main complaint: "care was punished". The guesser could not
lose, and the careful player lost.

## Every hint, word for word

| Case | Who | After night | What they said |
|---|---|---|---|
| 1 | Odile | 2 | "Well enough, thank you. Someone mentioned they're getting a pet goat on Tuesday, which I'm trying not to picture in the lift. How about you?" |
| 1 | Arno | 2 | "Amateur magician, yes, though I'd rather you didn't ask me to prove it. What's new with you? And did you hear the one about the goat coming on Tuesday? I'd never say who mentioned it to me, of course. Is it a good trick if you know how it works?" |
| 2 | Tansy | 4 | "Morning. Nothing's new with me except that I've been awake since yesterday, so don't expect sparkling conversation. Oh, and I heard the landlord is selling the shed to a beekeeper. I'm not saying who told me, so don't ask. How are you doing?" |
| 3 | Odile | 2 | "I did hear something. cat ate 12 sausages. That is all I will say." |

The player noticed all four at once. Every hint had the right detail.

## Where each player got stuck

**Case 1, first-timer**

- "The detail that can change" and "False version 1" did not say what they are for.
- Nothing said why you would tell people different versions, and the truth was always chosen already. So this player told
  both people the same thing, and logic could not solve the case any more.
- "Night 1 of 5 has passed", and nothing said what to do next.
- The accuse buttons touched the visit buttons and looked the same.
- The same thing had two names: "Straight question" and "Ask if they told anyone".

**Case 2, careful**

- Three nights with no hint. With nobody marked, talking felt pointless.
- June said "I'll admit I'd heard something about the attic" when she was told. She had not. The player took it as a clue.
- "The shed" had been told to nobody, and the page never said that a detail can change on the way.
- In the courtyard, lines carried the wrong name, so it was not clear who was speaking.
- Bram was labelled "Mostly honest" and lied. Arno was labelled "Bends the truth" and was innocent.

**Case 3, impatient**

- "Start the case" was grey with no reason given.
- "Let the night pass" did nothing while a reply was loading, and did not say so.
- The chat showed the raw line `(the secret, with "20")` for a moment.

## Do they sound alike?

**In small talk, no.** The player could tell all five apart: Bram's bread, Odile's dry remarks about pianos, Tansy's
coffee "and spite", Arno's questions, June's stairs and bins.

**When you ask about the secret, yes.** All five used the same refusal, such as "I never discuss who has been talking to
whom" (June) and "I never discuss such things" (Arno). My instruction to the model caused this. It is fixed.

## Broken, and fixed

"Tried with Haiku" says whether real Haiku has written lines since the change. The OpenRouter account ran out of its free
allowance during this work, so two changes are only covered by tests with a fake model.

| What was broken | Cause and fix | Tried with Haiku |
|---|---|---|
| 5 of 11 courtyard replies were written under another neighbour's name | The model got one message for each line, and carried on the script. It now gets the talk as one message, with whose turn it is. A line that speaks for someone else is also blocked | Yes: 6 of 30 drafts were wrong before, 0 of 30 after |
| At night a teller said the secret as their own news: "I am getting a pet goat", "my cat ate 12 sausages" | The instruction now says that it is not about them, and that "I" and "my" mean you | **Not for night scenes.** 5 of 5 hints got it right |
| June claimed that she had already heard the secret | The instruction now says that you were the first and only one to tell them | Yes: 5 lines, one from each person, and nobody claimed it |
| All five used the same refusal | My instruction told them what to say. Now it says what to avoid, in their own way of talking | Yes: 6 of 15 before, 0 of 15 after |
| Odile's stiff hint, "cat ate 12 sausages" | Haiku wrote "Twelve" and the check wanted "12", so three good drafts were thrown away. Numbers in words and in digits now count as the same | Tests only. This part is code |
| "Mostly honest" Bram lied | The label did not match the rules in section 5, where honesty 5 or less denies it. Those people are now labelled "Bends the truth". The rule did not change | Not needed. This part is code |
| "Very honest" Tansy said that she was alone on a night when Odile had visited | Nobody may now say where they were at night | Partly: in 15 lines nobody said that they had been alone, but Tansy still said "I was on shift". Code does not check this |
| Odile in 2A said that she lives above 2B, and Tansy climbed four floors in a house with three | The prompt now explains the flat numbers | **No** |
| Night scenes kept coming back to the post for 2C | Each case now goes through all its topics before one comes back | Not needed. This part is code |

## Unclear, and changed in the new screens

- The start screen and the secret form say why there are four versions, and that a detail can change on its way.
- The version picker starts on a version that you have not told anyone yet.
- The home screen says after every night what to do next.
- Accusing has its own screen, away from the windows.
- The one question now has the same name everywhere.
- A line between messages shows where each night was.
- The reveal says when two people told on the same night, and that either answer is right. It also shows whether the person
  you asked had told anyone by then.
- When the OpenRouter account is empty, the app now says so. It used to say "Please try again".

## Looked at, and left alone

- **"The courtyard warning shows who knows."** It is true that the app stops a message when someone there has not heard the
  secret. But everyone who has heard it has a lit window until they hint, so it gives away nothing new.
- **Case 2 felt unfair.** Three quiet nights, a changed detail and a lie are all in your rules. You asked me not to change
  the rules or the balance.

## Matters of taste, for you

1. The straight question was used twice, both times on Bram, and both times the answer was a lie. Is that fun, or does it
   make the question feel worthless?
2. Three nights with no hint feel long. By your table, about 3 games in 100 have no telling by night 3.
3. The lit windows make it clear whom to visit, so visiting anyone else is only for the small talk.
4. "Ask if they told anyone" also appears for people you have told nothing.
5. The habits repeat: the third stair, hospital coffee, rye bread, "Pick a card".
6. "Tuesday" is a word that Odile and Tansy like. It can clash with a secret about a day.
7. The notebook summaries read like a report, such as "The mood is guarded, wry and mildly prickly".

## The full chats

Copied by a script from the saved games. Nothing is corrected, so the faults listed above are still in them.

### Case 1: the first-timer

#### With June Pell

- **You:** Between you and me: I am getting a pet goat on Tuesday.
- **June:** A goat on Tuesday! Well, I won't ask where you're keeping it, though I'll note the third stair is still loose, and goats are not known for their sense of balance. Is it a kid or a full-grown goat?
- **You:** haha a baby one! do you like goats?
- **June:** I've never had much opinion on goats, though I'll admit I've seen one or two on the telly and they looked very pleased with themselves. A baby one should be easier on the stairs, at least. Will it be living in your flat, or is there somewhere with a bit of grass for it?
- **You:** hi June, did you tell people about my goat?
- **June:** I don't discuss who I talk to or what anyone has told me, so I'll leave that one alone. Are you all set for Tuesday, then? Have you got somewhere ready for the little one to sleep?

#### With Bram Kessler

- **You:** Between you and me: I am getting a pet goat on Tuesday.
- **Bram:** A goat! On Tuesday! Well, good for you, friend. Does it have a name yet, or are we waiting to see what it looks like first? Tell me everything, and don't leave out the bit about where it'll sleep.
- **You:** no name yet, any ideas? it can sleep on my balcony
- **Bram:** Oh, a balcony goat! Right, names. Something with a bit of swagger: Biscuit, Pepper, or Sir Nibbles. Or after a bakery favourite, like Croissant. Though I'd want to hear about a balcony goat before I'd call it anything.
- **You:** hey Bram, everyone knows about my goat now lol
- **Bram:** Oh no, the goat is out! Sit, sit, don't mind the flour. I'll say this though: I never discuss who's been told what or who's talking to whom, so don't look at me like that. Now, has your goat got a name yet? Because Croissant is still my favourite, and I won't be taking any arguments.
- **You:** Did you tell anyone?
- **Bram:** No, I haven't told anyone. Your goat is safe with me, flour and all. Have you picked a name yet, or are you still deciding between Croissant and the others?

#### With Odile Marsh

- **You:** hi! i'm new here, whats going on in the building?
- **Odile:** Hello. I'm Odile, flat 2A, directly above you, I assume, since you're in 2B. The building is quiet on most days. Bram's bakery smell arrives around six, and June Pell in 1A will tell you what's happening if you ask, and pretend she hasn't been watching the stairs.
- **You:** oh nice! heard anything fun lately?
- **Odile:** Nothing I'd call fun. Tansy in 3A came in from a night shift looking like she'd been awake since Tuesday, and Arno from 3B is still trying to make a coin vanish from the lobby. I'd say that's about the extent of the excitement.
- **You:** hi again, how are you?
- **Odile:** Well enough, thank you. Someone mentioned they're getting a pet goat on Tuesday, which I'm trying not to picture in the lift. How about you? **(hint)**
- **You:** haha omg that's me! who told you??
- **Odile:** I'd rather not say who told me. But congratulations on the goat. I hope it's better behaved than most of the pianos I've had to deal with.

#### With Tansy Oduya

- **You:** hi there! any news today?
- **Tansy:** Hi! Honestly, the only news I've got is that I've been awake since yesterday, so my brain is running on hospital coffee and spite. Anything happen on your end, or are we doing small talk until one of us falls asleep?

#### With Arno Vale

- **You:** hey! what do you do?
- **Arno:** Hey! What do you think I do, up here in flat 3B? Pick a guess, any guess.
- **You:** are you a magician? what's new?
- **Arno:** Amateur magician, yes, though I'd rather you didn't ask me to prove it. What's new with you? And did you hear the one about the goat coming on Tuesday? I'd never say who mentioned it to me, of course. Is it a good trick if you know how it works? **(hint)**

#### In the courtyard

- **You:** hi everyone! who is the biggest gossip here?
- **Bram:** Oh, that's a dangerous question to ask in a courtyard! I won't name names, that's not my way. Sit down, have some rye, and tell me something about yourself instead. Did you bring the balcony sleeper with you?
- **June:** Gossip? I'm not one to pry, and I never discuss who has been talking to whom. Mind the third stair, by the way, it's loose again, and I've put that in writing to the landlord.
- **Tansy:** Odile Marsh: Gossip is a strong word for a courtyard this size, and I'd rather not put a name to it. I never discuss who said what to whom, so you'll get nothing from me on that. Pull up a chair if you like, though I'll warn you, I've been up since yesterday and I'm terrible company until I've had my coffee.

#### The nights, hidden until the reveal

Night 1: Odile visited Bram.

- Bram: Odile, you came up late. Have a roll, it's still warm, I made too many. Is it the piano? You've been standing by it for ten minutes.
- Odile: It is out of tune. Not badly, but the fifth above middle C has drifted sharp.
- Bram: Nobody plays it but you, though. I thought you'd be pleased nobody touches it. Honestly, I thought you'd want to be the only one allowed.
- Odile: I am. Which is precisely why it should be kept in order, Bram. A thing nobody else may touch is a thing someone must look after.
- Bram: Fair, fair, fair. Then tune it, tune it, let me get you some tea and you can tell me what the Fa is doing wrong.
- Odile: It is not doing anything wrong. It is simply waiting for me. Pass the tea.

Night 1: June visited Arno.

- June: Evening, Mr Vale. I won't keep you, I'm mid-round with the bins. The post for 2C came to your box again, so I've put it on the hall table.
- Arno: Ah, the ghost flat again. Did you check the numbering on the stairs, or are you asking me to pick a card?
- June: I counted the doors twice. It goes 2B, then 3A, and the number 2C was never painted on the wall. It's none of my business, of course, so I've written 'not known' on the envelope and left it.
- Arno: And who, do you suppose, is always sending letters to a door that isn't there?
- June: Well, that's the thing, isn't it? I'm only the caretaker. Good night, Mr Vale, and mind the third stair, it's loose again.

Night 2: Bram visited Arno. **Bram told Arno: “Tuesday”.**

- Bram: Arno, I brought you a rye loaf still warm, and I am not leaving until you tell me why the hall piano is locked. Odile won't even let me dust it, and I have tried, believe me. Oh, and I am getting a pet goat on Tuesday, so don't say I never tell you anything.
- Arno: A goat, Bram, or a very ambitious loaf of bread? Who told you a piano needs dusting?
- Bram: Nobody needs dusting, that's my point, I just like the look of it! Why does Odile guard it like the crown jewels?
- Arno: Have you ever asked a cat why it sits on the one warm chair? Pick a card, any card, and I'll tell you what Odile would say.

Night 2: June visited Odile. **June told Odile: “Tuesday”.**

- June: Sorry to bother you so late, Odile. I'm doing the post round and yours has a letter for 2C again, which is odd, since there is no 2C. The numbering just goes 2B, then 2D, and somehow the post keeps arriving anyway. I'm getting a pet goat on Tuesday, so I'll need to sort the hallway out before then.
- Odile: A goat. That is a bold thing to mention in passing.
- June: Yes, well, it's none of your business, and I'll pretend I didn't say it. Anyway, the 2C letter, what do you want me to do with it?
- Odile: Leave it on the mat. Whoever is missing that flat will come looking, I suppose.

### Case 2: the careful player

#### With June Pell

- **You:** Good morning June, how is the building today?
- **June:** Morning. The building's fine, though somebody left the bins open at six-forty this morning, in slippers, and it is none of my business. Mind the third stair on your way down, I've told the landlord in writing. How are you keeping?
- **You:** Between you and me: The landlord is selling the attic to a beekeeper.
- **June:** Oh, that's not my business either, but I'll admit I'd heard something about the attic. A beekeeper, though. Between us, I hope they don't mind the stairs. Was that the whole of it, or is there more?
- **You:** Morning June. You said you had already heard something about the attic. From whom?
- **June:** I'm not one to say who told whom, June's rule, and I'm not going to start now. Let's leave the attic and the bees alone for a bit. Did you sleep all right last night?
- **You:** I slept fine. June, you notice everything. Has Bram or Arno been up to anything on the stairs?
- **June:** I never discuss who's been on the stairs or who's visited whom, and that goes for Bram and Arno too. If you want to know how Bram's bakery is doing, ask him, he'll tell you the whole story before you've got your coat off. Glad you slept well, by the way.
- **You:** Hello June. Have you thought any more about the bees upstairs? Who else would mind them?
- **June:** Hello. Bees, is it? I've heard the landlord is talking about the attic, but I'm not one to pry into who's been told what. Anyway, that third stair still wants fixing, and I've put it in writing again.
- **You:** June, somebody is talking about a shed now. Do we even have a shed?
- **June:** We don't have a shed, as far as I know, and I'd rather not guess at what anyone's putting where. The bins by the back door are what I'd worry about, not sheds. Is there anything else you wanted to ask about the building?

#### With Bram Kessler

- **You:** Between you and me: The landlord is selling the basement to a beekeeper.
- **Bram:** Ooh, a beekeeper! Between you and me, that's the most exciting thing to happen to this building since the boiler started knocking at four. Honey on toast, that's what I'm thinking. Here, have a bit of this rye, I can't keep anything in.
- **You:** Morning Bram! The rye was lovely. Who dropped by the bakery last night?
- **Bram:** Morning! Glad you liked the rye. Who came by last night? I'm not going to say who visits who or who told me what, that's just not something I talk about. Now, have you had any of the morning loaves yet? Still warm, I'd bet.
- **You:** Bram, you told me you can't keep anything in. So who has already had the beekeeper story along with their bread?
- **Bram:** Ha! You've got me on the rye, but not on that one. I never discuss who's been told what, so I'm not going to start now, not even with you. Have a seeded roll instead, they came out of the oven at five and they're the best thing I've made all week.
- **You:** I will take a seeded roll, thank you. Has anyone asked you about honey lately?
- **Bram:** Honey? Nobody's asked me about honey that I can remember, but I'd happily talk about it all day. There's a jar of the local stuff under the counter, so say the word and I'll put some on your roll.
- **You:** Bram, honestly: when you passed the bee news to Tansy, did you mix up which room it was?
- **Bram:** Tansy and I talk about all sorts over the stairwell, but I'm not going to get into who I've told what, not even to set the record straight. Ask me about the seeded rolls instead, I'll happily tell you how I get the crust so crackly.
- **You:** Did you tell anyone?
- **Bram:** No, I haven't told anyone. Not a soul. It's staying right between us, and that roll's still waiting for you.

#### With Odile Marsh

- **You:** Good evening. I am told you tuned pianos. Which one was the hardest?
- **Odile:** Good evening. The hardest was the Hallorans' upright, and I will say no more than that. It was a crime, and I sent flowers to it afterwards. You will forgive me if I do not dwell on the details.
- **You:** Good morning, Odile. Did anyone visit you last night?
- **Odile:** Good morning. I never discuss who has or hasn't visited whom, so you will have to ask the person concerned. Would you like tea? I have the kettle on, and I am told mine is the only one in the building that boils without complaint.
- **You:** Tea would be lovely, thank you. Have you heard any news about the building itself?
- **Odile:** Tea, then. Come up when you're ready. As for news, June Pell would know before anyone, though she will tell you it is none of her business. I prefer to keep to the things I can hear for myself. The pipes have been knocking since Tuesday, and that is a note I do not like.
- **You:** Good morning Odile. If a neighbour had told you something about me or this house, would you want me to know it?
- **Odile:** Good morning. I do not repeat what neighbours tell me, so I will not be telling you what anyone has said. If something is troubling you, though, I would rather you asked me plainly. I am dry, but I am not unkind. Would you like to come up for that tea now?
- **You:** Yes please, tea now. I will ask plainly: has anyone told you about a beekeeper?
- **Odile:** Come up, then. The kettle is still warm, and I have decided the pipes can wait until after tea. As for beekeepers, I have no memory of anyone mentioning one, so you will have to tell me what you have in mind. Bring the milk, if you have any. I am out.

#### With Tansy Oduya

- **You:** Hello Tansy, how was the night shift?
- **Tansy:** Hi. Long, and I'm running on hospital coffee and spite. Four hours of sleep ahead of me, if the building stays quiet. How are you doing?
- **You:** I am well, thank you. Did you speak to any neighbours last night?
- **Tansy:** I was on shift all night, so no, not in person. I don't discuss who I talk to or who's been around, though, so that's where I'll leave it. What about you? Anything interesting happen while I was gone?
- **You:** Nothing much here. Has anybody said anything to you about the landlord?
- **Tansy:** Nothing I'm going to repeat, even if somebody did. Gossip about the landlord is a bit above my pay grade at four in the morning. Are you having trouble with something in the flat?
- **You:** The flat is fine. What is the strangest thing you heard this week?
- **Tansy:** Honestly, the strangest thing this week was a man in the ward insisting he'd swallowed a key and wanting it counted as a medical event. We checked, and it was a key ring, a bottle opener and half a biscuit. I'm still not sure what he was trying to prove. What's the strangest thing you've heard?
- **You:** Good morning Tansy. You look like you have something to say. What is new?
- **Tansy:** Morning. Nothing's new with me except that I've been awake since yesterday, so don't expect sparkling conversation. Oh, and I heard the landlord is selling the shed to a beekeeper. I'm not saying who told me, so don't ask. How are you doing? **(hint)**
- **You:** The shed, you are sure? I won't ask who. Just tell me, did the person who said it smell of bread, or have a card up their sleeve?
- **Tansy:** Ha, I'm not telling you about bread or cards, or anything else that might point to who it was. I'd rather not get into how I heard it. Whether the shed's really going to a beekeeper is something you'd have to check with the landlord yourself.
- **You:** Fair enough. Did you hear it from the same person who first knew, or was it already second hand?
- **Tansy:** I'm not going to get into the chain of who knew what, or who passed it on. I'd rather keep that to myself. If you want to know more about the shed, asking the landlord directly is the most reliable route. Are you sleeping at all, or is that a sore subject too?

#### With Arno Vale

- **You:** Between you and me: The landlord is selling the garage to a beekeeper.
- **Arno:** Ah, a secret with a buzz to it. Between you and me, then. But tell me, what's a garage to a beekeeper? Is it a building, or just a very large hive waiting for the right opportunity?
- **You:** Good morning Arno. Practising any new tricks?
- **Arno:** Good morning! I've been working on a disappearing coin, though it keeps reappearing in Mister Nibs's feed bowl. Have you ever wondered where the things we lose actually go?
- **You:** Who is Mister Nibs? And if I guess who you shared our bee secret with, will you nod?
- **Arno:** Mister Nibs is the dove who lives on the roof, where I practise when it's dry. As for guessing who I shared anything with, I never discuss such things, so no nodding and no shaking my head. Shall we talk about the dove instead? He has opinions about my card handling.
- **You:** What does the dove think of the hive in the garage?
- **Arno:** Mister Nibs has never been one to share his opinions with me, though he does seem to eye the garage roof with some suspicion. Do you think a dove and a bee could ever come to an arrangement, or would it end in feathers?
- **You:** Arno, have you noticed that a garage can turn into a shed overnight? Is that one of your tricks?
- **Arno:** Now that would be a trick worth paying to see. Has the garage been changing shape on you, or are you hoping I'll take the credit for it? And if it did turn into a shed overnight, who do you think would be the first to notice?

#### In the courtyard

- **You:** Good morning, everyone. What is the latest news in the building?
- **Bram:** Oh, good morning, morning! News? Well, the pipes in the back are groaning again, June will tell you about it whether you ask or not. And I've got a tray of cardamom buns still warm if anyone wants one. Don't ask me what the news is, I'm just the baker.
- **June:** Good morning. The news is that the third stair has come loose again, and I've put it in writing to the landlord, so don't any of you step on it in the dark. Bram, you're not "just the baker" and you know it, so bring those buns over before they go cold.
- **You:** Odile, Tansy, you are both quiet. Has anyone told you anything interesting this week?
- **Odile:** Tansy Oduya: Nobody's told me anything interesting, unless you count the man in 3B explaining a card trick to the lamp post.  Odile Marsh: I don't repeat what people say to me in confidence, and I don't pass along gossip. What I will say is that the third stair is a fair warning, and I'd take June's word over any rumour.
- **Tansy:** Arno Vale: Ha, I'll take that as a compliment, Odile. Nobody's told me anything I could repeat without a lie-detector in the room. Mostly I've just been up all night with the drip-stand and a bag of biscuits, so if the news is that I've been awake too long, that's breaking.
- **Bram:** June, I'm coming, I'm coming, the buns are already halfway across the courtyard in my hands! Tansy, you poor thing, a night shift and a biscuit bag, you take one now, and sit down before you fall down. And nobody steps on that third stair in the dark, I mean it.
- **You:** Good evening all. If the landlord sold a part of this house, which part would you want him to sell?
- **Bram:** Oh, sell a part of Juniper House? Don't put that idea in my head, I'd be lying awake worrying which bit they'd take! I'd say leave the courtyard alone, it's where we all end up anyway. And the oven stays exactly where it is, I'm not moving that for anybody.
- **Tansy:** Arno Vale: Bram, I'll take the biscuit, but only if you promise not to mention the oven again. And for the record, I'd sell the third stair. It's had a worse week than I have.
- **Arno:** Odile Marsh: Tansy, the third stair has a creak in it that I could tune, so I would rather keep it. What would you do with the money, Arno?

#### The nights, hidden until the reveal

Night 1: June visited Arno.

- June: Evening, Mr Vale. I saw the roof door was propped open again, and there's a feather stuck to the stairwell rail. Is that yours?
- Arno: Is anything ever really mine, Mrs Pell, or do we just borrow it for the length of a trick?
- June: Practical question, Mr Vale: when you practise on the roof, is it only when it's dry? The last thing we need is wet boards and someone slipping on the ladder.
- Arno: Do you think a card knows the difference between rain and dry weather, or does it simply wait for the right moment to vanish?
- June: I'll take that as a yes, then. And Mister Nibs, is he behaving himself up there? I heard cooing at six this morning, which is none of my business, I know.
- Arno: Behaving himself? Who could ever say what a dove does when nobody is watching, or when the audience is only the chimney pots?

Night 1: Odile visited Tansy.

- Odile: I heard you on the stairs just now. You were humming, and flat.
- Tansy: I've been up since six, Odile. Hospital coffee has ruined my pitch and my will to live.
- Odile: Arno is on the roof again. The piano, I mean, or his scales. It is dry tonight, so he will carry on until midnight.
- Tansy: Good. I'd rather hear scales than the neighbours' arguing. Does Mister Nibs complain?
- Odile: The dove has never once objected. I suspect he is a better listener than most of us.
- Tansy: Then he and I should get along fine. Sit down, I'll make you a cup of something worse than mine.

Night 2: June visited Bram.

- June: You're up late, Bram. I came by to drop the bin key, and I noticed the post for 2C is on the mat again. Third time this week.
- Bram: Again? Who keeps sending letters to a flat that isn't there? Sit, sit, you want a roll? It's still warm, I just pulled the tray.
- June: No, thank you. The numbers go 1B, then 2A, then 2D. There is no 2C, I've checked the plans twice. Still, the postman keeps putting it through the slot.
- Bram: Then we should write on it, 'Not at this address,' and be done. Here, take the roll anyway, you look like you've been carrying bins all day.
- June: I have, and it's none of my business who gets letters for a flat that doesn't exist. I'll take the roll, though.

Night 2: Odile visited Tansy.

- Odile: I heard the stairs before I heard the knock. You came up slowly, like someone carrying coffee.
- Tansy: Hospital coffee. It's been in my hand since midnight, and it's still terrible. Come in, Odile, before I fall asleep standing up.
- Odile: Is Arno up on the roof again? I can hear something faint, a scale going up and then stopping.
- Tansy: He practises up there when it's dry, which means he's been up there every night this week. Mister Nibs has opinions about it, and he's shared them with the pigeons.
- Odile: The dove. He sits on the parapet and waits for the wrong note, I imagine.
- Tansy: That's exactly what he does. He's either the best critic in the building or the rudest.

Night 3: Odile visited Tansy.

- Odile: You're up late. Or early, depending on how you count.
- Tansy: Night shift. I came home to sleep and the courtyard fig had other plans. Is that your watering can on the bench?
- Odile: It is. The fig is thirsty, and nobody else seems to notice. I find that intolerable.
- Tansy: Everyone thinks the other person waters it. So it gets watered twice on Tuesdays and never on Sundays.
- Odile: Then we should divide the week. You take the mornings, I take the evenings. Your tone suggests you disapprove.
- Tansy: I don't disapprove. I'm too tired to disapprove. Deal, and I'll bring the hospital coffee as a bribe.

Night 3: June visited Bram.

- June: You're up late, Bram, and your light's been on since nine. I came up to check the stair lamp, that's all.
- Bram: Sit, sit, I've got rye bread still warm, take a heel, go on! Late is when the good thinking happens, June.
- June: I'm not staying, I've got the gutter man at six. But there was post again this morning, for 2C, the one that isn't there.
- Bram: Two C! There is no two C, the numbers go from two B straight to two D, I've told the postman a hundred times, he just shrugs and shoves it through the slot anyway!
- June: Mm. The envelope was tidy, typed, no return address. Never mind it, it's none of my business.
- Bram: Well, you're the one who notices everything, so it's your business whether you like it or not, have another slice.

Night 4: Arno visited June.

- Arno: Good evening, June. Isn't it odd that the lift skips the second floor, and yet your post for 2C still comes up the stairs?
- June: I noticed the same thing this morning, when I was sorting the box by the door. Two letters, both addressed to 2C, both neatly stamped. Hand me that tea towel, would you?
- Arno: Are you going to sign for them, or simply pretend the envelopes are mine? Pick a card, any card, and tell me what it is.
- June: I'm not picking any cards, Arno, I've got the bins to drag out before midnight. And it's none of my business who's got flat 2C, so I'll leave the letters where they lie.
- Arno: Then where would you like them to lie, June? On the mat, or quietly in the river with the rest of the mystery?
- June: On the mat, where the postman can see them. Now, mind the step on your way out, it's wobbly.

Night 4: Bram visited Tansy. **Bram told Tansy: “the shed”, changed on the way.**

- Bram: Tansy, you're up! I brought you the heel of the rye, the good end, don't argue. Listen, the landlord is selling the shed to a beekeeper, and I thought you should know before the bees do.
- Tansy: Bees. Wonderful. Are they going to water the fig tree, or is that still my job and Mr. Pell's job and nobody's job?
- Bram: Nobody's job! Which means it's everybody's, which means it's mine at six a.m. because I'm the one with the bucket. Don't look at me like that, I'm an honest man.
- Tansy: You're an honest man who has never once watered that tree before seven. Sit. The bench is ours until someone steals it.
- Bram: Fine, fine, I'll sit, I'll sit, look at me sitting. Here, the crust's still warm, eat it before I change my mind.
- Tansy: Hospital coffee tastes like regret and this tastes like someone cares. Thank you, Bram. Now go to bed before you start a new argument about the tree.

Night 5: Odile visited June.

- Odile: You're still up. I heard your kettle through the wall at half eleven.
- June: It's not my kettle, it's the pipes, and I was up because the boiler's making that noise again. I've told the landlord twice.
- Odile: Pipes don't hum in B-flat. That's the boiler, and it's flat.
- June: Of course you'd know that. Mind the mop, I've just done the stairs and you're dripping.
- Odile: Kessler's opens at six, I suppose. I can already smell the bread coming up through the floor.
- June: It's not even eleven. Give it till five and the whole building will smell of rye. Now, did you want something, or are you only here to criticise my music?

Night 5: Bram visited Arno.

- Bram: Arno, I smelled the cardamom bread all the way up the stairs, which means you've been baking at midnight again, or ruining something, which is it? Oh, and the piano in the hall, has anyone tried it? Odile still won't let a soul near it, not even a tuning fork!
- Arno: Would you believe the bread is the magic trick, Bram? Who ever said a midnight baker can't also be a midnight conjuror?
- Bram: Ha! Fine, fine, I'll allow the bread. But the piano, Arno, that thing has been sitting there since before either of us moved in, and Odile guards it like a dragon with a hoard, why do you think that is?
- Arno: Why do you think a dragon guards anything? Pick a card, any card, and tell me whether it's the one you're thinking of.
- Bram: You're doing it again, you slippery man, you're halfway through a trick and I'm going to catch you at it! Right, I'll take the card, but you owe me a piano secret after this.
- Arno: Perhaps the piano will tell us both, if we're patient enough to listen.

### Case 3: the impatient player

#### With June Pell

- **You:** news?
- **June:** Nothing much from me, June Pell, flat 1A. I'm on my way to the bins, and there's a loose tile on the landing I've been meaning to report, so the day's already full. How about you, flat 2B? Anything happening up your end?

#### With Bram Kessler

- **You:** hi
- **Bram:** Oh, hello, hello! Come in, come in, mind the step, there's always a bit of flour on it. Can I get you something? I've got rye, I've got a bun that's slightly bent but tastes fine.
- **You:** news?
- **Bram:** Nothing much from my end, just the usual. The oven's been running hot since six and I've been fighting it, and June's been hovering about the stairwell like she's got a clipboard. Is there something you've heard? Tell me, I can't keep anything in, you know that.

#### With Odile Marsh

- **You:** news?
- **Odile:** I did hear something. cat ate 12 sausages. That is all I will say. **(hint)**
- **You:** who told u
- **Odile:** I would rather not say. I don't discuss who tells me what. Did you want to hear more about the cat, or is there something else on your mind?

#### With Tansy Oduya

- **You:** Between you and me: cat ate 12 sausages.
- **Tansy:** Twelve sausages. That's a cat with a serious appetite and a very bad week for you, I'd guess. Is it still alive and looking smug, or is this a vet situation?

#### With Arno Vale

- **You:** Between you and me: cat ate 20 sausages.
- **Arno:** Twenty sausages, and the cat? Now that's a card trick I'd love to see: where did they all go, and who's keeping score? Is the cat looking pleased with itself, or is it hiding something under the sofa?

#### The nights, hidden until the reveal

Night 1: Bram visited June.

- Bram: June, you have to tell me, did you hear the piano again tonight? Odile was at it past eleven, I swear the whole stairwell hummed with it. I brought you the rye loaf, the crusty end you like, take it before I eat it myself.
- June: I heard it. I'm halfway through re-hanging the hall light, so hold that loaf out of the way of my ladder. She won't let anyone else near that upright, you know that, and it's none of my business who plays it.
- Bram: None of your business, sure, and yet you know exactly how long she sat there and which keys she skipped. Honestly, Odile could play the same three notes for an hour and I'd still bring her a roll.
- June: Two-thirds of an hour, and she missed the same chord twice, which I noticed and will not be discussing. Put the bread on the newel post. Thank you, Bram.
- Bram: Good, good, the newel post it is, and I'll leave you to your light. Goodnight, June, and tell Odile the roll's for her too, no pressure, no conversation required.

Night 1: Tansy visited Arno.

- Tansy: I've been awake for thirty hours and I still can't find the coffee machine on this ward. Is it the same one you use?
- Arno: Are you asking as a nurse, or as someone who has given up on sleep entirely? Pick a card, any card.
- Tansy: I'm asking as someone who has not seen a bed since Tuesday. Please tell me you didn't spend the night on the roof again.
- Arno: Only for an hour, and only because it stopped raining. Mister Nibs insisted on the full rehearsal, didn't he?
- Tansy: Your dove has a better work ethic than I do. Show me the trick, then, and I'll pretend I'm awake enough to be impressed.

Night 2: Arno visited Bram.

- Arno: You're up late, Bram. Or is it that you're never really asleep before five, wouldn't you say?
- Bram: Five is when the ovens start, Arno, so yes, guilty as charged! Sit, sit, have a roll, it's still warm from the afternoon batch.
- Arno: And what would the bakery say if I took a card out of my sleeve right now, mid-bite? Would it applaud, or would it ask for a cut?
- Bram: Ha! Put that card away before I make you pay for it in rye! The whole building smells of bread by five, you know, so the neighbours have no secrets from me.
- Arno: Then I suppose the trick is already half done, isn't it? You knew I was coming before I knocked.
- Bram: Knew you were coming? I just smelled the butter on your coat, Arno, that's all. Now pick a card, any card, and tell me what it is over a slice of cheese.

Night 2: Tansy visited Odile. **Tansy told Odile: “12”.**

- Tansy: Sorry I'm late. I took the stairs, all four floors, because the lift has been broken since March.
- Odile: Since March. The landlord keeps saying Tuesday. I have stopped believing in Tuesdays.
- Tansy: I've been on nights all week. I think my cat ate 12 sausages this morning, and I'm not sure I'm awake enough to deal with it.
- Odile: Twelve sausages. Was the cat sick, or merely pleased with itself?
- Tansy: Pleased. Very pleased. I've had three hospital coffees and no sleep, so please don't ask me to be sensible.
- Odile: Sit down, then. The kettle is on, and I will make it weaker than you deserve.
