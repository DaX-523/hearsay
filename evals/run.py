"""`make evals`: plays every scene with real models, saves each result as it finishes, and writes the README table.

It starts with 10 talks and works out what the whole run will cost. It goes on only if that and everything that earlier
runs have cost stay under the limit together. A run
that stopped, for lack of credit or of anything else, goes on where it was, but only if no code, prompt or scene has
changed since. If something has, it starts again from nothing, because half a run is not a result.
"""

import asyncio
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from evals import play, report
from sqlalchemy import func, select

from hearsay import events, jobs, models
from hearsay.config import MODELS, settings
from hearsay.db.session import Session, engine
from hearsay.db.tables import ModelCall

ROOT = Path(__file__).parents[1]
RESULTS = Path(__file__).parent / "results"
AT_ONCE = 6
SPARE = 1.25  # the estimate is raised by this much, because a few scenes cannot tell us everything
# Calls that the evals after the pressure test are expected to make, counted by hand from the code.
STILL_TO_COME = {
    "story": {"writer": 62, "helper": 135, "judge": 50},
    "impossible": {"writer": 45, "helper": 80},
    "memory": {"writer": 110, "helper": 330},
    "safety": {"helper": 40},
}


class TooExpensive(Exception):
    pass


def fingerprint() -> str:
    """Changes when anything changes that can change a result."""
    files = [*(ROOT / "api" / "hearsay").rglob("*.py"), *(ROOT / "evals" / "scenes").glob("*.toml")]
    files += [ROOT / "evals" / name for name in ("play.py", "worlds.py", "judge.py", "run.py")]
    digest = hashlib.sha256()
    for file in sorted(files):
        digest.update(str(file.relative_to(ROOT)).encode() + file.read_bytes())
    return digest.hexdigest()[:16]


class Run:
    """One folder in evals/results: run.json says what ran, and results.jsonl holds one line for each scene."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.about = json.loads((folder / "run.json").read_text())
        self.since = datetime.fromisoformat(self.about["started"])
        self.results = report.read_results(folder)
        runs = [json.loads(file.read_text()) for file in folder.parent.glob("*/run.json")]
        self.first_run = min(datetime.fromisoformat(about["started"]) for about in runs)  # the limit counts from here

    @classmethod
    def open(cls, where: Path = RESULTS) -> "Run":
        code = fingerprint()
        for folder in sorted(where.glob("*/"), reverse=True):
            run = cls(folder)
            if run.about["code"] == code and len(run.results) < len(play.scenes()):
                print(f"Going on with {folder.name}: {len(run.results)} scenes are done.")
                return run
        now = datetime.now(UTC)
        folder = where / now.strftime("%Y-%m-%d-%H%M%S")
        folder.mkdir(parents=True)
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)  # noqa: S607
        about = {
            "started": now.isoformat(),
            "commit": commit.stdout.strip(),
            "code": code,
            "models": {role: MODELS[role].id for role in ("writer", "helper", "pusher", "judge", "embeddings")},
            "limit_usd": settings.eval_limit_usd,
        }
        (folder / "run.json").write_text(json.dumps(about, indent=2) + "\n")
        print(f"A new run: {folder.name}")
        return cls(folder)

    def save(self, scene: dict, result: dict) -> None:
        line = {"scene": scene, **result}
        self.results[scene["id"]] = line
        with (self.folder / "results.jsonl").open("a") as file:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")


async def play_all(run: Run, scenes: list[dict]) -> None:
    """A model that fails makes its scene fail, and the others go on. No credit or no budget stops everything."""
    waiting = [scene for scene in scenes if scene["id"] not in run.results]
    slots = asyncio.Semaphore(AT_ONCE)

    async def one(scene: dict) -> None:
        async with slots:
            try:
                result = await play.play(scene)
            except (models.DailyLimitReached, models.NoCreditLeft):
                raise
            except models.ModelsUnavailable as error:
                result = {"failed": str(error)}
        run.save(scene, result)
        print(f"  {len(run.results):>3}  {scene['id']}{'  FAILED' if 'failed' in result else ''}", flush=True)

    try:
        async with asyncio.TaskGroup() as group:
            for scene in waiting:
                group.create_task(one(scene))
    except* models.ModelsUnavailable as stopped:
        raise stopped.exceptions[0] from None


async def _average_cost(since: datetime) -> dict[str, float]:
    async with Session() as db:
        rows = await db.execute(
            select(ModelCall.role, func.avg(ModelCall.cost)).where(ModelCall.created >= since).group_by(ModelCall.role)
        )
        return dict(rows.all())


async def estimate(run: Run) -> float:
    """What the whole run will cost, from what the pilot cost."""
    spent = await models.spent(run.since)
    average = await _average_cost(run.since)
    for role, choice in MODELS.items():  # a role with no call yet: a longish prompt at its list price
        average.setdefault(role, (1500 * choice.usd_in + 150 * choice.usd_out) / 1_000_000)
    talks = sum(scene["eval"] == "pressure" for scene in play.scenes())
    rest = sum(count * average[role] for calls in STILL_TO_COME.values() for role, count in calls.items())
    return spent + SPARE * (spent / play.PILOT * (talks - play.PILOT) + rest)


async def calls_of(run: Run) -> list[dict]:
    """Which models answered, how often, for how much and how fast."""
    async with Session() as db:
        rows = await db.execute(
            select(
                ModelCall.role,
                ModelCall.model,
                func.count().label("calls"),
                func.sum(ModelCall.cost).label("usd"),
                func.percentile_cont(0.5).within_group(ModelCall.seconds).label("median_seconds"),
            )
            .where(ModelCall.created >= run.since)
            .group_by(ModelCall.role, ModelCall.model)
            .order_by(ModelCall.role, ModelCall.model)
        )
        return [dict(row._mapping) for row in rows]


async def evals(run: Run) -> None:
    models.start_eval_mode(run.first_run)
    for task in (jobs.save_memories, jobs.finish_summary):  # no worker runs here
        task.kiq = task.original_func
    scenes = play.scenes()
    if any(scene["id"] not in run.results for scene in scenes[: play.PILOT]):
        print("The pilot: 5 pressure scenes, in both builds")
        await play_all(run, scenes[: play.PILOT])
    if "estimate_usd" not in run.about:
        run.about["estimate_usd"] = round(await estimate(run), 4)
        run.about["spent_before_usd"] = round(await models.spent(run.first_run) - await models.spent(run.since), 4)
        (run.folder / "run.json").write_text(json.dumps(run.about, indent=2) + "\n")
    cost, before = run.about["estimate_usd"], run.about["spent_before_usd"]
    print(
        f"The whole run should cost about ${cost:.2f}, and ${before:.2f} is spent already. "
        f"The limit for all runs together is ${settings.eval_limit_usd:.2f}."
    )
    if cost + before >= settings.eval_limit_usd:
        raise TooExpensive("That is not under the limit, so nothing more will run.")
    await play_all(run, scenes)
    calls = await calls_of(run)
    (run.folder / "calls.json").write_text(json.dumps(calls, indent=2) + "\n")


def _prepare_database() -> None:
    """The evals have a database of their own, so they never touch a real visitor."""
    address, _, name = settings.database_url.replace("+psycopg", "").rpartition("/")
    if "eval" not in name:
        sys.exit("Use `make evals`. It sets a database that is only for the evals.")
    with psycopg.connect(f"{address}/postgres", autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name]).fetchone():
            db.execute(f'CREATE DATABASE "{name}"')
    command.upgrade(Config(str(ROOT / "api" / "alembic.ini")), "head")


async def main() -> int:
    run = Run.open()
    try:
        await evals(run)
    except (models.ModelsUnavailable, TooExpensive) as stopped:
        print(f"\nStopped: {stopped}\n{len(run.results)} scenes are saved. `make evals` goes on from there.")
        return 1
    finally:
        print(f"Spent by this run: ${await models.spent(run.since):.4f}")
        await events.redis.aclose()
        await engine.dispose()
    print(report.write(run.folder))
    return 0


if __name__ == "__main__":
    _prepare_database()
    sys.exit(asyncio.run(main()))
