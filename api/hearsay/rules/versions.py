"""The secret, its 4 versions, and the search for it in a line of text. Pure code: no models and no database."""

import random
import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass

REAL = 0  # version 0 is the real detail, 1 to 3 are the false ones
VERSIONS = (0, 1, 2, 3)
CHANGE_CHANCE = 0.4


class BadSecret(ValueError):
    """The message is plain and can be shown to the user."""


_SMALL = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen"
).split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_NUMBERS = {word: n for n, word in enumerate(_SMALL)} | {word: 10 * n for n, word in enumerate(_TENS, start=2)}
_BIG = {"hundred": 100, "thousand": 1000}
_NUMBER = rf"(?:{'|'.join(sorted([*_NUMBERS, *_BIG], key=len, reverse=True))})"  # "seventeen" before "seven"
_SPELLED = re.compile(rf"\b{_NUMBER}(?:(?:[\s-]+|\s+and\s+){_NUMBER})*\b")


def _digits(spelled: re.Match) -> str:
    """ "seven thousand five hundred" is 7500. Models write "twelve" when the secret says "12"."""
    whole = part = 0
    for word in re.findall(_NUMBER, spelled.group()):
        if word in _NUMBERS:
            part += _NUMBERS[word]
        elif word == "hundred":
            part = (part or 1) * 100
        else:
            whole, part = whole + (part or 1) * 1000, 0
    return str(whole + part)


def _plain(text: str) -> str:
    """Lower case, no accents, straight quotes, single spaces, and numbers in digits."""
    text = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    text = " ".join("".join(c for c in text if not unicodedata.combining(c)).casefold().split())
    return _SPELLED.sub(_digits, re.sub(r"(?<=\d),(?=\d{3}\b)", "", text))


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


def can_become(version: int, given: Collection[int]) -> list[int]:
    """What this version can turn into: only one that the user gave to nobody. So a version that the user did give to
    someone always started with that person, and no clue points at somebody innocent."""
    return [other for other in VERSIONS if other != version and other not in given]


def pass_on(version: int, given: Collection[int], rng: random.Random) -> int:
    """What the hearer hears: usually the same version, sometimes another one. `given` are the versions that the user
    gave to people. If there is no other version left, it stays as it is."""
    others = can_become(version, given)
    if rng.random() < CHANGE_CHANCE and others:
        return rng.choice(others)
    return version


def found_in(text: str, secret: Secret, allowed: int | None = None) -> list[str]:
    """Words in the text that may give the secret away.

    Someone who may tell version 2 may say its value and the key nouns, but not another version's value: that would
    be a false clue. With nothing allowed, every value and every key noun counts.
    """
    values = [value for version, value in enumerate(secret.values) if version != allowed]
    nouns = secret.key_nouns if allowed is None else ()
    return [words for words in (*values, *nouns) if says(text, words)]
