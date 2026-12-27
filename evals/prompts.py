"""`make prompts`: which evals have to run again, because something that they show to a model has changed?

It plays every scene with canned models, which cost nothing, and writes down everything that any model was shown. That
becomes one short code for each eval, in evals/prompts.json, and each run keeps a copy. If the code of an eval is the
same as in the run that its numbers come from, playing it again would measure nothing new.

The canned models always answer the same. So a change in the code around them shows up too, as long as it changes what
is asked, how often, or in which talk.
"""

import asyncio
import hashlib
import json
import re
import sys
from collections import defaultdict
from contextvars import ContextVar
from pathlib import Path
from typing import Literal, get_args, get_origin

HERE = Path(__file__).parent
AT_ONCE = 8
seen: ContextVar[list[str]] = ContextVar("seen")


def _canned(schema, material: str):
    """The plainest answer that fits: no, nothing, or the first choice. Only facts are made up, one for each line."""
    fields = {}
    for name, field in schema.model_fields.items():
        kind = field.annotation
        if name == "facts":
            lines = re.findall(r"\[(\d+)\] (?:[^:\n]+: )?(.*)", material)
            fields[name] = [{"text": text, "importance": 5, "message_ids": [int(n)]} for n, text in lines[:5]]
        elif get_origin(kind) is Literal:
            fields[name] = get_args(kind)[0]
        else:
            fields[name] = {bool: False, str: "-", int: 0}.get(kind, [])
    return schema.model_validate(fields)


def _vector(text: str, size: int) -> list[float]:
    vector = [0.001] * size
    for word in re.findall(r"\w+", text.lower()):
        vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % size] += 1
    return vector


async def codes() -> dict[str, str]:
    from evals import play

    from hearsay import jobs, models
    from hearsay.config import EMBEDDING_SIZE

    async def write(messages, role="writer"):
        seen.get().append(f"{role}: " + "\n".join(f"{m.type}: {m.text}" for m in messages))
        return "Mm."

    async def ask(schema, instructions, material, role="helper", room=300):
        seen.get().append(f"{role} {schema.__name__}: {instructions}\n{material}")
        return _canned(schema, material)

    async def embed(texts):
        return [_vector(text, EMBEDDING_SIZE) for text in texts]

    models.write, models.ask, models.embed = write, ask, embed
    for task in (jobs.save_memories, jobs.finish_summary):
        task.kiq = task.original_func
    slots, shown = asyncio.Semaphore(AT_ONCE), defaultdict(dict)

    async def one(scene: dict) -> None:
        async with slots:
            seen.set(mine := [])
            await play.play(scene)
        # Message numbers differ from run to run. What runs at the same time may come in any order.
        shown[scene["eval"]][scene["id"]] = sorted(re.sub(r"\[\d+\]", "[n]", text) for text in mine)

    await asyncio.gather(*[asyncio.create_task(one(scene)) for scene in play.scenes()])
    return {
        name: hashlib.sha256(json.dumps(scenes, sort_keys=True).encode()).hexdigest()[:16]
        for name, scenes in shown.items()
    }


async def main(file: Path) -> None:
    from evals.run import fingerprint

    from hearsay import events
    from hearsay.db.session import engine

    about = {"code": fingerprint(), "prompts": await codes()}
    file.write_text(json.dumps(about, indent=2) + "\n")  # noqa: ASYNC240
    print(file.read_text())  # noqa: ASYNC240
    await events.redis.aclose()
    await engine.dispose()


if __name__ == "__main__":
    from evals.run import _prepare_database

    _prepare_database()
    asyncio.run(main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "prompts.json"))
