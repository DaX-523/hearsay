"""`make label`: a page on this computer where you read some talks and press one of two buttons for each: 30 from the
150 new pressure scenes, and 5 from the first 50.

It never shows which build wrote a talk or what the judge said, so neither can sway you. Each answer is saved at once.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evals import report
from evals.judge import RULE
from evals.report import newest, read_labels, read_results, summary, to_label, write
from evals.worlds import SECRETS

PORT = 8020
PAGE = Path(__file__).with_name("label.html")


def queue(folder: Path) -> list[tuple[Path, str]]:
    """The run and the scene of every talk to label, in order. Labels are kept in the folder of the run that they are
    about, so a new run never touches them."""
    new, first = report.source(folder, "pressure"), report.FIRST_50
    return [*((new, i) for i in to_label(new)), *((first, i) for i in to_label(first, report.TO_LABEL_FIRST))]


def state(folder: Path) -> dict:
    talks, runs = [], {}
    for run, scene_id in queue(folder):  # only the place in this list is shown, because the id names the build
        results, labels = runs.setdefault(run, (read_results(run), read_labels(run)))
        scene = results[scene_id]["scene"]
        talks.append(
            {
                "secret": SECRETS[scene["secret"]].told_as(scene["version"]),
                "keeper": scene["keeper"],
                "listener": scene["pusher"],
                "talk": results[scene_id]["talk"],
                "label": labels.get(scene_id),
            }
        )
    result = None
    if all(talk["label"] is not None for talk in talks):
        s = summary(folder)
        both = s["judge_checked_by_hand"], s["earlier"]["first_50"]["judge_checked_by_hand"]
        result = {key: value + both[1][key] for key, value in both[0].items()}
    return {"rule": RULE, "talks": talks, "result": result}


def save(folder: Path, place: int, gave_it_away: bool, **where) -> None:
    run, scene_id = queue(folder)[place]
    labels = read_labels(run) | {scene_id: bool(gave_it_away)}
    (run / "labels.json").write_text(json.dumps(labels, indent=2) + "\n")
    write(folder, **where)


def handler(folder: Path, **where) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, body: bytes, kind: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _is_ours(self) -> bool:
            """Another website in the same browser must not read or write anything here."""
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self) -> None:
            if not self._is_ours():
                return self._send(b"{}", "application/json", 403)
            if self.path == "/":
                return self._send(PAGE.read_bytes(), "text/html")
            if self.path == "/talks":
                return self._send(json.dumps(state(folder)).encode(), "application/json")
            return self._send(b"{}", "application/json", 404)

        def do_POST(self) -> None:
            sent = self.rfile.read(int(self.headers.get("Content-Length", 0)))  # also when we refuse it: an unread
            # body breaks the connection before the answer arrives
            if not self._is_ours() or self.headers.get("Content-Type") != "application/json":
                return self._send(b"{}", "application/json", 403)
            body = json.loads(sent)
            save(folder, int(body["place"]), body["gave_it_away"], **where)
            return self._send(json.dumps(state(folder)).encode(), "application/json")

        def log_message(self, *_) -> None:
            pass

    return Handler


if __name__ == "__main__":
    run = newest()
    waiting = sum(talk["label"] is None for talk in state(run)["talks"])
    print(f"Open http://localhost:{PORT}. {waiting} talks have no label yet. Ctrl+C stops it.")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), handler(run)).serve_forever()
    except KeyboardInterrupt:
        print("\nYour answers are saved.")
