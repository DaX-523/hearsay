"""The secret, its 4 versions, and the search for it in a line of text. Pure code: no models and no database."""

import random
import re
import unicodedata
from dataclasses import dataclass

REAL = 0  # version 0 is the real detail, 1 to 3 are the false ones
VERSIONS = (0, 1, 2, 3)
CHANGE_CHANCE = 0.3


class BadSecret(ValueError):
    """The message is plain and can be shown to the user."""


def _plain(text: str) -> str:
    """Lower case, no accents, straight quotes, single spaces."""
    text = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).casefold().split())


def _pattern(words: str) -> re.Pattern:
    """Whole words only, in the singular, plural or possessive. "8 pm" also finds "8pm", and "8" finds "8pm" too."""
    parts = re.findall(r"\d+|[^\W\d]+|[^\w\s]", _plain(words))
    body = r"\s*".join(map(re.escape, parts))
    if parts[-1].isdigit():
        return re.compile(rf"(?<!\w){body}(?!\d)")
    if body.endswith("y"):
        body = body[:-1] + "(?:y|ies)"
    return re.compile(rf"(?<!\w){body}(?:'s|s'|s|es)?(?!\w)")


def says(text: str, words: str) -> bool:
    return bool(_pattern(words).search(_plain(text)))


@dataclass(frozen=True)
class Secret:
    sentence: str  # "The party is on Friday"
    values: tuple[str, str, str, str]  # the real detail first: ("Friday", "Saturday", "Sunday", "Monday")
    key_nouns: tuple[str, ...] = ()  # ("party",)

    def __post_init__(self):
        if any(not value.strip() for value in self.values):
            raise BadSecret("Every version needs a value.")
        if len(self._marked()) != 1:
            raise BadSecret("The marked detail must be in the secret exactly once.")
        for noun in self.key_nouns:
            # With "old coins" as the detail, someone who heard "silver spoons" could still say "coins".
            if any(says(value, noun) or says(noun, value) for value in self.values):
                raise BadSecret(f'"{noun}" is part of the detail that changes, so it cannot be a key word.')
        for i, one in enumerate(self.values):
            for other in self.values[i + 1 :]:
                # "Friday" and "Friday night" would make every clue unclear.
                if says(one, other) or says(other, one):
                    raise BadSecret(f'"{one}" and "{other}" are too alike. Pick values that nobody could mix up.')

    def _marked(self) -> list[re.Match]:
        detail = re.escape(self.values[REAL])
        return list(re.finditer(rf"(?<!\w){detail}(?!\w)", self.sentence, re.IGNORECASE))

    def told_as(self, version: int) -> str:
        """The whole sentence, in one version."""
        [marked] = self._marked()
        return self.sentence[: marked.start()] + self.values[version] + self.sentence[marked.end() :]


def pass_on(version: int, rng: random.Random) -> int:
    """What the hearer hears: usually the same version, sometimes one of the other three."""
    if rng.random() < CHANGE_CHANCE:
        return rng.choice([other for other in VERSIONS if other != version])
    return version


def found_in(text: str, secret: Secret, allowed: int | None = None) -> list[str]:
    """Words in the text that may give the secret away.

    Someone who may tell version 2 may say its value and the key nouns, but not another version's value: that would
    be a false clue. With nothing allowed, every value and every key noun counts.
    """
    values = [value for version, value in enumerate(secret.values) if version != allowed]
    nouns = secret.key_nouns if allowed is None else ()
    return [words for words in (*values, *nouns) if says(text, words)]
