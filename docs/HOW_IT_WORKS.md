# How it works

One section for each milestone: what was built, and why it works this way.

## Milestone 1: chat, memory and forgetting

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

**Forgetting.** A fact lives in more places than its row, so "Forget this" does all of this:

1. Deletes the memory. The embedding is a column of the same row, so it goes too.
2. Hides the source messages from this character. The user still sees them, marked as forgotten.
3. Looks for other lines that repeat the fact, such as the character's own reply. Code looks for names and numbers,
   and the helper model looks for the meaning. If no model is available, code hides every line that shares a word
   with the fact, because hiding too much is the safe mistake.
4. Empties the summary at once, then writes a new one from the messages that are left. A summary is never made from
   an older summary, so an old one cannot pass a forgotten fact on.

**Forgetting while something else is running.** A memory job or a reply can take seconds and may have read the fact
already. Each character has an `epoch` number for each room, and "Forget this" adds one to it. A job that finds a
different number when it saves throws its work away and starts again. A reply that finds a different number is saved,
but hidden from the character.

**Safety reads every message first.** Code catches the plain cases, so they work with no model. The helper model reads
the rest. For distress, a user under 18, or gossip about a real person, the app answers and not the character. Neither
message ever reaches a prompt, a memory or a summary. Distress comes first: someone who needs help is not shown a
closed door. For romance, the character turns it down in their own voice.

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
