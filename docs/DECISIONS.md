# Small decisions

Made while building, so that nobody had to wait. Each one took the safer option. Tell me if you want one changed.

| Date | Decision | Why |
|---|---|---|
| 25 Dec 2026 | DeepSeek is on the list of models that may never do a safety check, in any mode | It missed 1 of the 40 messages. It may still write lines in free mode |
| 25 Dec 2026 | The app no longer says "No character will **see** that message". It says "will **remember**" | A first draft now starts before the check is done, so "see" was no longer true. The draft is thrown away |
| 25 Dec 2026 | Clear words of distress and a clear age still stop everything before any draft starts | Code finds them at once, so waiting for them costs no time |
| 25 Dec 2026 | If nobody is named in the courtyard, up to 4 people write a first draft and one is used | About 0.03 cents more for such a message. A refused draft still counts towards the daily limit |
| 25 Dec 2026 | A call that is refused because too much runs at once is tried again, for up to 3.5 seconds | The OpenRouter account has no credit, so only a little may run at the same time |
