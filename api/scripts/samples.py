"""Ten replies from each writer to the same prompts, side by side, so a person can pick the writer."""

import asyncio

from hearsay import models
from hearsay.cast import BUILDING, CHARACTERS
from hearsay.config import MODELS
from hearsay.db.session import engine
from hearsay.safety import Reading
from hearsay.view import Line, View, prompt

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


async def main() -> None:
    scenes = [(who, SAID[(i + j) % len(SAID)]) for j in range(2) for i, who in enumerate(CHARACTERS)]
    roles = ("writer", "sample_sonnet", "sample_deepseek")
    replies = await asyncio.gather(
        *[models.write(prompt(scene(who, said), Reading()), role=role) for who, said in scenes for role in roles]
    )
    for number, (who, said) in enumerate(scenes):
        print(f"\n{number + 1}. You to {who['name']}: {said}")
        for role, reply in zip(roles, replies[number * len(roles) :][: len(roles)], strict=True):
            print(f"   {MODELS[role].id.split('/')[1]:<26} {reply}")
    print(f"\nSpent today: ${await models.spent_today():.4f}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
