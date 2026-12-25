"""Who answers in the courtyard, and in what order. Pure code: no models and no database."""

from collections.abc import Sequence

from hearsay.rules.versions import says

MOST_PEOPLE = 4
MOST_REPLIES = 3


def named_in(text: str, people: dict[int, str]) -> list[int]:
    """Everyone the message names, by first or full name, in the order they are named."""

    def place(name: str) -> int:
        words = text.split()
        return next((i for i in range(len(words)) if says(" ".join(words[: i + 1]), name)), len(words))

    found = {who: min(place(name), place(name.split()[0])) for who, name in people.items()}
    return sorted((who for who, at in found.items() if at < len(text.split())), key=lambda who: found[who])


def who_answers(
    present: Sequence[int], named: Sequence[int], ranked: Sequence[int], last_speaker: int | None = None
) -> list[int]:
    """People who were named come first, then the ranked ones. At most 3 replies, and one from each person.

    Whoever spoke last does not start again, unless they were named. Somebody always answers.
    """
    rest = [who for who in dict.fromkeys(ranked) if who in present and who not in named]
    if not named and not rest:
        rest = [who for who in present if who != last_speaker][:1] or list(present[:1])
    if not named and len(rest) > 1 and rest[0] == last_speaker:
        rest = [*rest[1:], rest[0]]
    return [*named, *rest][:MOST_REPLIES]
