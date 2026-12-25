# AI screen test, 25 December 2026

**An AI did this test, not a person.** A fresh agent that had not seen the code or the spec used the new screens in Chrome:
with the mouse at 1440 px, by touch at 390 px, with the keyboard only, and with reduced motion at both sizes. It played
a case to the end each time. The characters' lines were canned, because the OpenRouter account had run out of credit, so
this says nothing about the writing.

**First impression, in its words:** "The home screen looks like the illustrated front of an apartment building […] It looks
like neither a chat app nor a detective's pinboard, though a conversation inside a window does read like a chat log."

## Broken, and fixed

I replayed its steps with a script on both sizes after the fixes. All of them passed.

| What it found | What changed |
|---|---|
| A double click on "Yes, accuse" could lose the ending | A second click now gets the answer to the first one and sends nothing |
| "Skip to the end" and the result were off the screen | Both are above the picture now, and the whole house fits at 1440 x 900 |
| Leaving and coming back showed a message twice | New messages are added by their number, so none can be there twice |
| Reloading during a reply hid your message | The page now listens for replies that it did not ask for itself |
| An error under the secret form was off the screen | Every error scrolls into view |
| The courtyard's typing bar was cut off | Smaller cloths and a shorter talk, so it fits |
| The keyboard focus was lost after many buttons | Waiting buttons stay focusable, and closing a question returns to its button. Escape closes it too |
| Small links on the phone, down to 22 px high | All of them are 44 px high |
| An old error stayed after the night | It goes when the day changes |

## Unclear, and changed

- A lit window now says: "Tansy has something new to say. Say good morning, and you will hear it."
- The one question has one name, and warns you when you have not told that person anything.
- On a phone, what to do next is above the building. It used to be below it.
- "Remove" and "Forget this" ask first. Deleting everything says that it worked.
- The courtyard says why a name cannot be ticked. The character builder says what is still missing.

## Left for you

- It wanted a list of what you have **heard**, beside "You told". That would make the game easier, so I did not add it.
- Long texts stop at a limit without a word: secrets at 160 characters, names at 30, messages at 1,000.
- An unfinished secret or neighbour is lost when you leave the screen.

## Not tested

Real phones, Safari, Firefox, screen readers, zoom, and a lost connection.
