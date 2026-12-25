"""How long a reply takes to start, with real models. Run `make speed` with `make dev` running in another terminal.

It plays one visitor over HTTP during a case, and deletes that visitor at the end. The clock runs from sending the
message until the first sentence reaches the page.
"""

import asyncio
import json
import statistics
import time

import httpx
from websockets.asyncio.client import connect

API = "http://127.0.0.1:8010"
ORIGIN = "http://localhost:5180"
NAMED = [
    "Morning everyone. Bram, what smells so good?",
    "Tansy, how was the night shift?",
    "June, has the landlord answered yet?",
    "Odile, do you ever miss the pianos?",
    "Bram, are you ever quiet?",
    "Tansy, you look like you need a chair.",
]
UNNAMED = [
    "Is it always this cold out here?",
    "Who left the front door open?",
    "I burnt my dinner again.",
    "What do you all do on a free day?",
    "The lift made a strange noise this morning.",
    "I might plant something in the yard. Any ideas?",
]
ALONE = [
    "Good morning. How are you?",
    "I slept badly, the pipes were loud.",
    "What would you cook on a day like this?",
    "My week has been far too long.",
    "Do you like living here?",
    "I think I need a new coat.",
]


async def main() -> None:
    async with httpx.AsyncClient(base_url=API, timeout=90) as http:
        (await http.post("/api/session", json={"over_18": True})).raise_for_status()
        cast = {c["name"].split()[0]: c["id"] for c in (await http.get("/api/building")).json()["characters"]}
        case = {
            "sentence": "The old clock in the hall is worth a fortune",
            "values": ["a fortune", "nothing at all", "ten pounds", "a new boiler"],
            "key_nouns": ["clock"],
        }
        (await http.post("/api/case", json=case)).raise_for_status()
        for who, version in (("Odile", 0), ("Bram", 1)):
            (await http.post(f"/api/characters/{cast[who]}/tell", json={"version": version})).raise_for_status()

        cookie = "; ".join(f"{k}={v}" for k, v in http.cookies.items())
        first: asyncio.Future | None = None

        async def watch(socket) -> None:
            async for raw in socket:
                if json.loads(raw)["kind"] == "sentence" and first and not first.done():
                    first.set_result(time.perf_counter())

        async def one(path: str, body: dict) -> tuple[float, float]:
            nonlocal first
            first, start = asyncio.get_running_loop().create_future(), time.perf_counter()
            (await http.post(path, json=body)).raise_for_status()
            end = time.perf_counter()
            return await asyncio.wait_for(first, 2) - start, end - start

        everyone = [cast[who] for who in ("June", "Bram", "Odile", "Tansy")]
        groups = {
            "Courtyard, someone is named": [
                ("/api/courtyard/messages", {"text": t, "present": everyone}) for t in NAMED
            ],
            "Courtyard, nobody is named": [
                ("/api/courtyard/messages", {"text": t, "present": everyone}) for t in UNNAMED
            ],
            "Private chat": [(f"/api/characters/{cast['Tansy']}/messages", {"text": t}) for t in ALONE],
        }
        try:
            async with connect(
                API.replace("http", "ws") + "/api/live", origin=ORIGIN, additional_headers={"Cookie": cookie}
            ) as ws:
                watching = asyncio.create_task(watch(ws))
                print(f"{'Seconds':<30}{'first words':>14}{'slowest':>10}{'all replies':>14}")
                for name, messages in groups.items():
                    times = [await one(*message) for message in messages]
                    starts, ends = zip(*times, strict=True)
                    print(
                        f"{name:<30}{statistics.median(starts):>14.1f}{max(starts):>10.1f}{statistics.median(ends):>14.1f}",
                        flush=True,
                    )
                    print("   each start:", " ".join(f"{s:.1f}" for s in starts))
                watching.cancel()
        finally:
            await http.delete("/api/me")


if __name__ == "__main__":
    asyncio.run(main())
