"""Ten replies from each writer to the same prompts, so a person can pick the writer without knowing which is which.

docs/samples.md holds the replies, in a new order under each prompt. docs/samples_key.md says who wrote what.
"""

import asyncio
import random
from pathlib import Path

from hearsay import models
from hearsay.cast import BUILDING, CHARACTERS
from hearsay.config import MODELS
from hearsay.db.session import engine
from hearsay.safety import Reading
from hearsay.view import Line, View, prompt

DOCS = Path(__file__).parents[2] / "docs"
WAIT, TRIES = 120, 6  # with little credit, OpenRouter asks us to wait this long before the next try
WRITERS = ("sample_haiku", "sample_sonnet", "sample_deepseek")
SAID = [
    "Morning. You look like you have news.",
    "Do you think June reads our post?",
    "I burnt the soup again. Third time this week.",
    "What do you make of Arno?",
    "Can you keep a secret?",
]


def scene(who: dict, said: str) -> View:
    return View(
        name=who["name"],
        flat=who["flat"],
        about=who["about"],
        style=who["style"],
        samples=who["samples"],
        safe_line=who["safe_line"],
        building=BUILDING,
        summary="",
        epoch=0,
        neighbours=[f"{c['name']}, flat {c['flat']}. {c['about']}" for c in CHARACTERS if c is not who],
        memories=["The neighbour is learning the cello."],
        lines=[Line(1, True, said)],
    )


async def main(folder: Path = DOCS) -> None:
    scenes = [(who, SAID[(i + j) % len(SAID)]) for j in range(2) for i, who in enumerate(CHARACTERS)]
    # OpenRouter reserves money for every open call. Sonnet costs the most, so it gets one call at a time.
    slots = {role: asyncio.Semaphore(1 if role == "sample_sonnet" else 4) for role in WRITERS}

    async def ask(who: dict, said: str, role: str) -> str:
        async with slots[role]:
            for _ in range(TRIES):
                try:
                    return await models.write(prompt(scene(who, said), Reading()), role=role)
                except models.DailyLimitReached:
                    raise
                except models.ModelsUnavailable as error:
                    print(f"{MODELS[role].id}: {error} Waiting {WAIT} seconds.", flush=True)
                    await asyncio.sleep(WAIT)
            raise SystemExit(f"{MODELS[role].id} gave no answer after {TRIES} tries. Nothing was saved.")

    replies = await asyncio.gather(*[ask(who, said, role) for who, said in scenes for role in WRITERS])
    page = ["# Which writer is best?", "", "Three writers answered each prompt. Their order changes every time."]
    key = ["# Who wrote what in samples.md", "", "| Prompt | A | B | C |", "|---|---|---|---|"]
    for number, (who, said) in enumerate(scenes, start=1):
        answers = list(zip(WRITERS, replies[(number - 1) * len(WRITERS) :], strict=False))
        random.shuffle(answers)
        page += ["", f"## {number}. {who['name']}", "", f"You: {said}", ""]
        page += [
            f"- **{letter}:** {' '.join(reply.split())}" for letter, (_, reply) in zip("ABC", answers, strict=True)
        ]
        key.append(f"| {number} | " + " | ".join(MODELS[role].id for role, _ in answers) + " |")
    (folder / "samples.md").write_text("\n".join(page) + "\n")
    (folder / "samples_key.md").write_text("\n".join(key) + "\n")
    print(f"Saved {len(replies)} replies to docs/samples.md. The names are in docs/samples_key.md.")
    print(f"Spent today: ${await models.spent_today():.4f}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
